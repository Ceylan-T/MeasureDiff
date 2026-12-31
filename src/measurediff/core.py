"""A narrow exact comparator, not a general unit library or scientific validator."""
from __future__ import annotations

import csv
import hashlib
import io
import re
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Sequence

# Every conversion is an exact power of ten. Dimension names are deliberately
# distinct, and there are no inferred, affine, logarithmic or compound units.
UNITS = {
    "s": ("time", 0), "ms": ("time", -3), "us": ("time", -6), "µs": ("time", -6),
    "m": ("length", 0), "cm": ("length", -2), "mm": ("length", -3),
    "um": ("length", -6), "µm": ("length", -6),
    "g": ("mass", 0), "mg": ("mass", -3), "ug": ("mass", -6),
    "µg": ("mass", -6), "ng": ("mass", -9), "kg": ("mass", 3),
    "L": ("volume", 0), "mL": ("volume", -3), "uL": ("volume", -6),
    "µL": ("volume", -6), "nL": ("volume", -9),
    "M": ("molar_concentration", 0), "mM": ("molar_concentration", -3),
    "uM": ("molar_concentration", -6), "µM": ("molar_concentration", -6),
    "nM": ("molar_concentration", -9),
}
BASE_UNITS = {"time":"s", "length":"m", "mass":"g", "volume":"L",
              "molar_concentration":"M"}
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z")

class InputError(ValueError):
    """Malformed CSV or ambiguous identity: no comparison is safe."""

def _quantity(value: str, unit: str) -> dict:
    if value == "":
        return {"status": "missing"}
    if unit not in UNITS:
        return {"status": "invalid", "reason": "unknown_unit"}
    if len(value) > 256 or not _NUMBER.fullmatch(value):
        return {"status": "invalid", "reason": "invalid_decimal"}
    try:
        dec = Decimal(value)
    except InvalidOperation:
        return {"status": "invalid", "reason": "invalid_decimal"}
    tup = dec.as_tuple()
    if not dec.is_finite() or abs(tup.exponent) > 1000:
        return {"status": "invalid", "reason": "decimal_exponent_out_of_range"}
    dimension, power = UNITS[unit]
    # Canonical coefficient/exponent without arithmetic in the active Decimal
    # context: even a low-precision context cannot round this conversion.
    digits = list(tup.digits)
    exponent = tup.exponent + power
    if not any(digits):
        coefficient = "0"
        exponent = 0
    else:
        while digits[-1] == 0:
            digits.pop()
            exponent += 1
        coefficient = ("-" if tup.sign else "") + "".join(map(str, digits))
    return {"status": "known", "dimension": dimension,
            "base_unit": BASE_UNITS[dimension], "coefficient": coefficient,
            "exponent": exponent}

def _read(path: Path, keys: Sequence[str], value: str, unit: str,
          source: str | None, *, max_bytes: int | None = None) -> tuple[dict, dict]:
    try:
        if max_bytes is None:
            raw = path.read_bytes()
        else:
            with path.open("rb") as f:
                raw = f.read(max_bytes + 1)
            if len(raw) > max_bytes:
                raise InputError(f"{path.name}: exceeds suite per-file byte limit")
        # BOM accepted; no normalization of the contents or keys.
        stream = io.StringIO(raw.decode("utf-8-sig"), newline="")
    except (OSError, UnicodeError) as exc:
        raise InputError(f"{path.name}: unreadable UTF-8 CSV: {exc}") from exc
    reader = csv.reader(stream, strict=True)
    rows = {}
    try:
        header = next(reader, None)
        if not header or any(not name for name in header) or len(set(header)) != len(header):
            raise InputError(f"{path.name}: empty or duplicate header")
        required = (*keys, value, unit)
        missing = [name for name in required if name not in header]
        if missing:
            raise InputError(f"{path.name}: missing columns {missing!r}")
        source_available = source is not None and source in header
        while True:
            first = reader.line_num + 1
            row = next(reader, None)
            if row is None:
                break
            last = reader.line_num
            if len(row) != len(header):
                raise InputError(f"{path.name}: lines {first}-{last}: wrong field count")
            fields = dict(zip(header, row))
            key = tuple(fields[k] for k in keys)
            if any(k == "" for k in key):
                raise InputError(f"{path.name}: line {first}: empty key component")
            if key in rows:
                raise InputError(f"{path.name}: duplicate key {key!r} at lines "
                                 f"{rows[key]['line_start']} and {first}")
            val, u = fields[value], fields[unit]
            rows[key] = {"line_start": first, "line_end": last,
                         "value": val, "unit": u,
                         "source": fields[source] if source_available else None,
                         "quantity": _quantity(val, u)}
    except csv.Error as exc:
        raise InputError(f"{path.name}: line {reader.line_num}: malformed CSV: {exc}") from exc
    return rows, {"file": path.name, "sha256": hashlib.sha256(raw).hexdigest(),
                  "rows": len(rows), "source_column_present": source_available}

