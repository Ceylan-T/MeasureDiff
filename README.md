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

## Measurement regression gate and review report (0.2.0)

An opt-in tolerance policy distinguishes a *recorded change* from a *CI regression*. In the synthetic example a 1 ms duration increase and a 1% mass increase meet their explicit thresholds, so the first command exits 0 even though exact changes remain in the report. The second command records a 2 ms increase outside the duration budget and exits 1.

```bash
measurediff examples/policy-before.csv examples/policy-after.csv --key sample --key metric --value value --unit unit --source source --policy examples/policy.json --format json
measurediff examples/policy-before.csv examples/policy-regression.csv --key sample --key metric --value value --unit unit --source source --policy examples/policy.json --format html > regression.html
```

Open the standalone HTML locally to filter axes, search exact key identities, page through rows and inspect original cells and normalized evidence. No external service. Reports include original values, source references and identifiers; keep them private.

[Policy JSON](examples/policy.json) uses these rules:

- `schema_version: 1`, `rules` (at most 512), `fail_on` are required; unknown or duplicate fields and overlapping rule selectors are rejected (1 MiB policy limit).
- Each rule: unique `name`, `match` mapping declared key columns to exact nonempty strings, `unit` in the existing vocabulary, `absolute` and `relative` as nonnegative decimal **strings**. An empty match applies globally; rules must be mutually disjoint across possible keys. Unmatched quantities use exact comparison.
- Known compatible values pass when `abs(after - before) <= max(absolute, relative * abs(before))`, after absolute conversion to the base unit. Relative is a dimensionless ratio (e.g. `"0.01"` is 1%), anchored to the **before** value, not symmetric. Zero baseline relies on absolute tolerance. All calculations are exact rational arithmetic. JSON v2 records the policy SHA-256, selected rule, delta, limit and reason codes independently of the original exact axes.
- Added/removed keys, changed missingness and outside-tolerance deltas always violate the policy. Invalid or incomparable quantities or mismatched rule dimensions are inconclusive, never accepted by a tolerance. Optional `fail_on` choices: `representation`, `recorded_source` (changed), `unknown_source` (unknown). Source flags require `--source` and only affect matched rows.
- With `--policy`, exit **0** means no policy violations (exact differences may exist), **1** policy violations, **2** invalid input or incomparable measurements/rules, which takes precedence. Without it, v1 report and existing exit codes are unchanged. API: `compare(..., policy=Path("examples/policy.json"))`.

A tolerance defines a software review budget, not scientific equivalence, uncertainty bounds, statistically significant change, or instrument accuracy.

## Multi-candidate release suite (0.3.0)

Compare multiple independently exported candidate versions against **one read-once baseline and one read-once tolerance policy**. This is a batch gate, not a statistical comparison of biological replicates. For the bundled synthetic example:

```bash
measurediff-suite examples/policy-before.csv --candidate release-ok=examples/policy-after.csv --candidate release-regression=examples/policy-regression.csv --key sample --key metric --value value --unit unit --source source --policy examples/policy.json --format html > suite.html
```

Open `suite.html` locally. One candidate passes its tolerance budget and one violates it; the suite exits **1**. Candidate status filters, searchable baseline coverage, paginated evidence, and drill-down on a selected key expose exactly where the regression arose. Omit `--policy` for exact comparisons; choose `--format json` for the complete machine-readable suite report.

- Candidate syntax is `LABEL=CSV`; labels must be unique. The user-provided order is preserved. Every report uses the same baseline bytes and policy, independently of other candidates.
- Every baseline key has the number of expected candidates, present/absent keys, candidate input errors, known physically comparable measurements, both missing, changed missingness, incomparable results and violations. Coverage counts are not mutually exclusive (e.g. a physically comparable pair can violate a policy dimension). Error candidates stay in the denominator and are not counted as absent or present. Added keys appear in each candidate's complete detailed report.
- Worst budget use is the exact rational ratio `delta / positive_limit` for each baseline key across candidates, never an absolute delta across different units. A nonzero delta against a zero budget is counted separately; no division by zero. Without a policy, utilization is unavailable.
- Exit code **2** outranks **1**, which outranks **0**. Invalid baseline/policy or exceeded suite limits: no report, exit 2. Malformed or unreadable candidate: explicit error entry with no computed report; other candidates still run, but the suite exits 2. Valid candidates that have incomparable measurements retain complete individual reports. Passing candidates cannot cancel failures elsewhere.
- Limits: 32 labeled candidates, 8 MiB per CSV, 100,000 aggregate detailed records (including baseline-key/candidate opportunity limit), 64 MiB serialized report or escaped HTML data. Reports include full private data. Existing two-file CLI and v1/v2 semantics remain unchanged.
- Python API: `from measurediff.suite import compare_suite`, then `compare_suite(baseline, [("name", candidate)], keys=[...], value=..., unit=..., policy=...)`.

## Compare wide and long measurement exports

