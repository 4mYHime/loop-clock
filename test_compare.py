"""Exercise exit codes and evidence by invoking the real local pair checker."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import dial

ROOT = Path(__file__).resolve().parent
SAMPLES = ROOT / "samples"
REFERENCE = SAMPLES / "regular.gif"


class TestPair(unittest.TestCase):
    def run_gate(self, expected, candidate, reference=REFERENCE, uniform=True, recheck=None):
        args = [sys.executable, str(ROOT / "compare.py"), str(reference), str(candidate)]
        if uniform:
            args.append("--uniform")
        if recheck is not None:
            args.extend(["--recheck", str(recheck)])
        with tempfile.TemporaryDirectory() as work:
            result = subprocess.run(args, cwd=work, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, expected, result.stderr)
        if expected == 3:
            self.assertEqual(result.stdout, "")
            self.assertIn("Comparison unavailable", result.stderr)
            return
        self.assertNotIn(str(ROOT), result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report["gate"], ["PASS", "FAIL", "REVIEW"][expected])
        for key, path in (("before", reference), ("after", candidate)):
            side = report[key]
            self.assertEqual(side["gif_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(side["uniform_required"], uniform)
            pin = json.loads((ROOT / "proof" / (side["rule"] + ".verify.txt")).read_text())
            self.assertEqual(pin["receiptId"], side["rule_receipt"])
            self.assertEqual(pin["byteSha256"], report["pack"]["sha256"])
        return report

    def test_equal_runtime_does_not_mean_equal_motion(self):
        report = self.run_gate(1, SAMPLES / "gap.gif", recheck=SAMPLES / "comparison.json")
        self.assertEqual(report["change"], {"frames": -1, "cycle_ms": 0})
        self.assertEqual(report["after"]["rule"], "phasehole")
        self.assertEqual(report["after"]["outliers"][0]["frame"], 5)

    def test_identical_and_uncertain(self):
        self.run_gate(0, REFERENCE)
        self.run_gate(2, REFERENCE, uniform=False)
        self.run_gate(2, REFERENCE, reference=SAMPLES / "hold.gif")
        with tempfile.TemporaryDirectory() as work:
            unknown = Path(work) / "middle.gif"
            unknown.write_bytes(dial.encode(range(12), [50] * 5 + [100] + [50] * 6))
            self.run_gate(2, unknown)

    def test_same_period_different_rules(self):
        a = self.run_gate(1, SAMPLES / "echo.gif")
        b = self.run_gate(1, SAMPLES / "hold.gif")
        self.assertEqual(a["change"]["cycle_ms"], b["change"]["cycle_ms"])
        self.assertEqual((a["change"]["frames"], b["change"]["frames"]), (1, 0))
        self.assertNotEqual(a["after"]["rule_receipt"], b["after"]["rule_receipt"])

    def test_replay_uses_bytes_and_independent_intent(self):
        with tempfile.TemporaryDirectory() as work:
            copy = Path(work) / "renamed.gif"
            saved = Path(work) / "report.json"
            copy.write_bytes(REFERENCE.read_bytes())
            original = self.run_gate(0, copy)
            saved.write_text(json.dumps(original, sort_keys=True))
            self.run_gate(0, REFERENCE, recheck=saved)
            # A valid, nonvisual GIF comment block leaves the timing untouched.
            source = REFERENCE.read_bytes()
            self.assertEqual(source[-1:], b"\x3b")
            copy.write_bytes(source[:-1] + b"\x21\xfe\x03abc\x00\x3b")
            same_motion = self.run_gate(0, copy)
            self.assertNotEqual(original["after"]["gif_sha256"], same_motion["after"]["gif_sha256"])
            self.assertEqual(original["after"]["rule_receipt"], same_motion["after"]["rule_receipt"])
            self.run_gate(3, copy, recheck=saved)
            self.run_gate(3, REFERENCE, uniform=False, recheck=saved)
            self.run_gate(3, SAMPLES / "hold.gif", recheck=saved)
            original["after"]["cycle_ms"] = 601
            saved.write_text(json.dumps(original))
            self.run_gate(3, REFERENCE, recheck=saved)
            self.run_gate(3, saved)


if __name__ == "__main__":
    unittest.main(verbosity=2)
