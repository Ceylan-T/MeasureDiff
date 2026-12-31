"""Bounded, explicit CSV layout normalization with original-cell lineage."""
import csv
import hashlib
import io
from pathlib import Path

from .core import InputError, _quantity

MAX_INPUT_BYTES = 8 * 1024 * 1024
MAX_RECORDS = 100_000


def read_layout(path, manifest, map_sha):
    """Expand a prevalidated map; never infer a metric or a missing column.

    The returned values and units use the existing core comparison contract.
    Lineage identifies the actual CSV record span and original column, or the
    map constant; it makes no independent authenticity claim.
    """
    path = Path(path)
    try:
        with path.open("rb") as source:
            raw = source.read(MAX_INPUT_BYTES + 1)
        if len(raw) > MAX_INPUT_BYTES:
            raise InputError(f"{path.name}: exceeds layout per-file byte limit")
        stream = io.StringIO(raw.decode("utf-8-sig"), newline="")
    except (OSError, UnicodeError) as exc:
        raise InputError(f"{path.name}: unreadable UTF-8 CSV: {exc}") from exc
    reader = csv.reader(stream, strict=True)
    keys = dict(sorted(manifest["keys"].items()))
    specs = manifest["measurements"]
    layout = manifest["layout"]
    claimed = set(keys.values()) | set(manifest["ignore"])
    source_available = False
    for spec in specs:
        claimed.add(spec["value"])
        if layout == "long":
            claimed.add(spec["metric_column"])
        if "column" in spec["unit"]:
            claimed.add(spec["unit"]["column"])
        if spec["source"] is not None:
            source_available = True
            claimed.add(spec["source"]["column"])
    rows = {}
    raw_rows = 0
    try:
        header = next(reader, None)
        if not header or any(not name for name in header) or len(set(header)) != len(header):
            raise InputError(f"{path.name}: empty or duplicate header")
        absent, undeclared = claimed - set(header), set(header) - claimed
        if absent or undeclared:
            raise InputError(f"{path.name}: unmapped or missing columns: "
                             f"missing={sorted(absent)!r}, unmapped={sorted(undeclared)!r}")
        while True:
            first = reader.line_num + 1
            row = next(reader, None)
            if row is None:
                break
            last = reader.line_num
            raw_rows += 1
            if len(row) != len(header):
                raise InputError(f"{path.name}: lines {first}-{last}: wrong field count")
            fields = dict(zip(header, row))
            identity = tuple(fields[col] for col in keys.values())
            if any(value == "" for value in identity):
                raise InputError(f"{path.name}: line {first}: empty key component")
            for spec in specs:
                if len(rows) >= MAX_RECORDS:
                    raise InputError(f"{path.name}: exceeds expanded layout row limit")
                if layout == "wide":
                    metric = spec["metric"]
                    metric_origin = {"constant": metric}
                else:
                    column = spec["metric_column"]
                    raw_metric = fields[column]
                    if not raw_metric:
                        raise InputError(f"{path.name}: line {first}: empty raw metric")
                    aliases = spec["metric_aliases"]
                    if aliases is not None:
                        if raw_metric not in aliases:
                            raise InputError(f"{path.name}: line {first}: unmapped metric {raw_metric!r}")
                        metric = aliases[raw_metric]
                    else:
                        metric = raw_metric
                    metric_origin = {"column": column, "raw": raw_metric}
                key = (*identity, metric)
                if key in rows:
                    raise InputError(f"{path.name}: duplicate normalized key {key!r} at lines "
                                     f"{rows[key]['line_start']} and {first}")
                unit_origin = spec["unit"]
                val = fields[spec["value"]]
                unit = fields[unit_origin["column"]] if "column" in unit_origin else unit_origin["constant"]
                source_origin = spec["source"]
                rows[key] = dict(line_start=first, line_end=last, value=val, unit=unit,
                                 source=fields[source_origin["column"]] if source_origin else None,
                                 quantity=_quantity(val, unit),
                                 origin=dict(map_sha256=map_sha, layout=layout,
                                             key_columns=dict(keys), value_column=spec["value"],
                                             unit=dict(unit_origin),
                                             source=dict(source_origin) if source_origin else None,
                                             metric=metric_origin))
    except csv.Error as exc:
        raise InputError(f"{path.name}: line {reader.line_num}: malformed CSV: {exc}") from exc
    return rows, dict(file=path.name, sha256=hashlib.sha256(raw).hexdigest(),
                      rows=len(rows), source_column_present=source_available,
                      layout=layout, map_sha256=map_sha, raw_rows=raw_rows, expanded_rows=len(rows))