Laboratory software and instruments often export the same observations in
different layouts. Instead of requiring a manual spreadsheet reshaping step, a
separate layout manifest declares how the columns map to common keys, metric
names, values, units and recorded source references. The original exports remain
unchanged. See [wide and long layouts in pandas](https://pandas.pydata.org/docs/user_guide/reshaping.html)
for related reshaping concepts; MeasureDiff needs no pandas dependency.

```bash
measurediff-layout examples/layout/before.csv examples/layout/after.csv \
  --before-map examples/layout/before-map.json --after-map examples/layout/after-map.json \
  --policy examples/layout/policy.json --format html > layout.html
```

Open the standalone HTML in a browser. The synthetic before file has two
measurements per wide row; the after file puts each measurement on its own row,
changes units, reorders observations, and uses different column and metric names.
The original IDs `007` and `7` remain distinct, not merged. Four normalized
measurements share the canonical identity `(run, sample, metric)` (aliases sorted,
with reserved metric key added).

| Sample / metric | Before → after | Meaning |
| --- | --- | --- |
| 007 / duration | 1000 ms → 1 s | Physically equal; representation and recorded source change. |
| 007 / mass | 1000 mg → 1.005 g | +5 mg, within the configured 10 mg absolute budget. |
| 7 / duration | 1000 ms → 1.002 s | +2 ms, outside the configured 1 ms absolute budget. |
| 7 / mass | 2000 mg → 2 g | Physically equal; representation change. |

The demo intentionally exits **1** under the policy. Omit the policy for exact
comparison or select JSON to inspect the complete schema v3 report.

- Manifests use `schema_version: 1`, `layout: "wide" | "long"`,
  `keys` (canonical key aliases to original column names), `ignore`
  (explicitly excluded columns), and `measurements`. Every original column must
  be declared or explicitly ignored. No inferred mappings.
- Wide maps list one measurement per metric: `metric` (canonical metric name),
  `value` (original column), `unit` (either `{"constant":"ms"}` or
  `{"column":"Units"}`), and `source` (column object or null). Long maps contain
  one measurement descriptor with `metric_column` and required
  `metric_aliases` field (original name → canonical name, or null), then the same value,
  unit and source fields. See the actual manifests in [examples/layout](examples/layout/).
- Composite identity uses exact strings; no implicit trimming, type coercion or
  pairing by row order. Repeated canonical identity is an input error, even if
  two aliases map to the same metric. Blank values remain missing, rather than
  being converted to zero. Existing compatible-unit and tolerance rules apply.
- The mapped report includes original file hashes and manifest hashes, as well as
  the actual source columns, original row spans, metric alias/constant origins,
  and value/unit/source cell evidence. A unit constant declared by a manifest is
  not a unit read from a raw cell. A recorded source reference is not raw-source
  authenticity evidence.
- Limits: 8 MiB per CSV, 1 MiB per map, 32 key aliases, 512 wide metrics,
  100,000 expanded measurements per input and 100,000 distinct comparison keys;
  64 MiB serialized report.
  Exit **2** for invalid mapping/input or incomparable values, with invalid maps
  producing no computed comparison. Without a policy, exit 1 means exact
  reportable differences; with a policy it means policy violations.
  Never infer scientific equivalence from a layout mapping or tolerance.
  Reports may include private sample IDs and raw references; inspect before
  sharing. Shell redirection replaces existing files; choose a fresh output.

## Contract and limits

- Long-form CSV, UTF-8 (BOM accepted), exact header names; repeat `--key` for composite identity. Empty key components, duplicate keys, duplicate headers, missing required columns, malformed syntax or inconsistent row width are input errors. No row pairing by order, key trimming, case folding, or integer coercion.
- Each file is read once. Inputs are read-only; no network requests. JSON reports all matched, added, and removed keys in stable sorted order and includes the original cells and physical line-start/end positions, not guessed row numbers.
- Exact base-10 scaling for a small, case-sensitive unit vocabulary: time (s, ms, us, µs), length (m, cm, mm, um, µm), mass (kg, g, mg, ug, µg, ng), volume (L, mL, uL, µL, nL), molar concentration (M, mM, uM, µM, nM). No UCUM claim, inferred units, affine/log units, or conversion across dimensions. JSON represents each known quantity as integer-string coefficient × 10^exponent in its dimension's base unit; conversion never rounds via Decimal context.
- Blank value means missing, not zero. Missing values are not converted. Nonempty invalid decimals and unrecognized units are reported as invalid; matched incompatible dimensions never compare equal. Numeric text must be an ASCII decimal or scientific-notation literal (≤256 characters, absolute parsed exponent ≤1000).
- Recorded source strings are only compared as text. If either side lacks an explicitly requested source column or supplies a blank source, recorded source is unknown. Equal source strings do **not** prove that the raw source is authentic or identical. Input file SHA-256 is evidence of the specific export bytes, not proof of scientific validity.
- A comparison is limited to the declared columns. The same key must refer to the same measurement meaning and conditions in both snapshots; the tool cannot establish that. Encode conditions in keys or explicitly verify them separately before interpreting differences. It does not validate protocols, measurement uncertainty, instrument accuracy, or privacy.
- Default exit codes (without policy): **0** for no reportable differences and no incomparable measurements; **1** for reportable differences with no incomparable measurements; **2** for invalid input or incomparable measurements (takes precedence over 1). Invalid input produces an error on stderr and no report; incomparable measurements still produce a report. An unknown recorded source alone is not a difference; JSON still records it. Text mode prints summary counts and changed/incomparable rows; JSON prints every row.

Related approaches: [daff](https://github.com/paulfitz/daff) compares keyed tables, [Consilience](https://pypi.org/project/consilience/) assesses agreement between measurements with unit and condition handling. MeasureDiff focuses on a small **version comparison** and independently reports exact quantity, representation and recorded source differences. It does not claim to replace either project or invent unit-aware comparison.

## Tests

```bash
python -m unittest discover -s tests -v
```

The examples are synthetic. Initial implementation was AI-assisted, reviewed and tested. MIT license.
