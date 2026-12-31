# Changelog

All notable changes to the DataProf GitHub Action are documented in this file.

## [2.3.1] - 2026-12-31

### Fixed

- The job summary names the columns of a `unique_key` check in the Target column, which showed `-`.

## [2.3.0] - 2026-12-20

Tracks the dataprof 0.16 series; the default installs dataprof 0.16.0.

### Changed

- `dataprof-version` defaults to `0.16`. Pin `0.15` to stay on the previous series. A baseline saved by dataprof 0.15 can make date rules inconclusive on 0.16; save a 0.16 report as the new baseline (see the dataprof 0.16.0 release notes).
- The end-to-end tests run on dataprof 0.14.1 and the `0.16` series.

## [2.2.0] - 2026-12-07

Tracks the dataprof 0.15 series; the default installs dataprof 0.15.1.

### Changed

- `dataprof-version` defaults to `0.15`: the newest stable `0.15.x` release on PyPI, so dataprof patch releases reach workflows without a new Action release. Pre-releases and yanked releases are skipped. Any `MAJOR.MINOR` series works the same way; `latest` and exact versions behave as before.

### Added

- `dataprof-version` output: the version installed after resolving a series or `latest`.
- The end-to-end tests run on dataprof 0.14.1 and the `0.15` series, so they test the patch users get. A weekly scheduled run catches a new dataprof patch that breaks the Action.

## [2.1.0] - 2026-12-06

Adopts dataprof 0.15.0.

### Changed

- `dataprof-version` defaults to `0.15.0`. `0.14.1` stays the minimum.
- The README leads with rules (`min_rows`, `unique_columns`, null limits, `column_types`, `max_date_age`); `quality-threshold` moves to its own example, paired with rules. dataprof 0.15.0 scores only what each dimension measures, so the same file can score higher than on 0.14.1.
- `quality-score` and the dimension outputs are described as summaries of the profile. From dataprof 0.15.0, `precision-score` is empty (precision is an unscored diagnostic) and `accuracy-score` comes from range and sign rules only.

### Added

- Inputs `reference-date`, `identifier-columns`, `temporal-columns`, `positive-columns` and `temporal-pairs`, passed to `dataprof.check` as `--reference-date`, `--identifier-column`, `--temporal-column`, `--positive-column` and `--temporal-pair`. The list inputs take one entry per line, and each line becomes one argument, without a shell. They need dataprof 0.15.0 or newer: with an older `dataprof-version` the step stops with exit code 3 and an error naming the input, before dataprof runs.
- End-to-end tests run on dataprof 0.14.1 and 0.15.0. The fail tests break rules (`max_null_count`, `unique_columns`) instead of a score threshold, with a separate score-floor step, and new jobs cover `reference-date` and the identifier hint.

## [2.0.0] - 2026-11-22

Breaking rewrite targeting `dataprof >= 0.14.1` and `python -m dataprof.check`.

### Breaking Changes

- Replaced the `cargo install dataprof` / `dataprof-cli` runtime with `pip install dataprof==<version>` inside an isolated Python virtual environment under `$RUNNER_TEMP`. Requires Python 3.11 or newer and `dataprof >= 0.14.1`.
- Removed inputs: `batch-mode`, `parallel`, `output-format`. Passing a directory, a glob pattern matching more than one file, or multiple paths runs `dataprof.check` in multi-source mode directly; a glob matching a single regular file runs in single-source mode with score outputs and `report-path`.
- Changed `quality-threshold` default from `80` to `''` (empty). Set `quality-threshold` or `policy` explicitly.
- Changed `dataprof-version` default from `latest` to `0.14.1`.
- Removed outputs: `quality-level`, `issues-count`, `batch-summary`. Replaced `issues-count` with `violations-count`.
- Removed all in-action scoring, weighting, quality-level bucketing, and threshold comparisons. The step result follows dataprof's exit code directly (`0` pass, `1` fail controlled by `fail-on-issues`, `2` inconclusive controlled by `fail-on-inconclusive`, `3` error always fails).
- `quality-score`, dimension `*-score` outputs, and `report-path` are now populated only in single-source runs from dataprof's `--report` profile JSON. Absent metrics and multi-source runs output empty strings, never `"0"`.
- `export-json-path` now writes the raw `--json` document emitted by `python -m dataprof.check`.

### Added

- `policy` takes a path to a JSON policy file or the policy as inline JSON, so a workflow can state its rules without a separate file.
- New inputs: `policy`, `scope`, `max-rows`, `source-version`, `baseline`, `allow-missing-baseline`, `promote`, `fail-on-inconclusive`, `python-version`.
- New outputs: `verdict`, `violations-count`, `unevaluated-count`, `errors-count`, `skipped-count`, `report-path`, `precision-score`.
- Python runner script (`scripts/dataprof_action.py`) with stdlib-only unit tests over recorded `--json` and `--report` fixtures under `test/fixtures/`.
- Cross-platform CI matrix (`ubuntu-latest`, `macos-latest`, `windows-latest`) covering pass, fail, inconclusive, error, multi-source directory, and first-run baseline promotion flows.

### Removed

- Deleted obsolete v1 documentation (`docs/CLAUDE.md`, `test/TESTING.md`, `.github/workflows/README.md`).

## [1.0.50] - 2025-10-17

### Added
- Multi-format support for CSV, JSON, and Parquet via `dataprof-cli`.
- Batch processing (`batch-mode`, `parallel`, `recursive`) and JSON export (`export-json-path`).
- Comprehensive workflow test suite and test datasets under `test/data/`.

## [1.0.0] - Previous Release

### Added
- Initial CSV data quality analysis action built on `dataprof-cli`.
