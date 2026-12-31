"""Cross-layout CLI integration: synthetic measurement records and exact source evidence."""
import csv
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from measurediff import compare


WIDE = {
    "schema_version": 1, "layout": "wide",
    "keys": {"sample": "Sample ID", "run": "Batch"},
    "ignore": ["Note"],
    "measurements": [
        {"metric": "duration", "value": "Duration (ms)",
         "unit": {"constant": "ms"}, "source": {"column": "Duration raw"}},
        {"metric": "mass", "value": "Mass", "unit": {"column": "Mass unit"},
         "source": None},
    ],
}
LONG = {
    "schema_version": 1, "layout": "long",
    "keys": {"run": "Run", "sample": "Sample"}, "ignore": ["Comment"],
    "measurements": [
        {"metric_column": "Measure", "metric_aliases": {"elapsed": "duration",
                                                       "weight": "mass"},
         "value": "Result", "unit": {"column": "Units"}, "source": {"column": "Raw ref"}}
    ],
}
WHEADER = ("Sample ID", "Batch", "Duration (ms)", "Duration raw", "Mass", "Mass unit", "Note")
LHEADER = ("Run", "Sample", "Measure", "Result", "Units", "Raw ref", "Comment")


class LayoutTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.before, self.after = self.root / "wide.csv", self.root / "long.csv"
        self.before_map, self.after_map = self.root / "wide.json", self.root / "long.json"
        self.before_map.write_text(json.dumps(WIDE), encoding="utf-8")
        self.after_map.write_text(json.dumps(LONG), encoding="utf-8")
        self.write(self.before, WHEADER, [
            ("007", "R", "123456789123456789123", "original", "", "mg", "two\nlines"),
            ("7", "R", "5", "same", "1", "g", ""),
        ])
        self.write(self.after, LHEADER, [
            ("R", "7", "weight", "1000", "mg", "known", ""),
            ("R", "007", "elapsed", "123456789123456789.123", "s", "repacked", ""),
            ("R", "7", "elapsed", "5", "ms", "same", ""),
            ("R", "007", "weight", "0", "mg", "known", ""),
        ])

    def write(self, path, header, rows):
        with path.open("w", encoding="utf-8", newline="") as handle:
            csv.writer(handle).writerows([header, *rows])

    def cli(self, *args):
        cmd = [sys.executable, "-m", "measurediff.layout", str(self.before), str(self.after),
               "--before-map", str(self.before_map), "--after-map", str(self.after_map),
               *args]
        return subprocess.run(cmd, capture_output=True, text=True)

    def result(self):
        result = self.cli()
        self.assertEqual(result.returncode, 1, result.stderr)
        return json.loads(result.stdout)

    def test_exact_units_and_blank(self):
        report = self.result()
        self.assertEqual(report["schema_version"], 3)
        self.assertEqual(len(report["records"]), 4)
        by_key = {(r["key"]["sample"], r["key"]["metric"]): r for r in report["records"]}
        duration = by_key[("007", "duration")]
        self.assertEqual(duration["physical"], "equal")
        self.assertEqual(duration["representation"], "value_and_unit_changed")
        self.assertEqual(duration["recorded_source"], "changed")
        self.assertEqual(by_key[("007", "mass")]["physical"], "missingness_changed")
        self.assertEqual(by_key[("7", "mass")]["physical"], "equal")
        self.assertEqual(by_key[("7", "mass")]["recorded_source"], "unknown")
        self.assertEqual(by_key[("7", "duration")]["physical"], "equal")
        self.assertEqual(by_key[("7", "duration")]["representation"], "equal")
        self.assertEqual(report["before"]["sha256"], hashlib.sha256(self.before.read_bytes()).hexdigest())
        self.assertEqual(report["after"]["sha256"], hashlib.sha256(self.after.read_bytes()).hexdigest())

    def test_duplicate_after_canonical_alias(self):
        with self.after.open("a", encoding="utf-8", newline="") as f:
            csv.writer(f).writerow(("R", "007", "elapsed", "3", "ms", "", ""))
        r = self.cli()
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stdout, "")

    def test_unclaimed_and_invalid_map(self):
        mapping = json.loads(self.before_map.read_text())
        mapping["ignore"] = []
        self.before_map.write_text(json.dumps(mapping))
        r = self.cli()
        self.assertEqual(r.returncode, 2)
        self.assertFalse(r.stdout)
        self.before_map.write_text('{"schema_version":1,"schema_version":1}')
        r = self.cli()
        self.assertEqual(r.returncode, 2)
        self.assertFalse(r.stdout)

    def test_unknown_unit_still_incomparable(self):
        self.write(self.after, LHEADER, [
            ("R", "7", "elapsed", "5", "MS", "same", ""),
        ])
        r = self.cli()
        self.assertEqual(r.returncode, 2, r.stderr)
        parsed = json.loads(r.stdout)
        self.assertTrue(parsed["has_incomparable_measurements"])

    def test_old_api_unchanged(self):
        old_before, old_after = self.root / "old1.csv", self.root / "old2.csv"
        self.write(old_before, ("id", "metric", "value", "unit"), [("007", "duration", "1", "s")])
        self.write(old_after, ("id", "metric", "value", "unit"), [("007", "duration", "1000", "ms")])
        r = compare(old_before, old_after, keys=["id","metric"], value="value", unit="unit")
        self.assertEqual(r["schema_version"], 1)
        self.assertEqual(r["records"][0]["physical"], "equal")
        self.assertNotIn("origin", r["records"][0]["before"])
        c = subprocess.run([sys.executable, "-m", "measurediff", str(old_before), str(old_after),
                            "--key", "id", "--key", "metric", "--format", "json",
                            "--value", "value", "--unit", "unit"],
                           capture_output=True, text=True)
        self.assertEqual(c.returncode, 1)
        self.assertEqual(json.loads(c.stdout), r)

    def test_raw_lineage_and_exact_map_hashes(self):
        report = self.result()
        duration = next(r for r in report["records"]
                        if r["key"] == {"run": "R", "sample": "007", "metric": "duration"})
        before, after = duration["before"], duration["after"]
        self.assertEqual((before["line_start"], before["line_end"]), (2, 3))
        self.assertEqual((after["line_start"], after["line_end"]), (3, 3))
        self.assertEqual(before["origin"]["value_column"], "Duration (ms)")
        self.assertEqual(before["origin"]["metric"], {"constant": "duration"})
        self.assertEqual(before["origin"]["unit"], {"constant": "ms"})
        self.assertEqual(before["origin"]["source"], {"column": "Duration raw"})
        self.assertEqual(before["origin"]["key_columns"], {"sample": "Sample ID", "run": "Batch"})
        self.assertEqual(after["origin"]["metric"], {"column": "Measure", "raw": "elapsed"})
        self.assertEqual(after["origin"]["unit"], {"column": "Units"})
        for name, path in (("before", self.before_map), ("after", self.after_map)):
            expected = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(report[name]["map_sha256"], expected)
            self.assertEqual(duration[name]["origin"]["map_sha256"], expected)
        self.assertEqual(report["before"]["raw_rows"], 2)
        self.assertEqual(report["before"]["expanded_rows"], 4)

    def test_policy_uses_canonical_metric(self):
        self.write(self.before, WHEADER, [("007", "R", "1000", "a", "1", "mg", "")])
        self.write(self.after, LHEADER, [
            ("R", "007", "elapsed", "1.001", "s", "a", ""),
            ("R", "007", "weight", "1", "mg", "", ""),
        ])
        policy = self.root / "policy.json"
        policy.write_text(json.dumps({"schema_version": 1, "fail_on": [], "rules": [
            {"name": "duration", "match": {"metric": "duration"}, "unit": "ms",
             "absolute": "1", "relative": "0"}
        ]}))
        result = self.cli("--policy", str(policy))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["schema_version"], 3)
