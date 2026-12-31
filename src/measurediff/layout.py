"""Compare explicitly mapped long or wide CSVs with original-cell lineage."""
import argparse
import io
import json
from pathlib import Path
import sys

from .core import InputError, _columns, _compare_rows
from .layout_map import load_map
from .layout_read import read_layout
from .policy import apply_policy

MAX_COMPARISON_ROWS = 100_000
MAX_REPORT_BYTES = 64 * 1024 * 1024


def compare_layouts(before, after, *, before_map, after_map, policy=None):
    """Map source layouts in memory, compare by canonical exact keys.

    A mapping is an explicit user declaration, not a demonstration of
    measurement equivalence or source authenticity. No normalized CSV is
    silently written, and original source positions remain in each record.
    """
    bm, before_sha = load_map(Path(before_map))
    am, after_sha = load_map(Path(after_map))
    if set(bm["keys"]) != set(am["keys"]):
        raise InputError("maps must declare identical canonical key aliases")
    keys = sorted(bm["keys"]) + ["metric"]
    source = "recorded_source" if any(
        item["source"] is not None for m in (bm, am) for item in m["measurements"]
    ) else None
    columns = _columns(keys, "value", "unit", source)
    before_rows, before_meta = read_layout(Path(before), bm, before_sha)
    after_rows, after_meta = read_layout(Path(after), am, after_sha)
    if len(before_rows.keys() | after_rows.keys()) > MAX_COMPARISON_ROWS:
        raise InputError("layout comparison exceeds 100,000 distinct measurement keys")
    result = _compare_rows(before_rows, before_meta, after_rows, after_meta, columns)
    if policy is not None:
        result = apply_policy(result, policy)
    result.update(schema_version=3, layout={"before_map": bm, "after_map": am})
    return result


def _serialize(report):
    encoder = json.JSONEncoder(ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    output = io.StringIO()
    count = 0
    for part in encoder.iterencode(report):
        count += len(part)
        if count > MAX_REPORT_BYTES:
            raise InputError("layout comparison report exceeds 64 MiB")
        output.write(part)
    return output.getvalue()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    p.add_argument("--before-map", required=True, type=Path)
    p.add_argument("--after-map", required=True, type=Path)
    p.add_argument("--policy", type=Path, help="Optional JSON tolerance policy")
    p.add_argument("--format", choices=("json", "html"), default="json")
    args = p.parse_args(argv)
    try:
        report = compare_layouts(args.before, args.after, before_map=args.before_map,
                                 after_map=args.after_map, policy=args.policy)
        raw = _serialize(report)
        if args.format == "html":
            from .report import render_html
            raw = render_html(report)
            if len(raw.encode("utf-8")) > MAX_REPORT_BYTES:
                raise InputError("layout HTML report exceeds 64 MiB")
    except (OSError, ValueError, RecursionError) as exc:
        print(f"measurediff-layout: {exc}", file=sys.stderr)
        return 2
    print(raw)
    if report["has_incomparable_measurements"] or report.get("has_policy_incomparable_measurements"):
        return 2
    return int(report.get("has_policy_violations", report["has_differences"]))


if __name__ == "__main__":
    raise SystemExit(main())
