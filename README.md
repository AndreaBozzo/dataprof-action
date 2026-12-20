# DataProf Action

A GitHub composite action that profiles CSV, JSON, JSONL, and Parquet files and evaluates data quality gates using `python -m dataprof.check` from [dataprof](https://github.com/AndreaBozzo/dataprof).

## Requirements

- **dataprof version**: the newest `0.16.x` patch on PyPI by default (`0.16`), `0.14.1` at minimum. Patch releases reach your workflow without a new Action release; pin an exact version such as `0.15.0` for runs that must not change (installed as a Python wheel into an isolated virtual environment under `$RUNNER_TEMP`; no Rust toolchain is installed and nothing is built at job runtime). The `reference-date`, `identifier-columns`, `temporal-columns`, `positive-columns` and `temporal-pairs` inputs need `0.15.0` or newer; with an older `dataprof-version` the step stops with an error naming the input.
- **Python**: CPython 3.11 or newer on the runner, or configured via the optional `python-version` input.
- **Runners**: `ubuntu-latest`, `macos-latest`, and `windows-latest`.

The action delegates all profiling, scoring, baseline comparison, and verdict decisions to `dataprof.check`. It sets GitHub outputs from the `--json` result (and from the saved `--report` profile for single-source runs), writes a Markdown job summary, and maps the exit code to the step status.

## Usage Examples

State what the data must hold as rules. Each rule is a check with its own status, so a failed gate says which column broke which rule. The overall quality score is a summary of the profile and is available as an output; use it as a gate only next to rules (see [Quality Score Threshold](#quality-score-threshold)).

### Single File Gate

```yaml
- name: Check dataset quality
  id: gate
  uses: AndreaBozzo/dataprof-action@v2
  with:
    file: data/orders.csv
    policy: |
      {
        "min_rows": 1000,
        "unique_columns": ["order_id"],
        "max_null_count": {"customer_id": 0},
        "column_types": {"order_id": "integer", "ordered_at": "date"},
        "max_date_age": {"ordered_at": 2}
      }
```

### Directory Check (Multi-Source)

```yaml
- name: Check data directory
  id: batch
  uses: AndreaBozzo/dataprof-action@v2
  with:
    file: data/drops/
    recursive: 'true'
    policy: policies/drops.json
    export-json-path: reports/gate.json
```

Passing a directory, a glob pattern matching multiple files, or multiple space- or newline-separated paths runs `dataprof.check` in multi-source mode and lets dataprof decide the combined verdict. The rules apply to every source.

### A Batch Decided at Its Extraction Date

`max_date_age` and the timeliness checks measure against the run date by default, so a rerun of an old batch can fail only because time passed. `reference-date` fixes the date the batch is judged at, and the verdict stays the same whenever the job runs:

```yaml
- name: Check the extracted batch
  uses: AndreaBozzo/dataprof-action@v2
  with:
    file: data/orders.csv
    reference-date: ${{ steps.extract.outputs.date }}
    policy: |
      {"max_date_age": {"ordered_at": 2}, "min_rows": 1000}
```

### Column Hints

Hints tell dataprof what a column means when its values alone do not. Each input takes one column per line and applies to every source of the step:

```yaml
- name: Check orders with column hints
  uses: AndreaBozzo/dataprof-action@v2
  with:
    file: data/orders.csv
    identifier-columns: |
      order_id
    positive-columns: |
      amount
    temporal-pairs: |
      ordered_at,shipped_at
    policy: |
      {"column_types": {"order_id": "identifier"}, "min_value": {"amount": 0},
       "forbid_findings": ["key_duplicates", "temporal_order_violations"]}
```

`identifier-columns` declares the table's key: the first one present feeds the uniqueness score and the `key_duplicates` finding, and identifier columns raise no high-cardinality warning. A hinted column is reported with type `identifier`, so `column_types` names that type for it; `"integer"` there fails the gate with a message saying the hint set the type. `temporal-columns` adds a column's dates to the staleness checks. `positive-columns` adds a sign rule to the accuracy score: a negative value lowers the score but fails no check by itself, so the example also sets `min_value`. `temporal-pairs` takes one `START,END` pair per line and counts the rows whose end comes before their start, which `forbid_findings: ["temporal_order_violations"]` turns into a failure; quote a name that holds a comma CSV-style (`"start,date",end`). Hints have no policy file keys.

### Policy File

```yaml
- name: Enforce quality policy
  uses: AndreaBozzo/dataprof-action@v2
  with:
    file: data/orders.parquet
    policy: policies/orders.json
    scope: full_source
    source-version: ${{ github.sha }}
```

The policy can also be written inline, so a workflow needs no extra file in the repository. A value starting with `{` is read as JSON; the action writes it to a temporary file and passes that to `--policy`:

```yaml
- name: Enforce quality policy inline
  uses: AndreaBozzo/dataprof-action@v2
  with:
    file: data/orders.csv
    policy: |
      {
        "min_rows": 1000,
        "unique_columns": ["order_id"],
        "max_null_count": {"customer_id": 0},
        "max_date_age": {"ordered_at": 2}
      }
```

### Quality Score Threshold

`quality-threshold` fails the gate when the overall score falls below a number. The score summarises the whole profile, and its definition changes between dataprof releases: dataprof 0.15.0 scores only what each dimension measures, so the same file can score higher than on 0.14.1. Pair a threshold with rules, and re-check the number when you raise `dataprof-version`:

```yaml
- name: Check rules and keep a score floor
  uses: AndreaBozzo/dataprof-action@v2
  with:
    file: data/orders.csv
    quality-threshold: '85'
    policy: |
      {"min_rows": 1000, "max_null_count": {"customer_id": 0}}
```

### Use the Verdict in a Publish Job

During a policy rollout, you may want the quality job to stay green when
dataprof has too little evidence to decide. Pass the verdict to the publish job
so publishing still requires an explicit `pass`.

Add these jobs to a workflow for a dataset stored in the repository. Use your
own policy and publish script paths.

```yaml
jobs:
  quality:
    runs-on: ubuntu-latest
    outputs:
      verdict: ${{ steps.gate.outputs.verdict }}
    steps:
      - uses: actions/checkout@v7.0.1
      - name: Check orders
        id: gate
        uses: AndreaBozzo/dataprof-action@v2
        with:
          file: data/orders.csv
          policy: policies/orders.json
          fail-on-inconclusive: 'false'
          export-json-path: reports/orders-verdict.json

      - name: Upload the verdict JSON
        if: ${{ !cancelled() && steps.gate.outputs.json-export-path != '' }}
        uses: actions/upload-artifact@v7
        with:
          name: orders-quality-verdict
          path: ${{ steps.gate.outputs.json-export-path }}

  publish:
    needs: quality
    if: ${{ needs.quality.outputs.verdict == 'pass' }}
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7.0.1
      - run: ./publish-orders.sh data/orders.csv
```

An `inconclusive` verdict lets the quality job succeed and skips publishing.
A policy violation or an execution error fails the quality job. The upload runs
after a failed gate whenever the action wrote a JSON export. Only a successful
quality job with a `pass` verdict can start the publish job.

### First-Run Baseline with Promotion

```yaml
- name: Restore saved baseline
  uses: actions/cache/restore@v4
  with:
    path: baselines/orders.json
    key: dataprof-baseline-orders-${{ github.run_id }}-${{ github.run_attempt }}
    restore-keys: |
      dataprof-baseline-orders-

- name: Check against baseline and promote on pass
  id: gate
  uses: AndreaBozzo/dataprof-action@v2
  with:
    file: data/orders.csv
    policy: policies/orders_baseline.json
    baseline: baselines/orders.json
    allow-missing-baseline: 'true'
    promote: baselines/orders.json

- name: Save promoted baseline
  if: ${{ steps.gate.outputs.verdict == 'pass' && hashFiles('baselines/orders.json') != '' }}
  uses: actions/cache/save@v4
  with:
    path: baselines/orders.json
    key: dataprof-baseline-orders-${{ github.run_id }}-${{ github.run_attempt }}
```

Each GitHub-hosted job starts on a fresh runner, so files written by `promote` disappear when the job ends. Without restoring the latest cached baseline before the check and saving the promoted file after a pass, every workflow run would take the missing-baseline path and skip change rules.

## Inputs

| Input | Description | Required | Default |
| --- | --- | --- | --- |
| `file` | File, directory, or glob pattern to check; space- or newline-separated for several sources | Yes | - |
| `recursive` | Pass `-r` to recurse into subdirectories of directory sources. A `**` glob in `file` always matches across subdirectories, whatever this is set to | No | `false` |
| `quality-threshold` | Minimum overall quality score (`0-100`), passed to `--min-quality`. Empty means no threshold unless set in `policy` | No | `''` |
| `policy` | Path to a UTF-8 JSON policy file, or inline JSON starting with `{` (`--policy`) | No | `''` |
| `scope` | Evidence scope: `full_source` or `observed` (`--scope`) | No | `''` |
| `max-rows` | Cap the number of profiled rows (`--max-rows`) | No | `''` |
| `source-version` | Source version identifier recorded in saved reports and gate output (`--source-version`) | No | `''` |
| `baseline` | Saved baseline report JSON path (`--baseline`; single source only) | No | `''` |
| `allow-missing-baseline` | Allow an absent `baseline` file on the first run (`--allow-missing-baseline`; single source only) | No | `false` |
| `promote` | Path to atomically save the profile on a pass (`--promote`; single source only) | No | `''` |
| `fail-on-issues` | Fail the step on exit code `1` (verdict `fail`) | No | `true` |
| `fail-on-inconclusive` | Fail the step on exit code `2` (verdict `inconclusive`). Exit code `3` always fails | No | `true` |
| `export-json-path` | Path to write the raw `--json` document from `dataprof.check` | No | `''` |
| `reference-date` | Date (`YYYY-MM-DD`) that `max_date_age` and timeliness measure against instead of the run date (`--reference-date`; dataprof 0.15.0+) | No | `''` |
| `identifier-columns` | Newline-separated key columns (`--identifier-column` per line; dataprof 0.15.0+) | No | `''` |
| `temporal-columns` | Newline-separated columns whose dates count in staleness checks (`--temporal-column` per line; dataprof 0.15.0+) | No | `''` |
| `positive-columns` | Newline-separated columns whose negative values lower the accuracy score; use `min_value` in `policy` to fail them (`--positive-column` per line; dataprof 0.15.0+) | No | `''` |
| `temporal-pairs` | One `START,END` pair per line, CSV quotes for a name with a comma (`--temporal-pair` per line; dataprof 0.15.0+) | No | `''` |
| `dataprof-version` | Version of `dataprof` to install from PyPI: a series such as `0.16` (its newest stable patch), `latest`, or an exact version or pre-release (minimum `0.14.1`) | No | `0.16` |
| `python-version` | Optional Python version (3.11 or newer) to set up via `actions/setup-python` | No | `''` |

## Outputs

Absent values are empty strings, never `"0"`. Score outputs (`quality-score` and `*-score`) and `report-path` are populated for single-source runs only and are empty for multi-source runs or when not analyzed.

| Output | Description |
| --- | --- |
| `verdict` | Gate verdict decided by dataprof: `pass`, `fail`, `inconclusive`, or `error` |
| `quality-score` | Overall quality score (`0-100`) from the saved profile report, a summary of the profile; the verdict comes from the rules (single source only) |
| `completeness-score` | Completeness score (`0-100`) (single source only) |
| `uniqueness-score` | Uniqueness score (`0-100`) (single source only) |
| `validity-score` | Validity score (`0-100`) (single source only) |
| `consistency-score` | Consistency score (`0-100`) (single source only) |
| `timeliness-score` | Timeliness score (`0-100`) (single source only) |
| `accuracy-score` | Accuracy score (`0-100`); from dataprof 0.15.0 scored from range and sign rules only, outliers are a diagnostic (single source only) |
| `precision-score` | Precision score (`0-100`); from dataprof 0.15.0 precision is an unscored diagnostic, so this is empty (single source only) |
| `violations-count` | Number of checks with status `failed` across evaluated sources |
| `unevaluated-count` | Number of checks with status `not_evaluated` across evaluated sources |
| `errors-count` | Number of source or invocation errors |
| `skipped-count` | Number of skipped files in a multi-source run |
| `dataprof-version` | The `dataprof` version installed, after resolving a series or `latest` |
| `file-path` | The `file` input passed to the action |
| `files-analyzed` | Number of sources that produced a gate result |
| `json-export-path` | Path to the exported `--json` document when `export-json-path` was set |
| `report-path` | Path to the saved full profile JSON under `$RUNNER_TEMP` (single source only) |
| `analysis-summary` | Short plain-text summary of the check |

## Exit Code Behaviour

| `dataprof.check` exit code | Verdict | Step result |
| --- | --- | --- |
| `0` | `pass` | Passes |
| `1` | `fail` | Fails when `fail-on-issues` is `true`; passes with a warning when `false` |
| `2` | `inconclusive` | Fails when `fail-on-inconclusive` is `true`; passes with a warning when `false` |
| `3` | `error` | Always fails |

## Migrating from v1

`v2` is a breaking release built on `dataprof` 0.14.1 or newer (`python -m dataprof.check`). `v1` remains available at its existing tag for workflows that pin it.

### Runtime and Installation

- `v2` installs the `dataprof` Python wheel into a virtual environment under `$RUNNER_TEMP` instead of installing Rust and running `cargo install dataprof`.
- Requires `dataprof >= 0.14.1` and Python `>= 3.11`.
- Default `dataprof-version` changed from `latest` to a pinned release: `0.14.1` in v2.0.0, `0.15.0` in v2.1.0, the `0.15` series in v2.2.0, the `0.16` series from v2.3.0.

### Input Changes

- **Removed inputs**: `batch-mode`, `parallel`, `output-format`. Multi-source mode is triggered automatically when `file` is a directory, a glob matching multiple files, or several paths. Output is always JSON.
- **Changed default**: `quality-threshold` now defaults to `''` (empty) instead of `80`. Because `dataprof.check` requires at least one policy rule, set `quality-threshold` or `policy` explicitly.
- **New inputs**: `policy`, `scope`, `max-rows`, `source-version`, `baseline`, `allow-missing-baseline`, `promote`, `fail-on-inconclusive`, `python-version`.

### Output Changes

- **Removed outputs**: `quality-level`, `issues-count`, `batch-summary`.
- **Renamed output**: `issues-count` is replaced by `violations-count`.
- **New outputs**: `verdict`, `unevaluated-count`, `errors-count`, `skipped-count`, `report-path`, `precision-score`.
- **Changed score semantics**:
  - `quality-score` and all `*-score` outputs are read from dataprof's saved profile report rather than weighted in shell.
  - Missing or unanalyzed scores are empty strings (`""`), never `"0"`.
  - In multi-source runs, `quality-score`, all `*-score` outputs, and `report-path` are always empty strings.
- **Changed JSON export shape**: `export-json-path` now writes the exact `--json` document from `python -m dataprof.check` (`QualityGateResult` for a single source, `{"verdict", "sources", "skipped"}` for multiple sources, or `{"error": ...}` on a top-level error).

## License

MIT License. See [LICENSE](LICENSE).
