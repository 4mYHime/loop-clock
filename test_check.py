"""End-to-end checks for the sample report, including decoded GIF variants."""
import unittest
import json
from pathlib import Path

import dial
from check_loop import evaluate

ROOT = Path(__file__).resolve().parent
SAMPLES = ROOT / "samples"


class TestLoop(unittest.TestCase):
    def test_receipt_selection(self):
        fixtures = json.loads((SAMPLES / "results.json").read_text())
        self.assertEqual(len(fixtures), 5)
        for name, expected in fixtures.items():
            with self.subTest(name=name):
                row = evaluate(SAMPLES / (name + ".gif"), expected["uniform_required"],
                               ROOT / "node_modules")
                self.assertTrue((ROOT / row["read"]).is_file())
                for field in ("verdict", "cycle_ms", "frames", "rule"):
                    self.assertEqual(row[field], expected[field])
                self.assertIn(row["rule"], (ROOT / row["read"]).read_text())
                self.assertTrue(row["rule_receipt"].startswith("qr_"))

    def test_missing_poses_including_the_wrap(self):
        for missing in range(12):
            with self.subTest(missing=missing):
                phases = [i for i in range(12) if i != missing]
                delays = [100 if (i + 1) % 12 == missing else 50 for i in phases]
                steps, times = dial.measure(dial.encode(phases, delays))
                self.assertEqual(sum(times), 600)
                self.assertAlmostEqual(sum(steps), 360)
                self.assertEqual(dial.classify(steps, times, known_uniform=True), "phasehole")
                self.assertEqual(dial.classify(steps, times, known_uniform=False), "motioncontract")
                long_frame = delays.index(100)
                delays[long_frame] = 50
                delays[(long_frame + 1) % len(delays)] = 100
                steps, times = dial.measure(dial.encode(phases, delays))
                self.assertEqual(sum(times), 600)
                self.assertEqual(dial.classify(steps, times, known_uniform=True), "motioncontract")

    def test_same_bytes_opposite_decisions(self):
        raw = (SAMPLES / "echo.gif").read_bytes()
        self.assertEqual(raw, (SAMPLES / "unknown-intent.gif").read_bytes())
        steps, times = dial.measure(raw)
        self.assertEqual(dial.classify(steps, times, known_uniform=False), "motioncontract")
        self.assertEqual(dial.classify(steps, times, known_uniform=True), "endpointecho")


if __name__ == "__main__":
    unittest.main(verbosity=2)
