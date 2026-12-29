import contextlib
import csv
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from decimal import localcontext
from pathlib import Path

from measurediff import InputError, compare
from measurediff.cli import main

class DiffTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.before = Path(self.temp.name) / "before.csv"
        self.after = Path(self.temp.name) / "after.csv"

    def write(self, path, rows, header=("id","metric","value","unit","source")):
        with path.open("w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows([header,*rows])

    def diff(self, old, new, *, source="source"):
        self.write(self.before, old)
        self.write(self.after, new)
        return compare(self.before, self.after, keys=["id","metric"],
                       value="value",unit="unit",source=source)

    def row(self, v, u, s="x", id="01", metric="reading"):
        return (id,metric,v,u,s)

    def pair(self, a,b):
        return self.diff([a],[b])["records"][0]

    def test_equal_conversion_and_provenance(self):
        r=self.pair(self.row("1","s","a"),self.row("1000","ms","b"))
        self.assertEqual((r["physical"],r["representation"],r["recorded_source"]),
                         ("equal","value_and_unit_changed","changed"))

    def test_actual_delta(self):
        self.assertEqual(self.pair(self.row("1","s"),self.row("1001","ms"))["physical"],"changed")

    def test_missing_not_zero(self):
        self.assertEqual(self.pair(self.row("","L"),self.row("0","L"))["physical"],"missingness_changed")

    def test_dimensions(self):
        self.assertEqual(self.pair(self.row("1","m"),self.row("1","s"))["physical"],"incompatible_dimension")

    def test_zero_representation(self):
        for s in ("00","-0","0.000","0e10"):
            with self.subTest(s=s):
                r=self.pair(self.row("0","mg"),self.row(s,"mg"))
                self.assertEqual((r["physical"],r["representation"]),("equal","value_text_changed"))

    def test_source_only(self):
        r=self.pair(self.row("1000","ms","old"),self.row("1000","ms","new"))
        self.assertEqual((r["physical"],r["representation"],r["recorded_source"]),("equal","equal","changed"))

    def test_case_sensitive_unknown_unit(self):
        r=self.pair(self.row("1","s"),self.row("1","MS"))
        self.assertEqual(r["physical"],"incomparable")
        self.assertEqual(r["after"]["quantity"]["reason"],"unknown_unit")

    def test_uppercase_molarity_not_metre(self):
        self.assertEqual(self.pair(self.row("1","M"),self.row("1","m"))["physical"],"incompatible_dimension")

    def test_duplicate_rejected_both_sides(self):
        for old,new in [([self.row("1","s")]*2,[self.row("2","s")]),
                        ([self.row("1","s")],[self.row("2","s")]*2)]:
            with self.assertRaisesRegex(InputError,"duplicate key"):
                self.diff(old,new)

    def test_exact_key_and_row_reordering(self):
        a=self.row("1","s",id="007")
        b=self.row("2","s",id="7")
        r=self.diff([a,b],[b,a])
        self.assertFalse(r["has_differences"])
        self.assertEqual([p["key"]["id"] for p in r["records"]],["007","7"])

    def test_no_trim(self):
        r=self.diff([self.row("1","s",id=" A")],[self.row("1","s",id="A")])
        self.assertEqual(r["summary"]["identity"],{"added":1,"removed":1})

    def test_composite_key(self):
        r=self.diff([self.row("1","s"),self.row("2","s",metric="other")],
                    [self.row("2","s",metric="other"),self.row("1","s")])
        self.assertEqual(r["summary"]["identity"],{"matched":2})

    def test_empty_key(self):
        with self.assertRaisesRegex(InputError,"empty key"):
            self.diff([self.row("1","s",id="")],[])

    def test_add_remove(self):
        r=self.diff([self.row("1","s",id="A")],[self.row("1","s",id="B")])
        self.assertEqual(r["summary"]["physical"],{"not_applicable":2})

    def test_unknown_source(self):
        r=self.pair(self.row("1","s",""),self.row("1","s","x"))
        self.assertEqual(r["recorded_source"],"unknown")

    def test_optional_source_column_absent(self):
        self.write(self.before,[("A","duration","1","s")],("id","metric","value","unit"))
        self.write(self.after,[("A","duration","1","s","x")])
        res=compare(self.before,self.after,keys=["id","metric"],value="value",unit="unit",source="source")
        self.assertFalse(res["before"]["source_column_present"])
        self.assertEqual(res["records"][0]["recorded_source"],"unknown")
        self.assertFalse(res["has_differences"])

    def test_source_not_selected(self):
        r=self.diff([self.row("1","s","a")],[self.row("1","s","b")],source=None)
        self.assertFalse(r["has_differences"])
        self.assertEqual(r["records"][0]["recorded_source"],"unknown")

    def test_precision_independent(self):
        with localcontext() as c:
            c.prec=2
            r=self.pair(self.row("123456789123456789.123","s"),self.row("123456789123456789123","ms"))
            self.assertEqual(r["physical"],"equal")
            r=self.pair(self.row("123456789123456789.123","s"),self.row("123456789123456789124","ms"))
            self.assertEqual(r["physical"],"changed")

    def test_decimal_validation(self):
        for bad in ("NaN","Inf","1,000"," 1","1_000","١","0e-1001","1e1001","1"*257):
            with self.subTest(bad=bad):
                r=self.pair(self.row("1","s"),self.row(bad,"s"))
                self.assertEqual(r["physical"],"incomparable")

    def test_exact_scaling_against_fraction_oracle(self):
        import random
        from fractions import Fraction
        rand = random.Random(771)
        units = {"kg":1000, "g":1, "mg":Fraction(1,1000),
                 "ug":Fraction(1,10**6), "ng":Fraction(1,10**9)}
        old, new, expected = [], [], {}
        for i in range(500):
            a, b = rand.sample(list(units), 2)
            n = rand.randint(-10**30, 10**30)
            # Use integer coefficients in the most finely scaled common unit,
            # independently calculated as rationals.
            f = Fraction(n)*units[a]/units[b]
            if f.denominator != 1:
                n *= f.denominator
                f = Fraction(n)*units[a]/units[b]
            m = int(f) + (i % 3 == 0)
            k = str(i)
            old.append(self.row(str(n), a, id=k))
            new.append(self.row(str(m), b, id=k))
            expected[k] = "equal" if Fraction(n)*units[a] == Fraction(m)*units[b] else "changed"
        res=self.diff(old, new)
        self.assertEqual({r["key"]["id"]:r["physical"] for r in res["records"]},expected)

    def test_negative_and_exponent(self):
        self.assertEqual(self.pair(self.row("-0.001","L"),self.row("-1e0","mL"))["physical"],"equal")

    def test_both_missing(self):
        r=self.pair(self.row("",""),self.row("",""))
        self.assertEqual(r["physical"],"both_missing")

    def test_unicode_units(self):
        self.assertEqual(self.pair(self.row("1","µL"),self.row("1000","nL"))["physical"],"equal")

    def test_invalid_added_tracked(self):
        r=self.diff([], [self.row("99","UNKNOWN")])
        self.assertTrue(r["has_incomparable_measurements"])
        self.assertEqual(r["summary"]["invalid_measurements"],1)

    def test_multiline_location_and_raw(self):
        r=self.pair(self.row("1","s","raw\nfile"),self.row("1","s","raw,file"))
        self.assertEqual((r["before"]["line_start"],r["before"]["line_end"]),(2,3))
        self.assertEqual(r["before"]["source"],"raw\nfile")

    def test_hash_and_bom(self):
        raw=b'\xef\xbb\xbfid,metric,value,unit,source\r\n01,reading,1,s,x\r\n'
        self.before.write_bytes(raw)
        self.after.write_bytes(raw)
        r=compare(self.before,self.after,keys=["id","metric"],value="value",unit="unit")
        self.assertEqual(r["before"]["sha256"],hashlib.sha256(raw).hexdigest())

    def test_bad_headers_and_width(self):
        invalids = ["id,id,value,unit\n1,2,3,s\n",
                    "id,metric,value,unit\n1,reading,3\n",
                    "id,metric,value\n1,reading,3\n",
                    'id,metric,value,unit\n1,"bad,3,s\n']
        self.write(self.after,[self.row("1","s")])
        for raw in invalids:
            self.before.write_text(raw)
            with self.subTest(raw=raw),self.assertRaises(InputError):
                compare(self.before,self.after,keys=["id","metric"],value="value",unit="unit")

    def test_invalid_column_configuration(self):
        self.write(self.before,[])
        self.write(self.after,[])
        for keys in ([],["id","id"],["value"],"id"):
            with self.assertRaises(InputError):
                compare(self.before,self.after,keys=keys,value="value",unit="unit")

    def test_cli_json_and_exit(self):
        for values, expected in [(("1","s","1","s"),0),(("1","s","2","s"),1),
                                 (("1","s","1","m"),2),(("1","s","1","MS"),2)]:
            a,au,b,bu=values
            self.diff([self.row(a,au)],[self.row(b,bu)])
            args=[str(self.before),str(self.after),"--key","id","--key","metric",
                  "--value","value","--unit","unit","--source","source","--format","json"]
            out=io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main(args),expected)
            r=json.loads(out.getvalue())
            self.assertEqual(r["schema_version"],1)

    def test_cli_input_error_no_partial_report(self):
        self.before.write_text("invalid\n")
        self.write(self.after,[])
        out,err=io.StringIO(),io.StringIO()
        with contextlib.redirect_stdout(out),contextlib.redirect_stderr(err):
            code=main([str(self.before),str(self.after),"--key","id","--value","value","--unit","unit"])
        self.assertEqual(code,2)
        self.assertEqual(out.getvalue(),"")
        self.assertIn("missing columns",err.getvalue())

    def test_installed_module_entrypoint(self):
        self.diff([self.row("1","s","a")],[self.row("1","s","b")])
        result=subprocess.run([sys.executable,"-m","measurediff",str(self.before),str(self.after),
                               "--key","id","--key","metric","--value","value","--unit","unit",
                               "--source","source","--format","json"],capture_output=True,text=True)
        self.assertEqual(result.returncode,1,result.stderr)
        self.assertEqual(json.loads(result.stdout)["summary"]["recorded_source"],{"changed":1})

if __name__=="__main__":
    unittest.main()
