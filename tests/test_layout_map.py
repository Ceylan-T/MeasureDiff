"""Independent configuration tests; all map bytes synthetic."""
from copy import deepcopy
from hashlib import sha256
import io
import json
import unittest
from unittest.mock import patch

from measurediff.core import InputError
from measurediff.layout_map import load_map, validate_map


def wide():
    return {"schema_version":1,"layout":"wide","keys":{"sample":"Sample ID","batch":"Batch"},
            "ignore":["Operator"],"measurements":[
                {"metric":"duration","value":"Time","unit":{"constant":"ms"},"source":{"column":"Raw"}},
                {"metric":"mass","value":"Weight","unit":{"column":"Units"},"source":{"column":"Raw"}}
            ]}


def long():
    return {"schema_version":1,"layout":"long","keys":{"sample":"Sample ID","batch":"Batch"},
            "ignore":[],"measurements":[{"metric_column":"Metric","metric_aliases":None,
                    "value":"Value","unit":{"column":"Unit"},"source":None}]}


class LayoutMapTests(unittest.TestCase):
    def test_normalizes_only_key_order_and_copies(self):
        obj = wide()
        obj["measurements"][1]["value"] = " Weight\n(g) "
        validated = validate_map(obj)
        self.assertEqual(list(validated["keys"]), ["batch","sample"])
        self.assertEqual(validated["measurements"][1]["value"], " Weight\n(g) ")
        validated["keys"]["sample"] = "different"
        self.assertEqual(obj["keys"]["sample"], "Sample ID")
        self.assertIsNone(validate_map(long())["measurements"][0]["metric_aliases"])

    def test_strict_fields_and_version(self):
        for mutation in ({"schema_version":True},{"schema_version":2},{"layout":[]},
                         {"unknown":0},{"ignore":"text"},{"ignore":["dup","dup"]},
                         {"keys":{}},{"measurements":[]}):
            with self.subTest(mutation=mutation), self.assertRaises(InputError):
                validate_map(dict(wide(), **mutation))
        for alias in ("metric","value","unit","source","recorded_source"," "," x ","\ud800"):
            with self.subTest(alias=alias), self.assertRaises(InputError):
                validate_map(dict(wide(),keys={alias:"Sample ID"}))

    def test_column_roles_and_duplicates(self):
        for value in ("Time","Sample ID","Raw","Units","Operator"):
            obj = wide()
            obj["measurements"][1]["value"] = value
            with self.subTest(value=value), self.assertRaises(InputError):
                validate_map(obj)
        obj = wide()
        obj["measurements"][0]["unit"] = {"column":"Units"}
        # Shared columns are allowed only for unit or source in same role.
        self.assertEqual(validate_map(obj)["measurements"][0]["unit"], {"column":"Units"})
        obj["measurements"][1]["source"] = {"column":"Units"}
        with self.assertRaises(InputError):
            validate_map(obj)
        obj = wide()
        obj["measurements"][1]["metric"] = "duration"
        with self.assertRaises(InputError):
            validate_map(obj)

    def test_long_map_and_unit_errors(self):
        obj = long()
        obj["measurements"][0]["metric_aliases"] = {"elapsed":"duration","t":"duration"}
        self.assertEqual(validate_map(obj), obj)
        for update in ({"metric_aliases":[]},{"metric_aliases":{"": "x"}},
                       {"metric_aliases":{"a": ""}},{"unit":{"constant":"not-a-unit"}},
                       {"unit":{"constant":"s","column":"Unit"}},{"source":{"constant":"x"}},
                       {"value":"Metric"}):
            invalid = deepcopy(obj)
            invalid["measurements"][0].update(update)
            with self.subTest(update=update), self.assertRaises(InputError):
                validate_map(invalid)
        obj["measurements"].append(deepcopy(obj["measurements"][0]))
        with self.assertRaises(InputError):
            validate_map(obj)

    def test_raw_hash_and_strict_json(self):
        raw = json.dumps(wide(), ensure_ascii=True).encode() + b"\n"
        with patch("pathlib.Path.open", return_value=io.BytesIO(raw)):
            obj, digest = load_map("m.json")
        self.assertEqual(obj, validate_map(wide()))
        self.assertEqual(digest, sha256(raw).hexdigest())
        for bad in (raw.replace(b'"schema_version": 1', b'"schema_version": 1, "schema_version": 1'),
                    b"\xff", b" " * (1024*1024+1), b'{"schema_version":NaN}',
                    b'{"schema_version":' + b"9" * 5000 + b"}"):
            with patch("pathlib.Path.open", return_value=io.BytesIO(bad)):
                with self.assertRaises(InputError):
                    load_map("invalid.json")
