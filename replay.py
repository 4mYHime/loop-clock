"""Run one local MCP session in a fresh directory. No account or API key required."""
import argparse, hashlib, json, os, pathlib, shutil, subprocess, tempfile, threading
from queue import Queue
from pathlib import Path

HERE = Path(__file__).resolve().parent
pack = HERE / "dial.v5"
pin = json.loads((HERE / "pin.json").read_text())
rules = {"clockstretch":"100 ms dwell", "endpointecho":"stationary wrap",
         "phasehole":"missing midpoint", "motioncontract":"intentional freeze",
         "dialreplay":"composited canvas"}

def commands(modules, out):
    if hashlib.sha256(pack.read_bytes()).hexdigest() != pin["sha256"]:
        raise ValueError("Wrong image bytes")
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Use Node 22.13+")
    tools = modules.resolve() / "@knolo"
    def cmd(which):
        binary = "knolo" if which == "cli" else "knolo-mcp"
        return [node, "--permission", f"--allow-fs-read={tools.parent}",
                f"--allow-fs-read={HERE}", f"--allow-fs-read={out}",
                f"--allow-fs-write={out}", str(tools / which / "bin" / (binary+".mjs"))]
    env = {"HOME":str(out), "PATH":str(Path(node).parent)}
    def receipt(*args):
        return subprocess.run(cmd("cli")+["receipt",*args], env=env, cwd=out,
                              text=True, timeout=20, check=True, stdout=subprocess.PIPE).stdout
    return cmd, env, receipt


def verify_saved(bundle, modules, out):
    _, _, receipt = commands(modules, out)
    results = []
    for action in ("verify", "cite"):
        result = json.loads(receipt(action, str(bundle), "--pack", str(pack)))
        recorded = bundle.with_suffix("." + action + ".txt")
        if result != json.loads(recorded.read_text()):
            raise ValueError("Output differs from " + recorded.name)
        results.append(result)
    verify, cite = results
    expected = {"byteSha256": pin["sha256"], "stateRoot": pin["stateRoot"]}
    if not verify.get("ok") or cite["pack"] != expected:
        raise ValueError("Check the supplied pin and receipt")
    return verify, cite


def run(modules, out):
    cmd, env, receipt = commands(modules, out)
    conf = out / "knolo-mcp.json"
    audit = out / "audit"
    audit.mkdir()
    mount = dict(id="dial",path=str(pack),policyPath=str(HERE/"policy.json"),
                 agents=["publisher"],principal="box:reader",**pin)
    conf.write_text(json.dumps(dict(agentId="publisher",auditDir=str(audit),mounts=[mount])))
    messages = Queue()
    with subprocess.Popen(cmd("mcp")+["--config",str(conf)], env=env, cwd=out,
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1) as proc:
        def reader():
            for line in proc.stdout:
                messages.put(json.loads(line))
            messages.put(None)
        threading.Thread(target=reader,daemon=True).start()
        def call(i, method, **params):
            msg = dict(jsonrpc="2.0",method=method,params=params)
            if i is not None:
                msg["id"] = i
            print(json.dumps(msg), file=proc.stdin, flush=True)
            if i is None: return
            for _ in range(16):
                reply = messages.get(timeout=12)
                if reply is None: raise RuntimeError("MCP server exited early")
                if reply.get("id") == i:
                    if "error" in reply: raise RuntimeError(reply["error"])
                    return reply["result"]
            raise RuntimeError("No matching response")
        try:
            call(1,"initialize",protocolVersion="2025-06-18",capabilities={},
                 clientInfo={"name":"loop-clock","version":"1.0.0"})
            call(None,"notifications/initialized")
            for i,(key,expected) in enumerate(rules.items(),2):
                before = set(audit.glob("*.json"))
                hit = call(i,"tools/call",name="knolo_search",
                           arguments=dict(query=key,imageIds=["dial"],limit=1))
                if hit.get("isError") or expected not in json.dumps(hit):
                    raise RuntimeError(str(hit)[:500])
                created = set(audit.glob("*.json"))-before
                if len(created)!=1: raise RuntimeError("Expected one new audit record")
                rid = created.pop().stem
                bundle = out / (key+".json")
                receipt("export",rid,"--config",str(conf),"--redact","--out",str(bundle))
                print(key, "OK")
                for action in ["verify","cite"]:
                    text = receipt(action,str(bundle),"--pack",str(pack))
                    (out / (key+"."+action+".txt")).write_text(text)
            nohit=call(10,"tools/call",name="knolo_search",arguments={"query":"unknownfixture9999"})
            if nohit.get("isError") or any(v in json.dumps(nohit) for v in rules.values()):
                raise RuntimeError("Unexpected result for out-of-scope query")
            print("Control query OK")
        finally:
            proc.stdin.close()
            try: proc.wait(timeout=4)
            except subprocess.TimeoutExpired: proc.kill()
    for key in sorted(rules):
        bundle = HERE / "proof" / (key + ".json")
        verified, _ = verify_saved(bundle, modules, out)
        query = json.loads(bundle.read_text())["receipt"]["query"]
        if query != key or not verified["redactedCaller"]:
            raise ValueError("Check query name and redaction in " + bundle.name)
        print("Shipped bundle replayed",bundle.stem)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--modules",type=Path,default=HERE/"node_modules")
    p.add_argument("--save",type=Path,help="new folder for redacted proofs only")
    args=p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp).resolve()
        run(args.modules,out)
        if args.save:
            args.save.mkdir()
            for key in rules:
                for ext in [".json",".verify.txt",".cite.txt"]:
                    shutil.copyfile(out/(key+ext),args.save/(key+ext))
