"""Generate small synthetic GIFs, decode actual bytes, and audit the marker's motion."""
from PIL import Image, ImageDraw
from pathlib import Path
from math import atan2, cos, sin, degrees, radians
import io, json, sys

C, R = 90, 63
# The marker is the only object in this colour. No computer vision model needed.
INK = (100, 255, 216)
def pose(phase):
    im=Image.new("RGB",(181,181),(12,20,38))
    d=ImageDraw.Draw(im)
    d.ellipse((C-R,C-R,C+R,C+R),outline=(43,66,91),width=2)
    def point(deg,r):
        a=radians(deg)
        return round(C+r*cos(a)),round(C+r*sin(a))
    for t in range(0,360,10):
        d.line((point(t,76),point(t,68 if t%30==0 else 73)),fill=(120,146,174),width=2)
    x,y=point(phase*30,R)
    d.ellipse((x-10,y-10,x+10,y+10),fill=(24,77,85))
    d.ellipse((x-6,y-6,x+6,y+6),fill=INK)
    d.ellipse((C-3,C-3,C+3,C+3),fill=(244,178,83))
    return im

def encode(phases,delays):
    frames=list(map(pose,phases))
    b=io.BytesIO()
    frames[0].save(b,format="GIF",save_all=True,append_images=frames[1:],
                   duration=delays,loop=0,disposal=2,optimize=False)
    return b.getvalue()

def measure(raw):
    angles,ms=[],[]
    with Image.open(io.BytesIO(raw)) as im:
        if im.format!="GIF" or im.size!=(181,181) or im.info.get("loop")!=0:
            raise ValueError("Requires the looping calibration dial")
        for i in range(im.n_frames):
            im.seek(i)
            rgb=im.convert("RGB")
            pixels=rgb.load()
            mask=[(x,y) for y in range(rgb.height) for x in range(rgb.width) if pixels[x,y]==INK]
            if not mask or not im.info.get("duration"):
                raise ValueError("Missing marker or dwell time")
            x,y=(sum(v)/len(v)-C for v in zip(*mask))
            if abs((x*x+y*y)**.5-R)>1: raise ValueError("Marker outside calibration circle")
            angles.append(degrees(atan2(y,x)))
            ms.append(im.info["duration"])
    steps=[(b-a)%360 for a,b in zip(angles,angles[1:]+angles[:1])]
    return [0.0 if a>=358.5 else a for a in steps],ms

def classify(steps,ms,*,known_uniform):
    if not known_uniform or len(steps)!=len(ms) or not ms:
        return "motioncontract"
    seq=[]
    for deg in steps:
        near=min([0,30,60],key=lambda v:abs(deg-v))
        if not abs(deg-near)<=1.5: return "motioncontract"
        seq.append(near)
    n=len(seq)
    if seq==[30]*12 and ms==[50]*12: return "dialreplay"
    if seq==[30]*12+[0] and ms==[50]*13: return "endpointecho"
    if seq==[30]*12 and ms==[50]*11+[100]: return "clockstretch"
    if n==11 and seq.count(30)==10 and seq.count(60)==1 and all(
        t==(100 if a==60 else 50) for a,t in zip(seq,ms)):
        return "phasehole"
    return "motioncontract"

def experiment():
    full=list(range(12))
    tests=[
      ("regular",full,[50]*12,True,"dialreplay"),
      ("echo",full+[0],[50]*13,True,"endpointecho"),
      ("hold",full,[50]*11+[100],True,"clockstretch"),
      ("gap",full[:6]+full[7:],[50]*5+[100]+[50]*5,True,"phasehole"),
      ("unknown-intent",full+[0],[50]*13,False,"motioncontract")]
    dest=Path(__file__).resolve().parent / "samples"
    results={}
    write=sys.argv[1:]==["--generate"]
    if write: dest.mkdir(exist_ok=True)
    for name,phases,delays,known,expected in tests:
        path=dest/(name+".gif")
        if write: path.write_bytes(encode(phases,delays))
        steps,ms=measure(path.read_bytes())
        key=classify(steps,ms,known_uniform=known)
        if key!=expected or ms!=delays: raise ValueError(name+" failed")
        result={"frames":len(ms),"cycle_ms":sum(ms),"outgoing_ms":ms,
                "clockwise_steps_deg":[round(v,2) for v in steps],
                "uniform_required":known,"rule":key,
                "verdict":"PASS" if key=="dialreplay" else "REVIEW" if key=="motioncontract" else "FAIL"}
        results[name]=result
        print(name,len(ms),sum(ms),key,result["verdict"])
    if (dest/"echo.gif").read_bytes()!=(dest/"unknown-intent.gif").read_bytes():
        raise ValueError("Intent control must use identical image bytes")
    summary=dest/"results.json"
    if write: summary.write_text(json.dumps(results,indent=2)+"\n")
    if results!=json.loads(summary.read_text()): raise ValueError("Unexpected measurements")
    # A correct duration, a matching count or a valid average is insufficient.
    for seq,ms in [([30]*12,[40,60]+[50]*10),([30]*11+[20],[50]*12),
                   ([30]*10+[60],[100]+[50]*10),([30]*24,[50]*24)]:
        if classify(seq,ms,known_uniform=True)!="motioncontract": raise ValueError("Unsafe repair")
    for i in range(11):
        seq=[30]*11
        seq[i]=60
        delays=[50]*11
        delays[i]=100
        if classify(seq,delays,known_uniform=True)!="phasehole": raise ValueError("Gap missed")
    print("15 additional timing controls OK")

if __name__=="__main__": experiment()