def _physical(old: dict, new: dict) -> str:
    a, b = old["quantity"], new["quantity"]
    if "invalid" in (a["status"], b["status"]):
        return "incomparable"
    if a["status"] == b["status"] == "missing":
        return "both_missing"
    if "missing" in (a["status"], b["status"]):
        return "missingness_changed"
    if a["dimension"] != b["dimension"]:
        return "incompatible_dimension"
    return "equal" if a == b else "changed"

def _representation(old: dict, new: dict) -> str:
    value_changed = old["value"] != new["value"]
    unit_changed = old["unit"] != new["unit"]
    if value_changed and unit_changed:
        return "value_and_unit_changed"
    if value_changed:
        return "value_text_changed"
    if unit_changed:
        return "unit_changed"
    return "equal"

def _source(old: dict, new: dict) -> str:
    a, b = old["source"], new["source"]
    if a in (None, "") or b in (None, ""):
        return "unknown"
    return "equal" if a == b else "changed"

def _columns(keys, value, unit, source):
    if isinstance(keys, str):
        raise InputError("keys must be a sequence of column names")
    names = [*keys, value, unit] + ([source] if source is not None else [])
    if not keys or any(not isinstance(n, str) or not n for n in names) or len(set(names)) != len(names):
        raise InputError("key, value, unit and source columns must be distinct nonempty names")
    return {"keys": list(keys), "value": value, "unit": unit, "source": source}


def _compare_rows(before_rows, before_meta, after_rows, after_meta, columns):
    keys = columns["keys"]
    records = []
    for key in sorted(before_rows.keys() | after_rows.keys()):
        old, new = before_rows.get(key), after_rows.get(key)
        if old is None or new is None:
            identity = "added" if old is None else "removed"
            physical = representation = provenance = "not_applicable"
        else:
            identity = "matched"
            physical = _physical(old, new)
            representation = _representation(old, new)
            provenance = _source(old, new)
        records.append({"key": dict(zip(keys, key)), "identity": identity,
                        "physical": physical, "representation": representation,
                        "recorded_source": provenance, "before": old, "after": new})
    axes = ("identity", "physical", "representation", "recorded_source")
    summary = {axis: dict(sorted(Counter(r[axis] for r in records).items()))
               for axis in axes}
    summary["invalid_measurements"] = sum(
        side["quantity"]["status"] == "invalid"
        for r in records for side in (r["before"], r["after"]) if side is not None)
    has_differences = any(
        r["identity"] != "matched" or r["physical"] not in ("equal", "both_missing")
        or r["representation"] != "equal" or r["recorded_source"] == "changed"
        for r in records)
    inconclusive = bool(summary["invalid_measurements"] or
                        summary["physical"].get("incompatible_dimension", 0))
    result = {"schema_version": 1, "before": before_meta, "after": after_meta,
            "columns": dict(columns),
            "summary": summary, "has_differences": has_differences,
            "has_incomparable_measurements": inconclusive, "records": records}

    return result


def compare(before: str | Path, after: str | Path, *, keys: Sequence[str],
            value: str, unit: str, source: str | None = None,
            policy: str | Path | None = None) -> dict:
    """Return deterministic JSON-compatible comparison, preserving original text.

    Keys and values are exact; a recorded source string is not verified provenance.
    Each row is a declared measurement; unselected columns are outside scope.
    """
    columns = _columns(keys, value, unit, source)
    before_rows, before_meta = _read(Path(before), columns["keys"], value, unit, source)
    after_rows, after_meta = _read(Path(after), columns["keys"], value, unit, source)
    result = _compare_rows(before_rows, before_meta, after_rows, after_meta, columns)
    if policy is not None:
        from .policy import apply_policy
        return apply_policy(result, policy)
    return result
