"""Explicit baseline-relative tolerance policies, evaluated with exact rationals."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

from .core import InputError, UNITS, _quantity

MAX_POLICY_BYTES = 1024 * 1024
MAX_RULES = 512
FLAGS = {"representation", "recorded_source", "unknown_source"}


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InputError("duplicate JSON policy field")
        result[key] = value
    return result


def _constant(value):
    raise InputError("non-finite JSON policy value")


def _fraction(q):
    exponent = q["exponent"]
    # _quantity bounds the source Decimal exponent and text length; unit
    # scaling and stripping trailing zeroes can expand the canonical exponent.
    if type(exponent) is not int or abs(exponent) > 1300:
        raise InputError("quantity exponent outside policy arithmetic bound")
    n = int(q["coefficient"])
    return Fraction(n * 10**exponent) if exponent >= 0 else Fraction(n, 10**(-exponent))


def _threshold(text, unit):
    if not isinstance(text, str):
        raise InputError("tolerance must be a decimal string, not a JSON number")
    q = _quantity(text, unit)
    if q["status"] != "known" or q["coefficient"].startswith("-"):
        raise InputError("tolerances must be finite nonnegative decimals in supported units")
    return _fraction(q)


def _scalar(value):
    return isinstance(value, str) and not any(0xD800 <= ord(c) <= 0xDFFF for c in value)


def _fields(value, expected, label):
    if not isinstance(value, dict) or set(value) != expected:
        raise InputError("unexpected or missing " + label + " fields")


def _read_policy(path, columns):
    try:
        with Path(path).open("rb") as f:
            raw = f.read(MAX_POLICY_BYTES + 1)
        if len(raw) > MAX_POLICY_BYTES:
            raise InputError("policy exceeds 1 MiB")
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_constant)
    except InputError:
        raise
    except (OSError, ValueError, RecursionError) as exc:
        raise InputError("invalid UTF-8 JSON policy") from exc
    _fields(obj, {"schema_version", "rules", "fail_on"}, "policy")
    if type(obj["schema_version"]) is not int or obj["schema_version"] != 1:
        raise InputError("unsupported policy schema")
    flags = obj["fail_on"]
    if (not isinstance(flags, list) or any(not isinstance(f, str) or f not in FLAGS for f in flags)
            or len(set(flags)) != len(flags)):
        raise InputError("invalid or duplicate fail_on flag")
    if columns["source"] is None and ({"recorded_source", "unknown_source"} & set(flags)):
        raise InputError("source policy requires selecting --source")
    if not isinstance(obj["rules"], list) or len(obj["rules"]) > MAX_RULES:
        raise InputError("policy rules must be a list of at most 512 rules")
    rules = []
    seen_names = set()
    for rule in obj["rules"]:
        _fields(rule, {"name", "match", "unit", "absolute", "relative"}, "rule")
        name, match, unit = rule["name"], rule["match"], rule["unit"]
        if not _scalar(name) or not name.strip() or name in seen_names:
            raise InputError("empty or duplicate rule name")
        seen_names.add(name)
        if not isinstance(match, dict) or not set(match) <= set(columns["keys"]):
            raise InputError("rule match must map declared key columns")
        if any(not _scalar(v) or not v for v in match.values()):
            raise InputError("rule match values must be nonempty exact strings")
        if not isinstance(unit, str) or unit not in UNITS:
            raise InputError("unknown rule unit")
        abs_tol = _threshold(rule["absolute"], unit)
        rel_tol = _threshold(rule["relative"], "s")
        dimension = UNITS[unit][0]
        for old, *_ in rules:
            # Rules must be disjoint over all potential exact key tuples, not
            # merely today's rows; an empty match is therefore global.
            if all(old["match"][key] == match[key] for key in old["match"].keys() & match.keys()):
                raise InputError("overlapping rule selectors")
        rules.append((rule, dimension, abs_tol, rel_tol))
    return {**obj, "sha256": sha256(raw).hexdigest()}, rules


def apply_policy(report, path):
    """Annotate a fresh report in place with an opt-in independent policy axis."""
    return _apply_loaded_policy(report, _read_policy(path, report["columns"]))


def _apply_loaded_policy(report, loaded):
    meta, rules = loaded
    flags = set(meta["fail_on"])
    for row in report["records"]:
        matched = next((entry for entry in rules if all(
            row["key"][k] == v for k, v in entry[0]["match"].items()
        )), None)
        info = {"rule": matched[0]["name"] if matched else None,
                "status": "not_applicable", "delta": None, "limit": None,
                "base_unit": None, "violations": []}
        problems = info["violations"]
        q = [side["quantity"] for side in (row["before"], row["after"]) if side is not None]
        if row["identity"] != "matched":
            problems.append(row["identity"])
        if row["physical"] == "missingness_changed":
            problems.append("missingness_changed")
        if any(x["status"] == "invalid" for x in q) or row["physical"] == "incompatible_dimension":
            info["status"] = "incomparable"
            problems.append("incomparable_measurement")
        elif matched and any(x["status"] == "known" and x["dimension"] != matched[1] for x in q):
            info["status"] = "incomparable"
            problems.append("rule_dimension_mismatch")
        elif len(q) == 2 and all(x["status"] == "known" for x in q):
            before, after = map(_fraction, q)
            delta = abs(after - before)
            limit = max(matched[2], matched[3] * abs(before)) if matched else Fraction(0)
            info.update(delta=str(delta), limit=str(limit), base_unit=q[0]["base_unit"])
            if delta == 0:
                info["status"] = "exact_equal"
            elif delta <= limit:
                info["status"] = "within_tolerance"
            else:
                info["status"] = "outside_tolerance"
                problems.append("outside_tolerance")
        if row["identity"] == "matched":
            if "representation" in flags and row["representation"] != "equal":
                problems.append("representation_changed")
            if "recorded_source" in flags and row["recorded_source"] == "changed":
                problems.append("recorded_source_changed")
            if "unknown_source" in flags and row["recorded_source"] == "unknown":
                problems.append("recorded_source_unknown")
        row["policy"] = info
    statuses = Counter(row["policy"]["status"] for row in report["records"])
    violations = sum(bool(row["policy"]["violations"]) for row in report["records"])
    report.update(schema_version=2, policy=meta, has_policy_violations=bool(violations),
                  has_policy_incomparable_measurements=bool(statuses["incomparable"]))
    report["summary"].update(policy_status=dict(sorted(statuses.items())),
                             policy_violations=violations)
    return report
