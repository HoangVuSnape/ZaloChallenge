# Project: Preprocessing Pipeline Data Preservation & Data Validation Suite

## Architecture
The preprocessing pipeline ingests diverse SME accounting datasets (Excel, CSV, SQLite) into cleaned Polars DataFrames and DuckDB analytical views.

```
[Raw Data Sources: .xlsx, .csv, .sqlite]
          │
          ▼
[Tier 1: WorkbookCensus (src/zalochallenge/ingestion/census.py)]
          │
          ▼
[Tier 2: HeaderDetector (src/zalochallenge/ingestion/header_detector.py)]
          │
          ▼
[Tier 3: DataCleaner (src/zalochallenge/ingestion/cleaner.py) & VNNormalizer (vn_normalizer.py)]
   1. Strip completely blank rows/cols
   2. Forward-fill merged headers (MUST run before summary pruning)
   3. Prune genuine summary rows with .fill_null(False) and (?i)
   4. Cast column types with robust VN unit taxonomy and quantity fallback
          │
          ▼
[Tier 4: Data Validation & Auditing Suite (src/zalochallenge/testing/)]
   - Zero Unexpected NaN Invariant
   - Zero False Positive Row Drop Invariant
   - Mass Conservation & Financial Balance Invariant
   - Automated CLI & Report Exporter (Markdown + JSON)
          │
          ▼
[Tier 5: Semantic Cubes & Analytical Execution (src/zalochallenge/semantic/)]
```

## Feature Inventory
| # | Feature | Description | Milestone | Source |
|---|---------|-------------|-----------|--------|
| F1 | Quantity & Unit Root Cause Documentation | Deep analysis of `_UNIT_SUFFIX_PATTERN` regex omission of 'quả', 'lốc', etc., trailing spec failure, and 19k+ row impact | M1 | Survey (Explorer 1) |
| F2 | 386k Row Filtering False Positive Documentation | Audit of 386,276 dropped rows across all 30 SMEs, revealing 384,335 (99.50%) false positives due to Polars 3-valued boolean logic and step inversion | M1 | Survey (Explorer 2) |
| F3 | Vietnamese Commercial Unit Expansion | Expand `VNNormalizer._UNIT_SUFFIX_PATTERN` to comprehensive commercial unit dictionary (quả, lốc, bó, cục, cây, bịch, can, bình, etc.) with packaging specs support | M2 | Survey (Explorer 1) |
| F4 | Column-Aware Quantity Fallback | Fallback extraction on quantity-named columns (`so_luong`, `sl`) extracting numerical leading part regardless of unlisted suffix | M2 | Survey (Explorer 1) |
| F5 | Polars Boolean Mask Bug Fix | Add `.fill_null(False)` and `(?i)` flag to summary pattern matching in `cleaner.py` to stop deleting rows with null optional fields | M2 | Survey (Explorer 2, 3) |
| F6 | Pipeline Step Re-ordering | Swap Step 2 and Step 3 in `clean_table`: run `apply_forward_fill` before `prune_summary_rows` so merged Excel item rows are not orphaned | M2 | Survey (Explorer 2) |
| F7 | Summary Keyword Expansion & Identifying Column Targeting | Add `tổng ngày` to regex and restrict summary scanning to identifying columns (avoid scanning notes/promotions); compound check with qty/price > 0 | M2 | Survey (Explorer 2) |
| F8 | Fix Buggy Hardcoded Test Assertions | Update `tests/test_duckdb_execution.py` and `tests/test_cleaning_invariants.py` where corrupted outputs were hardcoded | M2 | Survey (Explorer 3) |
| F9 | Non-Tautological Invariant Checks | Implement `check_zero_unexpected_nan`, `check_row_retention_anomaly`, `check_mass_conservation` in `src/zalochallenge/testing/invariants.py` | M3 | Survey (Explorer 3) |
| F10 | Master Data Quality Auditor Engine | Build `DataQualityAuditor` in `src/zalochallenge/testing/data_auditor.py` auditing table-by-table integrity | M3 | Survey (Explorer 3) |
| F11 | Automated Report Exporter (MD + JSON) | Generate `log/quality_reports/data_quality_report.md` and `log/quality_reports/data_quality_report.json` with summary tables and violation logs | M3 | Survey (Explorer 3) |
| F12 | Standalone Auditing CLI Tool | Implement `scripts/audit_cleaning_quality.py` with `--sme`, `--all`, `--report-md`, `--report-json` | M3 | Survey (Explorer 3) |
| F13 | Automated Unittest Suite | Create `tests/test_data_quality_suite.py` compatible with standard `python -m unittest` | M3 | Survey (Explorer 3) |
| F14 | End-to-End Audit & Hardening across 30 SMEs | Run full audit verifying 0% unexpected NaN, 0 false positive drops, 1,941 true summary rows pruned, and adversarial edge case coverage | M4 | Requirements & Survey |

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| M1 | Investigation & Audit Reports | Formalize investigation reports: `docs/investigation_quantity_parsing_nan.md` and `docs/audit_raw_filtering_false_positives.md` (Features F1, F2) | none | DONE |
| M2 | Pipeline Fix & Preservation of Valid Rows | Update `vn_normalizer.py` and `cleaner.py` to fix unit parsing and row pruning, adjust test assertions (Features F3, F4, F5, F6, F7, F8) | M1 | DONE |
| M3 | Data Validation & Auditing Suite | Implement `invariants.py`, `data_auditor.py`, `reporting.py`, `audit_cleaning_quality.py`, `test_data_quality_suite.py` (Features F9, F10, F11, F12, F13) | M2 | DONE |
| M4 | Final E2E Validation & Adversarial Hardening | Run complete pipeline & validation suite across all 30 SMEs, update notebook 05 case 3 ("3 quả" -> 3.0), generate final reports (Feature F14) | M3 | DONE |

