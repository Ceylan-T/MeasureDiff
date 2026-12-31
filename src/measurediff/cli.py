"""CLI with deterministic JSON and concise text output."""
import argparse
import json
import sys

from . import InputError, __version__, compare

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before")
    p.add_argument("after")
    p.add_argument("--key", action="append", required=True, dest="keys",
                   help="Exact key column; repeat for a composite key.")
    p.add_argument("--value", required=True)
    p.add_argument("--unit", required=True)
    p.add_argument("--source", help="Optional recorded source column.")
    p.add_argument("--format", choices=("text", "json", "html"), default="text")
    p.add_argument("--policy", help="Optional JSON tolerance policy; governs CI exit status.")
    p.add_argument("--version", action="version", version=__version__)
    args = p.parse_args(argv)
    try:
        result = compare(args.before, args.after, keys=args.keys,
                         value=args.value, unit=args.unit, source=args.source, policy=args.policy)
    except InputError as exc:
        print(f"measurediff: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.format == "html":
        from .report import render_html
        print(render_html(result))
    else:
        for axis, counts in result["summary"].items():
            print(f"{axis}: {json.dumps(counts, ensure_ascii=False)}")
        for row in result["records"]:
            if (row["identity"] == "matched" and
                row["physical"] in ("equal", "both_missing") and
                row["representation"] == "equal" and
                row["recorded_source"] != "changed" and not row.get("policy", {}).get("violations")):
                continue
            old, new = row["before"], row["after"]
            spans = [f"{s['line_start']}-{s['line_end']}" if s else "-" for s in (old,new)]
            policy_text = ""
            if "policy" in row:
                decision = row["policy"]
                policy_text = f" | policy={decision['status']}; violations={decision['violations']}"
            print(f"{json.dumps(row['key'], ensure_ascii=False)}: "
                  f"{row['identity']} | {row['physical']} | "
                  f"{row['representation']} | source={row['recorded_source']} "
                  f"(lines {spans[0]} → {spans[1]}){policy_text}")
    if result["has_incomparable_measurements"] or result.get("has_policy_incomparable_measurements"):
        return 2
    return int(result.get("has_policy_violations", result["has_differences"]))

if __name__ == "__main__":
    raise SystemExit(main())
