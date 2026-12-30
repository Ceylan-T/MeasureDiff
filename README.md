# MeasureDiff

[简体中文](README.zh-CN.md)

A small, offline CLI for comparing two **versions of a scientific measurement export**. Unlike a plain numeric CSV diff, it separates three questions: did the physical quantity change, did the recorded value/unit text change, and did the recorded source reference change?

Example: 1 s → 1000 ms is physically equal, but the representation changed. If the raw-file reference also changes, that is a separate finding. MeasureDiff preserves exact composite identifiers (e.g. `007` ≠ `7`) and refuses ambiguous duplicate keys instead of pairing randomly.

## Install

Python 3.10+; no runtime dependencies.

```bash
python -m pip install .
```

## Run

The bundled synthetic example covers unit conversion, a real value change, blank versus zero, provenance-only changes, and added/removed rows.

```bash
measurediff examples/before.csv examples/after.csv --key sample --key metric --value value --unit unit --source source
```

For a machine-readable review with original cells, physical CSV line spans, exact normalized quantities, and SHA-256 of both input files:

```bash
measurediff examples/before.csv examples/after.csv --key sample --key metric --value value --unit unit --source source --format json
```

Both examples intentionally report differences (exit 1).

| Example | Physical | Representation | Recorded source |
|---|---|---|---|
| 1 s → 1000 ms | equal | value and unit changed | changed |
| 1 s → 1001 ms | changed | value and unit changed | equal |
| blank → 0 mL | missingness changed | value changed | equal |
| 0 mg → 00 mg | equal | value text changed | equal |
| 1000 ms → 1000 ms | equal | equal | changed |

## Robotics timestamp example

The [synthetic robotics CSV snapshots](examples/robotics/) illustrate comparing normalized event logs, not raw robot recordings. A stable `event_id` and `metric` identify each measurement: B and C intentionally share a log timestamp, so neither a timestamp nor row order is a valid event identifier. Whole nanoseconds are written as exact decimal seconds (`s`), without converting through floating point.

```bash
measurediff examples/robotics/before.csv examples/robotics/repacked.csv --key event_id --key metric --value value --unit unit --source source
measurediff examples/robotics/repacked.csv examples/robotics/shifted.csv --key event_id --key metric --value value --unit unit --source source
measurediff examples/robotics/repacked.csv examples/robotics/duplicate.csv --key event_id --key metric --value value --unit unit --source source
```

- Repacking and reordering: all six measurements are physically and textually equal, but all recorded source references change (exit 1).
- A one-nanosecond shift: only B's log time changes (exit 1), despite the large epoch and no source-reference change.
- Repeated event/metric identity: rejected as ambiguous, without a report (exit 2).

The example assumes an external export has preserved stable event identity, clock meaning and clock domain. MeasureDiff neither parses MCAP nor validates clock synchronization, source authenticity, or physical robot behavior.

## Contract and limits

- Long-form CSV, UTF-8 (BOM accepted), exact header names; repeat `--key` for composite identity. Empty key components, duplicate keys, duplicate headers, missing required columns, malformed syntax or inconsistent row width are input errors. No row pairing by order, key trimming, case folding, or integer coercion.
- Each file is read once. Inputs are read-only; no network requests. JSON reports all matched, added, and removed keys in stable sorted order and includes the original cells and physical line-start/end positions, not guessed row numbers.
- Exact base-10 scaling for a small, case-sensitive unit vocabulary: time (s, ms, us, µs), length (m, cm, mm, um, µm), mass (kg, g, mg, ug, µg, ng), volume (L, mL, uL, µL, nL), molar concentration (M, mM, uM, µM, nM). No UCUM claim, inferred units, tolerance, affine/log units, or conversion across dimensions. JSON represents each known quantity as integer-string coefficient × 10^exponent in its dimension's base unit; conversion never rounds via Decimal context.
- Blank value means missing, not zero. Missing values are not converted. Nonempty invalid decimals and unrecognized units are reported as invalid; matched incompatible dimensions never compare equal. Numeric text must be an ASCII decimal or scientific-notation literal (≤256 characters, absolute parsed exponent ≤1000).
- Recorded source strings are only compared as text. If either side lacks an explicitly requested source column or supplies a blank source, recorded source is unknown. Equal source strings do **not** prove that the raw source is authentic or identical. Input file SHA-256 is evidence of the specific export bytes, not proof of scientific validity.
- A comparison is limited to the declared columns. The same key must refer to the same measurement meaning and conditions in both snapshots; the tool cannot establish that. Encode conditions in keys or explicitly verify them separately before interpreting differences. It does not validate protocols, measurement uncertainty, instrument accuracy, or privacy.
- Exit codes: **0** for no reportable differences and no incomparable measurements; **1** for reportable differences with no incomparable measurements; **2** for invalid input or incomparable measurements (takes precedence over 1). Invalid input produces an error on stderr and no report; incomparable measurements still produce a report. An unknown recorded source alone is not a difference; JSON still records it. Text mode prints summary counts and changed/incomparable rows; JSON prints every row.

Related approaches: [daff](https://github.com/paulfitz/daff) compares keyed tables, [Consilience](https://pypi.org/project/consilience/) assesses agreement between measurements with unit and condition handling. MeasureDiff focuses on a small **version comparison** and independently reports exact quantity, representation and recorded source differences. It does not claim to replace either project or invent unit-aware comparison.

## Tests

```bash
python -m unittest discover -s tests -v
```

The examples are synthetic. Initial implementation was AI-assisted, reviewed and tested. MIT license.
