"""Compare two calibration exports and optionally replay a saved comparison."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from PIL import Image

import check_loop
import replay

EXIT = {"PASS": 0, "FAIL": 1, "REVIEW": 2}
MODULES = Path(__file__).resolve().parent / "node_modules"


def observation(raw, uniform):
    row = check_loop.evaluate_bytes(raw, uniform, MODULES)
    return {"gif_sha256": hashlib.sha256(raw).hexdigest(), **row}


def compare(before, after, uniform):
    """Only a passing reference establishes a baseline for regression testing."""
    ref = observation(before, uniform)
    candidate = observation(after, uniform)
    if not uniform:
        gate, reason = "REVIEW", "Uniform motion was not specified."
    elif ref["verdict"] != "PASS":
        gate, reason = "REVIEW", "The reference does not establish a clean baseline."
    elif candidate["verdict"] == "REVIEW":
        gate, reason = "REVIEW", "The candidate trace does not match a supported rule."
    else:
        gate = candidate["verdict"]
        reason = candidate["suggestion"]
    return {
        "format": "loop-clock-pair-v1",
        "gate": gate,
        "reason": reason,
        "pack": replay.pin,
        "before": ref,
        "after": candidate,
        "change": {
            key: candidate[key] - ref[key] for key in ("frames", "cycle_ms")
        },
    }


def canonical(report):
    return json.dumps(report, sort_keys=True, allow_nan=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--uniform", action="store_true",
                        help="Both exports require 12 equal steps in one 600 ms turn.")
    parser.add_argument("--recheck", type=Path,
                        help="Require the saved JSON to match a fresh comparison.")
    args = parser.parse_args()
    try:
        report = compare(args.reference.read_bytes(), args.candidate.read_bytes(), args.uniform)
        if args.recheck:
            recorded = json.loads(args.recheck.read_text(encoding="utf-8"))
            if canonical(recorded) != canonical(report):
                raise ValueError("Saved comparison differs from local replay")
    except (OSError, EOFError, ValueError, KeyError, RuntimeError, SyntaxError,
            Image.DecompressionBombError, subprocess.SubprocessError) as exc:
        print("Comparison unavailable:", exc, file=sys.stderr)
        return 3
    print(json.dumps(report, indent=2))
    return EXIT[report["gate"]]


if __name__ == "__main__":
    sys.exit(main())
