"""Check exact signed unit budgets after reshaping and permuting physical rows."""
import csv
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest


class LayoutOracle(unittest.TestCase):
    def test_shuffled_cross_unit_comparison(self):
        sample = Path(__file__).resolve().parents[1] / "examples" / "layout"
        rng = random.Random(3210)
        truth = {}
        wide, long = [], []
        for i in range(150):
            key = str(i).zfill(4)
            row = ["run", key]
            for metric, alias, unit, limit in [
                ("duration", "elapsed", "s", 1), ("mass", "weight", "g", 10)
            ]:
                old = rng.randrange(100, 100000)
                change = rng.randrange(-limit - 2, limit + 3)
                new = old + change
                row += [old, "source"]
                long.append(["run", key, alias, f"{new//1000}.{new%1000:03d}",
                             unit, "source", ""])
                truth[key, metric] = abs(change) > limit
            wide.append(row + [""])
        rng.shuffle(long)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, rows in [("before.csv", wide), ("after.csv", long)]:
                header = (sample / name).read_text(encoding="utf-8").splitlines()[0]
                with (root / name).open("w", encoding="utf-8", newline="") as f:
                    f.write(header + "\n")
                    csv.writer(f).writerows(rows)
            proc = subprocess.run([
                sys.executable, "-m", "measurediff.layout", root / "before.csv",
                root / "after.csv", "--before-map", sample / "before-map.json",
                "--after-map", sample / "after-map.json", "--policy",
                sample / "policy.json", "--format", "json",
            ], capture_output=True, timeout=20)
            self.assertEqual(proc.returncode, 1, proc.stderr)
            result = json.loads(proc.stdout)
            self.assertEqual(len(result["records"]), len(truth))
            for row in result["records"]:
                key = row["key"]
                self.assertEqual(bool(row["policy"]["violations"]),
                                 truth[key["sample"], key["metric"]])
