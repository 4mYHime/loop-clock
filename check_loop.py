"""Measure a Loop Clock export, then replay only the rule its trace calls for."""
import argparse
import json
import sys
import tempfile
from pathlib import Path

import dial
import replay

HERE = Path(__file__).resolve().parent
RULES = {
    "dialreplay": ("PASS", "workflow", "Keep the twelve equally timed steps."),
    "endpointecho": ("FAIL", "endpoint", "Remove the extra copy of the first pose at the end."),
    "clockstretch": ("FAIL", "hold", "Keep the poses and change the last delay to 50 ms."),
    "phasehole": ("FAIL", "cadence", "Insert the missing midpoint. Divide the 100 ms delay equally."),
    "motioncontract": ("REVIEW", "limits", "Check the intended timing and geometry before editing."),
}


def evaluate(path, uniform, modules):
    return {"file": path.name, **evaluate_bytes(path.read_bytes(), uniform, modules)}


def evaluate_bytes(raw, uniform, modules):
    """Measure the same immutable bytes a caller may want to fingerprint."""
    steps, delays = dial.measure(raw)
    rule = dial.classify(steps, delays, known_uniform=uniform)
    verdict, note, action = RULES[rule]
    bundle = HERE / "proof" / (rule + ".json")
    saved = json.loads(bundle.read_text())
    if saved["receipt"]["query"] != rule or saved["receipt"]["hitCount"] != 1:
        raise ValueError("Wrong rule receipt")
    with tempfile.TemporaryDirectory() as work:
        verified, citation = replay.verify_saved(bundle, modules, Path(work).resolve())
    return {
        "frames": len(steps), "cycle_ms": sum(delays),
        "uniform_required": uniform, "verdict": verdict, "suggestion": action,
        "outliers": [
            {"frame": i, "step_deg": round(angle, 2), "delay_ms": delay}
            for i, (angle, delay) in enumerate(zip(steps, delays))
            if abs(angle - 30) > 1.5 or delay != 50
        ],
        "rule": rule, "read": "notes/" + note + "/SKILL.md",
        "rule_receipt": verified["receiptId"], "bundle": citation["bundleSha256"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gif", type=Path)
    parser.add_argument("--uniform", action="store_true",
                        help="The contract requires one 600 ms revolution with 12 equal steps.")
    args = parser.parse_args()
    try:
        result = evaluate(args.gif, args.uniform, HERE / "node_modules")
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        sys.exit("Unable to verify this calibration export: " + str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
