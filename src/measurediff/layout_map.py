"""Strict explicit maps from independent CSV layouts into comparable keys."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from .core import InputError, UNITS


MAX_MAP_BYTES = 1024 * 1024
MAX_MEASUREMENTS = 512
MAX_KEYS = 32
RESERVED = {"metric", "value", "unit", "source", "recorded_source"}


def _unique(pairs):
    obj = {}
    for key, val in pairs:
        if key in obj:
            raise InputError("duplicate layout map field")
        obj[key] = val
    return obj


def _constant(value):
    raise InputError("invalid JSON constant")


def _text(value):
    # Header names and metric values are exact; quoted CSV headers can include
    # whitespace and line breaks. Reject empty/all-blank labels and surrogates.
    return (isinstance(value, str) and bool(value.strip())
            and not any(0xD800 <= ord(c) <= 0xDFFF or ord(c) == 0 for c in value))


def _alias(value):
    return (_text(value) and value == value.strip()
            and not any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value)
            and value not in RESERVED)


def validate_map(config):
    """Return a validated independent copy; key alias order is canonical."""
    if not isinstance(config, dict) or set(config) != {
            "schema_version", "layout", "keys", "ignore", "measurements"}:
        raise InputError("unexpected or missing layout map fields")
    if type(config["schema_version"]) is not int or config["schema_version"] != 1:
        raise InputError("layout schema_version must be 1")
    layout = config["layout"]
    if layout not in ("wide", "long"):
        raise InputError("layout must be wide or long")

    keys = config["keys"]
    if (not isinstance(keys, dict) or not 1 <= len(keys) <= MAX_KEYS
            or not all(_alias(alias) and _text(column) for alias, column in keys.items())):
        raise InputError("invalid canonical alias or source key column")

    ignore = config["ignore"]
    if (not isinstance(ignore, list) or not all(_text(x) for x in ignore)
            or len(set(ignore)) != len(ignore)):
        raise InputError("ignore must list distinct nonblank exact source columns")

    measurements = config["measurements"]
    if (not isinstance(measurements, list) or not 1 <= len(measurements) <= MAX_MEASUREMENTS
            or (layout == "long" and len(measurements) != 1)):
        raise InputError("wide map requires 1–512 measurements; long map requires exactly one")

    # Every source column belongs to exactly one role. In wide layouts only
    # unit and source may be reused by multiple measurements in that same role.
    columns = {}

    def claim(column, role):
        if not _text(column):
            raise InputError("invalid exact source column name")
        if column in columns:
            if layout == "wide" and role in {"unit", "source"} and columns[column] == role:
                return
            raise InputError("source column reused across incompatible or exclusive roles")
        columns[column] = role

    for column in keys.values():
        claim(column, "key")
    for column in ignore:
        claim(column, "ignored")
    metrics = set()
    for item in measurements:
        fields = {"metric", "value", "unit", "source"} if layout == "wide" else {
            "metric_column", "metric_aliases", "value", "unit", "source"}
        if not isinstance(item, dict) or set(item) != fields:
            raise InputError("unexpected or missing measurement map fields")
        claim(item["value"], "value")
        if layout == "wide":
            metric = item["metric"]
            if not _text(metric) or metric in metrics:
                raise InputError("duplicate or invalid declared metric")
            metrics.add(metric)
        else:
            claim(item["metric_column"], "metric")
            aliases = item["metric_aliases"]
            if aliases is not None and (not isinstance(aliases, dict) or not all(
                    _text(raw) and _text(canonical) for raw, canonical in aliases.items())):
                raise InputError("metric_aliases must be an exact string mapping or null")
        unit = item["unit"]
        if not isinstance(unit, dict):
            raise InputError("unit must select a constant or source column")
        if set(unit) == {"constant"}:
            value = unit["constant"]
            if not isinstance(value, str) or value not in UNITS:
                raise InputError("unit constant must use the supported unit vocabulary")
        elif set(unit) == {"column"}:
            claim(unit["column"], "unit")
        else:
            raise InputError("unit must select exactly one constant or column")
        source = item["source"]
        if source is not None:
            if not isinstance(source, dict) or set(source) != {"column"}:
                raise InputError("source must select one column or be null")
            claim(source["column"], "source")

    result = deepcopy(config)
    result["keys"] = dict(sorted(result["keys"].items()))
    return result


def load_map(path):
    """Read map once, retaining a SHA-256 digest of the unmodified source bytes."""
    try:
        with Path(path).open("rb") as f:
            raw = f.read(MAX_MAP_BYTES + 1)
        if len(raw) > MAX_MAP_BYTES:
            raise InputError("layout map exceeds 1 MiB")
        config = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_constant)
        return validate_map(config), sha256(raw).hexdigest()
    except InputError:
        raise
    except (OSError, ValueError, RecursionError) as exc:
        raise InputError("unreadable or invalid layout JSON") from exc


# A short alias for programmatic use.
validate = validate_map