## Interface Contracts

### VNNormalizer ↔ DataCleaner
- `VNNormalizer.parse_vn_number(val: Any) -> Optional[float]`:
  Parses strings with numbers, Vietnamese currency (`đ`, `vnd`), and Vietnamese retail units (`quả`, `lốc`, `chai`, `hộp`, `bao 25kg`, etc.) into `float`. Returns `None` only for purely non-numeric text.
- `VNNormalizer.extract_quantity(val: Any) -> Optional[float]`:
  Fallback extraction for quantity columns: extracts leading numeric float from any format `r"^([+-]?\d+(?:[.,]\d+)?)"`.

### DataCleaner ↔ Pipeline & Semantic Layer
- `DataCleaner.prune_summary_rows(df: pl.DataFrame, key_id_cols: Optional[List[str]] = None) -> Tuple[pl.DataFrame, int]`:
  Identifies true summary rows (`Cộng ngày`, `Tổng ngày`, `Tổng cộng`) on identifying columns. Always applies `.fill_null(False)` on Polars boolean masks. Never drops rows with valid positive quantity and price.
- `DataCleaner.clean_table(raw_df: pl.DataFrame, ...) -> CleanedTable`:
  Executes in order: (1) strip empty rows/cols, (2) apply forward fill for Excel, (3) prune summary rows, (4) cast column types.

### DataQualityAuditor ↔ CI & Reports
- `DataQualityAuditor.audit_sme(sme_dir: Path) -> SMEReport`:
  Audits all tables of an SME, executing Parse Integrity, Row Retention Anomaly, and Financial Balance invariants.
- `DataQualityAuditor.generate_reports(output_md: Path, output_json: Path) -> bool`:
  Exports dual-format reports and returns True iff all invariants pass across all tables.

## Code Layout
- `src/zalochallenge/ingestion/vn_normalizer.py`: Unit patterns, number normalization, date normalization.
- `src/zalochallenge/ingestion/cleaner.py`: Empty stripping, forward fill, summary pruning, column casting.
- `src/zalochallenge/testing/invariants.py`: Core invariant definitions.
- `src/zalochallenge/testing/data_auditor.py`: Auditing engine.
- `src/zalochallenge/testing/reporting.py`: Markdown and JSON reporting logic.
- `scripts/audit_cleaning_quality.py`: CLI runner.
- `docs/investigation_quantity_parsing_nan.md`: R1 report.
- `docs/audit_raw_filtering_false_positives.md`: R2 report.
- `tests/test_cleaning_invariants.py`: Invariant regression tests.
- `tests/test_data_quality_suite.py`: Quality suite test cases.
- `log/quality_reports/data_quality_report.md`: Master validation report.
