"""Reader-level checks for bounded expansion and explicit lineage."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from measurediff.core import InputError
from measurediff.layout_read import read_layout


WIDE = {"schema_version":1,"layout":"wide","keys":{"sample":"Sample","run":"Run"},
        "ignore":["Notes"],"measurements":[
            {"metric":"duration","value":"Duration","unit":{"constant":"ms"},"source":None},
            {"metric":"volume","value":"Volume","unit":{"column":"U"},"source":{"column":"Ref"}}]}
LONG = {"schema_version":1,"layout":"long","keys":{"sample":"Sample","run":"Run"},
        "ignore":[],"measurements":[{"metric_column":"Metric","metric_aliases":{"elapsed":"duration","time":"duration"},
                                     "value":"Value","unit":{"column":"U"},"source":None}]}


class LayoutReaderTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.file = Path(temp.name)/"raw.csv"

    def run_layout(self, raw, mapping):
        self.file.write_bytes(raw)
        return read_layout(self.file,mapping,"a"*64)

    def test_wide_lineage_and_blank(self):
        raw = b'Sample,Duration,Run,Notes,Volume,U,Ref\n007,1000,R1,"note\nmore",,mL,\n'
        rows, meta = self.run_layout(raw,WIDE)
        a=rows[("R1","007","duration")]
        b=rows[("R1","007","volume")]
        self.assertEqual(a["line_start"],2)
        self.assertEqual(a["line_end"],3)
        self.assertEqual(a["quantity"]["coefficient"],"1")
        self.assertEqual(a["origin"]["unit"],{"constant":"ms"})
        self.assertEqual(a["origin"]["value_column"],"Duration")
        self.assertIsNone(a["source"])
        self.assertEqual(b["source"],"")
        self.assertEqual(b["quantity"]["status"],"missing")
        self.assertEqual(b["origin"]["source"],{"column":"Ref"})
        self.assertEqual(meta["raw_rows"],1)
        self.assertEqual(meta["expanded_rows"],2)

    def test_long_aliases_duplicate_and_unknown(self):
        header=b"Sample,Run,Metric,Value,U\n"
        rows,_=self.run_layout(header+b"007,R1,elapsed,1,s\n",LONG)
        self.assertEqual(rows[("R1","007","duration")]["origin"]["metric"],
                         {"column":"Metric","raw":"elapsed"})
        for tail in (b"007,R1,elapsed,1,s\n007,R1,time,1,s\n", b"007,R1,unknown,1,s\n"):
            with self.assertRaises(InputError):
                self.run_layout(header+tail,LONG)

    def test_bounds_width_and_declared_columns(self):
        raw=b"Sample,Run,Metric,Value,U\n007,R1,elapsed,1,s\n"
        with patch("measurediff.layout_read.MAX_RECORDS",0),self.assertRaises(InputError):
            self.run_layout(raw,LONG)
        with patch("measurediff.layout_read.MAX_INPUT_BYTES",4),self.assertRaises(InputError):
            self.run_layout(raw,LONG)
        for body in (raw.replace(b",U\n", b",U,unknown\n"),raw+b"truncated,1\n"):
            with self.assertRaises(InputError):
                self.run_layout(body,LONG)
