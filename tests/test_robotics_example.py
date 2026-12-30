"""Keep the documented synthetic robotics CSV example executable."""
import json
from pathlib import Path
import subprocess
import sys
import unittest


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "robotics"


def run_example(before, after):
    return subprocess.run(
        [
            sys.executable, "-m", "measurediff",
            str(EXAMPLE / before), str(EXAMPLE / after),
            "--key", "event_id", "--key", "metric",
            "--value", "value", "--unit", "unit", "--source", "source",
            "--format", "json",
        ],
        capture_output=True, text=True,
    )


class RoboticsExampleTests(unittest.TestCase):
    def test_repacked_preserves_quantities_and_representations(self):
        result = run_example("before.csv", "repacked.csv")
        self.assertEqual(result.returncode, 1, result.stderr)
        summary = json.loads(result.stdout)["summary"]
        self.assertEqual(summary["identity"], {"matched": 6})
        self.assertEqual(summary["physical"], {"equal": 6})
        self.assertEqual(summary["representation"], {"equal": 6})
        self.assertEqual(summary["recorded_source"], {"changed": 6})

    def test_exact_one_nanosecond_shift(self):
        result = run_example("repacked.csv", "shifted.csv")
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["summary"]["physical"], {"changed": 1, "equal": 5})
        self.assertEqual(report["summary"]["recorded_source"], {"equal": 6})
        changes = [r for r in report["records"] if r["physical"] == "changed"]
        self.assertEqual([r["key"] for r in changes],
                         [{"event_id": "B", "metric": "log_time"}])

    def test_ambiguous_event_id_is_rejected(self):
        result = run_example("repacked.csv", "duplicate.csv")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("duplicate key", result.stderr)


if __name__ == "__main__":
    unittest.main()
