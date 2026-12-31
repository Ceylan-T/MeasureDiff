"""Suite gate, single baseline read, coverage, exact utilization and CLI tests."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from measurediff import compare, InputError
from measurediff import suite
from measurediff.suite_report import render

EX = Path(__file__).resolve().parents[1]/"examples"
KW = {"keys":["sample","metric"],"value":"value","unit":"unit","source":"source"}
BASE = EX/"policy-before.csv"
OK = EX/"policy-after.csv"
FAIL = EX/"policy-regression.csv"
POLICY = EX/"policy.json"


class SuiteTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def write(self,name,rows):
        path=self.root/name
        with path.open("w",encoding="utf-8",newline="") as f:
            csv.writer(f).writerows([["sample","metric","value","unit","source"],*rows])
        return path

    def test_demo_policy_and_reuse(self):
        with patch.object(suite,"_read",wraps=suite._read) as read, \
             patch.object(suite,"_read_policy",wraps=suite._read_policy) as policy:
            result=suite.compare_suite(BASE,[("OK",OK),("Regression",FAIL)],**KW,policy=POLICY)
        self.assertEqual(read.call_count,3)
        self.assertEqual(policy.call_count,1)
        self.assertEqual(result["exit_code"],1)
        self.assertEqual([c["exit_code"] for c in result["candidates"]],[0,1])
        self.assertEqual(result["candidates"][0]["report"],compare(BASE,OK,**KW,policy=POLICY))
        a,b,c=result["coverage"]
        self.assertEqual((a["present"],a["known_comparable"],a["violations"]),(2,2,1))
        self.assertEqual(a["worst_limit_ratio"],"2")
        self.assertEqual(a["worst_candidate"],"Regression")
        self.assertEqual(b["worst_limit_ratio"],"1")
        self.assertEqual(c["worst_limit_ratio"],"0")

    def test_input_error_independently_reported(self):
        missing=self.root/"missing.csv"
        result=suite.compare_suite(BASE,[("broken",missing),("OK",OK)],**KW,policy=POLICY)
        self.assertEqual(result["exit_code"],2)
        self.assertEqual(result["summary"]["candidate_input_errors"],1)
        self.assertIsNone(result["candidates"][0]["report"])
        self.assertIsNotNone(result["candidates"][0]["error"])
        for row in result["coverage"]:
            self.assertEqual(row["expected_candidates"],2)
            self.assertEqual(row["candidate_errors"],1)
            self.assertEqual(row["present"],1)
            self.assertEqual(row["absent"],0)
        self.assertEqual(result["candidates"][1]["exit_code"],0)

    def test_coverage_distinguishes_missing_invalid_and_added(self):
        base=self.write("before.csv",[["A","duration","1","s","x"],["B","duration","","s","x"],["C","duration","1","s","x"]])
        after=self.write("after.csv",[["A","duration","1","m","x"],["B","duration","","s","x"],["D","duration","0","s","x"]])
        r=suite.compare_suite(base,[("x",after)],**KW,policy=POLICY)
        a,b,c=r["coverage"]
        self.assertEqual(a["present"],1)
        self.assertEqual(a["known_comparable"],0)
        self.assertEqual(a["incomparable"],1)
        self.assertEqual(b["both_missing"],1)
        self.assertEqual(b["known_comparable"],0)
        self.assertEqual(c["absent"],1)
        self.assertEqual(r["candidates"][0]["added_keys"],1)
        self.assertEqual(r["exit_code"],2)

    def test_default_exact_and_zero_budget(self):
        base=self.write("a.csv",[["A","no_rule","1","s",""]])
        after=self.write("b.csv",[["A","no_rule","1.000000001","s",""]])
        r=suite.compare_suite(base,[("x",after)],**KW)
        self.assertEqual(r["exit_code"],1)
        self.assertIsNone(r["coverage"][0]["worst_limit_ratio"])
        r=suite.compare_suite(base,[("x",after)],**KW,policy=POLICY)
        row=r["coverage"][0]
        self.assertEqual(row["zero_budget_violations"],1)
        self.assertIsNone(row["worst_limit_ratio"])

    def test_bounds_duplicate_and_global_validation(self):
        for pairs in ([],[("same",OK),("same",FAIL)],[("",OK)]):
            with self.assertRaises(InputError):
                suite.compare_suite(BASE,pairs,**KW)
        with patch.object(suite,"MAX_RECORDS",1),self.assertRaises(InputError):
            suite.compare_suite(BASE,[("x",OK)],**KW)
        with patch.object(suite,"MAX_INPUT_BYTES",1),self.assertRaises(InputError):
            suite.compare_suite(BASE,[("x",OK)],**KW)
        with patch.object(suite,"MAX_REPORT_BYTES",1),self.assertRaises(InputError):
            suite._json({})
        with self.assertRaises(InputError):
            suite.compare_suite(BASE,[("x",OK)],**KW,policy=self.root/"missing.json")

    def test_html_inert_embedded_json(self):
        evil="</script><img src=x onerror=alert(1)>"
        r=suite.compare_suite(BASE,[(evil,OK)],**KW)
        html=render(suite._json(r))
        self.assertNotIn(evil,html)
        raw=html.split('<script id="data" type="application/json">',1)[1].split('</script>',1)[0]
        self.assertEqual(json.loads(raw),r)

    def test_cli(self):
        cmd=[sys.executable,"-m","measurediff.suite",str(BASE),"--candidate",f"ok={OK}",
             "--candidate",f"regression={FAIL}","--key","sample","--key","metric","--value",
             "value","--unit","unit","--source","source","--policy",str(POLICY)]
        r=subprocess.run(cmd,capture_output=True,timeout=10)
        self.assertEqual(r.returncode,1,r.stderr)
        self.assertEqual(json.loads(r.stdout)["summary"]["passed"],1)
        r=subprocess.run(cmd+["--format","html"],capture_output=True,timeout=10)
        self.assertEqual(r.returncode,1,r.stderr)
        self.assertIn(b"Baseline key coverage",r.stdout)
        r=subprocess.run(cmd+["--candidate","bad"],capture_output=True,timeout=10)
        self.assertEqual(r.returncode,2,r.stderr)
        self.assertFalse(r.stdout)
