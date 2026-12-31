"""Compare many scientific exports to one baseline without averaging failures."""
import argparse
from collections import Counter
from fractions import Fraction
import json
import io
from pathlib import Path
import sys

from .core import InputError, _columns, _read, _compare_rows
from .policy import _read_policy, _apply_loaded_policy

MAX_CANDIDATES = 32
MAX_INPUT_BYTES = 8 * 1024 * 1024
MAX_RECORDS = 100_000
MAX_REPORT_BYTES = 64 * 1024 * 1024


def _exit(report):
    if report["has_incomparable_measurements"] or report.get("has_policy_incomparable_measurements"):
        return 2
    return int(report.get("has_policy_violations", report["has_differences"]))


def _violation(row):
    if "policy" in row:
        return bool(row["policy"]["violations"])
    return (row["identity"] != "matched" or row["physical"] not in ("equal", "both_missing")
            or row["representation"] != "equal" or row["recorded_source"] == "changed")


def _incomparable(row):
    return (row["physical"] in ("incomparable", "incompatible_dimension")
            or row.get("policy", {}).get("status") == "incomparable"
            or any(s is not None and s["quantity"]["status"] == "invalid"
                   for s in (row["before"], row["after"])))


def _new_coverage(key, columns, total):
    return {"key": dict(zip(columns["keys"], key)), "expected_candidates": total,
            "candidate_errors": 0, "present": 0, "absent": 0,
            "known_comparable": 0, "both_missing": 0, "missingness_changed": 0,
            "incomparable": 0, "violations": 0, "zero_budget_violations": 0,
            "worst_limit_ratio": None, "worst_candidate": None}


def _cover(entry, row, label):
    matched = row["identity"] == "matched"
    entry["present" if matched else "absent"] += 1
    if matched and row["physical"] in ("equal", "changed"):
        entry["known_comparable"] += 1
    if row["physical"] == "both_missing":
        entry["both_missing"] += 1
    if row["physical"] == "missingness_changed":
        entry["missingness_changed"] += 1
    if _incomparable(row):
        entry["incomparable"] += 1
    if _violation(row):
        entry["violations"] += 1
    policy = row.get("policy", {})
    if policy.get("delta") is None:
        return
    delta, limit = Fraction(policy["delta"]), Fraction(policy["limit"])
    if limit == 0:
        if delta > 0:
            entry["zero_budget_violations"] += 1
        return
    ratio = delta / limit
    previous = entry["worst_limit_ratio"]
    if previous is None or ratio > Fraction(previous):
        entry["worst_limit_ratio"] = str(ratio)
        entry["worst_candidate"] = label


def compare_suite(baseline, candidates, *, keys, value, unit, source=None, policy=None):
    """Build a complete bounded suite; candidates is an ordered iterable of (label,path)."""
    columns = _columns(keys, value, unit, source)
    pairs = []
    all_labels = set()
    for label, path in candidates:
        if len(pairs) >= MAX_CANDIDATES:
            raise InputError("suite supports at most 32 candidates")
        if (not isinstance(label, str) or not label.strip() or len(label) > 128
                or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in label)
                or label in all_labels):
            raise InputError("candidate labels must be nonempty, unique strings of at most 128 characters")
        all_labels.add(label)
        pairs.append((label, Path(path)))
    if not pairs:
        raise InputError("provide at least one candidate")
    before_rows, before = _read(Path(baseline), columns["keys"], value, unit, source,
                                max_bytes=MAX_INPUT_BYTES)
    loaded = _read_policy(policy, columns) if policy is not None else None
    if len(before_rows) * len(pairs) > MAX_RECORDS:
        raise InputError("suite exceeds 100,000 baseline-key/candidate opportunities")
    coverage = {k: _new_coverage(k, columns, len(pairs)) for k in sorted(before_rows)}
    detailed = 0
    reports = []
    errors = 0
    for label, path in pairs:
        try:
            new_rows, after = _read(path, columns["keys"], value, unit, source, max_bytes=MAX_INPUT_BYTES)
        except InputError as exc:
            reports.append({"label": label, "exit_code": 2, "error": str(exc),
                            "report": None, "added_keys": None})
            errors += 1
            continue
        detailed += len(before_rows.keys() | new_rows.keys())
        if detailed > MAX_RECORDS:
            raise InputError("suite exceeds 100,000 aggregate detailed records")
        report = _compare_rows(before_rows, before, new_rows, after, columns)
        if loaded is not None:
            report = _apply_loaded_policy(report, loaded)
        for row in report["records"]:
            key = tuple(row["key"][k] for k in columns["keys"])
            if key in coverage:
                _cover(coverage[key], row, label)
        reports.append({"label": label, "exit_code": _exit(report), "report": report,
                        "error": None, "added_keys": report["summary"]["identity"].get("added", 0)})
    for entry in coverage.values():
        entry["candidate_errors"] = errors
    counts = Counter(r["exit_code"] for r in reports)
    return {"schema_version": 1, "kind": "measurediff-suite",
            "baseline": before, "columns": columns,
            "policy": None if loaded is None else loaded[0],
            "summary": {"candidates": len(pairs), "passed": counts[0],
                        "differences_or_violations": counts[1], "inconclusive": counts[2],
                        "candidate_input_errors": errors, "aggregate_detailed_records": detailed},
            "exit_code": max(counts), "candidates": reports, "coverage": list(coverage.values())}


def _json(result):
    encoder = json.JSONEncoder(ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    pieces = io.StringIO()
    size = 0
    for part in encoder.iterencode(result):
        size += len(part)
        if size > MAX_REPORT_BYTES:
            raise InputError("suite report exceeds 64 MiB")
        pieces.write(part)
    return pieces.getvalue()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline")
    p.add_argument("--candidate", required=True, action="append", metavar="LABEL=CSV")
    p.add_argument("--key", required=True, action="append", dest="keys")
    p.add_argument("--value", required=True)
    p.add_argument("--unit", required=True)
    p.add_argument("--source")
    p.add_argument("--policy")
    p.add_argument("--format", choices=("json", "html"), default="json")
    args = p.parse_args(argv)
    try:
        pairs = []
        for text in args.candidate:
            label, equal, path = text.partition("=")
            if not equal or not path:
                raise InputError("candidate must be LABEL=CSV")
            pairs.append((label, path))
        report = compare_suite(args.baseline, pairs, keys=args.keys, value=args.value,
                               unit=args.unit, source=args.source, policy=args.policy)
        raw = _json(report)
        if args.format == "html":
            from .suite_report import render
            raw = render(raw)
    except InputError as exc:
        print(f"measurediff-suite: {exc}", file=sys.stderr)
        return 2
    print(raw)
    return report["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
