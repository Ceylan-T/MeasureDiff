"""Exact dimensional tolerance and CI gate regression tests."""
import csv
from fractions import Fraction
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from measurediff import compare, InputError

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples"


class PolicyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.before, self.after = self.root/"before.csv", self.root/"after.csv"
        self.policy = self.root/"policy.json"

    def write(self, path, rows):
        with path.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([("id","metric","value","unit","source"), *rows])

    def config(self, rules=None, flags=()):
        if rules is None:
            rules = [self.rule()]
        self.policy.write_text(json.dumps(dict(schema_version=1, rules=rules,
                                               fail_on=list(flags))), encoding="utf-8")

    @staticmethod
    def rule(name="tolerance", match=None, unit="ms", absolute="1", relative="0"):
        return dict(name=name, match={"metric":"time"} if match is None else match,
                    unit=unit, absolute=absolute, relative=relative)

    def run_diff(self, rows1, rows2, source="source", policy=True):
        self.write(self.before, rows1)
        self.write(self.after, rows2)
        return compare(self.before,self.after,keys=("id","metric"),value="value",
                       unit="unit",source=source, policy=self.policy if policy else None)

    def row(self,v,u="ms",s="x",i="1",m="time"):
        return (i,m,v,u,s)

    def test_boundary_and_units(self):
        self.config()
        r = self.run_diff([self.row("1","s")],[self.row("1001")])
        self.assertTrue(r["has_differences"])
        self.assertFalse(r["has_policy_violations"])
        self.assertEqual(r["schema_version"],2)
        row = r["records"][0]
        self.assertEqual(row["physical"],"changed")
        self.assertEqual(row["policy"]["status"],"within_tolerance")
        self.assertEqual(row["policy"]["delta"],"1/1000")
        self.assertEqual(row["policy"]["limit"],"1/1000")
        self.assertEqual(row["policy"]["base_unit"],"s")

    def test_relative_is_baseline_and_zero(self):
        self.config([self.rule(unit="s",absolute="0",relative="0.1")])
        for a,b,expected in [("-100","-110",True),("-100","-111",False),
                              ("0","0.00001",False),("10","9",True),
                              ("9","10",False)]:
            with self.subTest(a=a,b=b):
                r = self.run_diff([self.row(a,"s")],[self.row(b,"s")])
                self.assertEqual(r["has_policy_violations"],not expected)
        self.config([self.rule(unit="s",absolute="0.00001",relative="0.1")])
        self.assertFalse(self.run_diff([self.row("0","s")],[self.row("0.00001","s")])["has_policy_violations"])

    def test_exact_nanosecond_at_epoch(self):
        self.config([self.rule(unit="s",absolute="0.000000001",relative="0")])
        a=self.row("1700000000.123456789","s")
        for b,expected in [("1700000000.123456790",False),("1700000000.123456791",True)]:
            r=self.run_diff([a],[self.row(b,"s")])
            self.assertEqual(r["has_policy_violations"],expected)

    def test_unmatched_exact_and_old_schema(self):
        self.config()
        a,b=self.row("1",m="other"),self.row("1.000001",m="other")
        r=self.run_diff([a],[b])
        self.assertTrue(r["has_policy_violations"])
        self.assertIsNone(r["records"][0]["policy"]["rule"])
        old=self.run_diff([a],[b],policy=False)
        self.assertEqual(old["schema_version"],1)
        self.assertNotIn("policy",old)
        self.assertNotIn("policy",old["records"][0])

    def test_identity_missing_and_invalid(self):
        self.config()
        r=self.run_diff([self.row("",i="m"),self.row("0",i="removed")],
                        [self.row("0",i="m"),self.row("1","nonsense",i="added")])
        statuses={row["key"]["id"]:row["policy"] for row in r["records"]}
        self.assertIn("missingness_changed",statuses["m"]["violations"])
        self.assertIn("removed",statuses["removed"]["violations"])
        self.assertIn("incomparable_measurement",statuses["added"]["violations"])
        self.assertTrue(r["has_incomparable_measurements"])

    def test_rule_dimension_mismatch(self):
        self.config()
        r=self.run_diff([self.row("1","g")],[self.row("1","g")])
        self.assertFalse(r["has_incomparable_measurements"])
        self.assertTrue(r["has_policy_incomparable_measurements"])
        self.assertEqual(r["records"][0]["policy"]["violations"],["rule_dimension_mismatch"])

    def test_optional_independent_axes(self):
        self.config(flags=("representation","recorded_source","unknown_source"))
        r=self.run_diff([self.row("1","s","a")],[self.row("1000","ms","b")])
        self.assertEqual(r["records"][0]["policy"]["violations"],
                         ["representation_changed","recorded_source_changed"])
        self.assertIn("recorded_source_unknown",self.run_diff(
            [self.row("1","s","")],[self.row("1","s","b")])["records"][0]["policy"]["violations"])
        with self.assertRaisesRegex(InputError,"requires selecting"):
            self.run_diff([self.row("1","s")],[self.row("1","s")],source=None)

    def test_bad_policy(self):
        bad_rules=[
            self.rule(absolute="-0.1"), self.rule(relative=0.1),
            self.rule(relative="NaN"), self.rule(relative="1e1001"),
            self.rule(unit="watts"),self.rule(match={"value":"x"}),
            self.rule(match={"metric":1}),self.rule(match={"metric":""}),
            self.rule(name="\ud800"),self.rule(match={"metric":"\ud800"}),
        ]
        for rule in bad_rules:
            self.config([rule])
            with self.subTest(rule=rule),self.assertRaises(InputError):
                self.run_diff([self.row("1")],[self.row("1")])
        self.config([self.rule(),self.rule(name="other",match={"id":"unseen"})])
        with self.assertRaisesRegex(InputError,"overlapping"):
            self.run_diff([self.row("1")],[self.row("1")])
        self.policy.write_text('{"schema_version":1,"schema_version":1,"rules":[],"fail_on":[]}')
        with self.assertRaisesRegex(InputError,"duplicate"):
            self.run_diff([],[])

    def test_exact_oracle(self):
        self.config([self.rule(unit="s",absolute="0.001",relative="0.0002")])
        rng=random.Random(79)
        before,after,truth=[],[],{}
        for i in range(100):
            n=rng.randrange(-10000000,10000000)
            d=rng.randrange(-5000,5000)
            before.append(self.row(str(n),"us",i=str(i)))
            after.append(self.row(str(n+d),"us",i=str(i)))
            truth[str(i)]=Fraction(abs(d),10**6)<=max(Fraction(1,1000),Fraction(1,5000)*abs(Fraction(n,10**6)))
        self.assertTrue(any(truth.values()))
        self.assertFalse(all(truth.values()))
        r=self.run_diff(before,after)
        for row in r["records"]:
            self.assertEqual(not row["policy"]["violations"],truth[row["key"]["id"]])

    def test_cli_policy_demo(self):
        def cmd(after,*extra):
            return [sys.executable,"-m","measurediff",str(EXAMPLE/"policy-before.csv"),
                    str(after),"--key","sample","--key","metric","--value","value","--unit",
                    "unit","--source","source","--policy",str(EXAMPLE/"policy.json"),"--format","json",*extra]
        good=subprocess.run(cmd(EXAMPLE/"policy-after.csv"),capture_output=True,timeout=10)
        self.assertEqual(good.returncode,0,good.stderr)
        self.assertTrue(json.loads(good.stdout)["has_differences"])
        bad=subprocess.run(cmd(EXAMPLE/"policy-regression.csv"),capture_output=True,timeout=10)
        self.assertEqual(bad.returncode,1,bad.stderr)
        self.assertTrue(json.loads(bad.stdout)["has_policy_violations"])
        self.config([self.rule(match={"metric":"duration"},unit="g")])
        wrong=cmd(EXAMPLE/"policy-after.csv")
        wrong[wrong.index("--policy")+1]=str(self.policy)
        mismatch=subprocess.run(wrong,capture_output=True,timeout=10)
        self.assertEqual(mismatch.returncode,2,mismatch.stderr)
        self.assertTrue(json.loads(mismatch.stdout)["has_policy_incomparable_measurements"])
