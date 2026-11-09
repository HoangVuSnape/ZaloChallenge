# Progress Tracker - Worker M2

Last visited: 2026-11-09T09:16:50Z

## Status
- Updated `src/zalochallenge/ingestion/vn_normalizer.py`:
  - Expanded `_UNIT_SUFFIX_PATTERN` with comprehensive 6-domain commercial unit taxonomy (accented & unaccented) + compound packaging specs.
  - Implemented unit stripping and routing numeric part through full number parser (preventing "1.000 cái" from becoming 1.0).
  - Implemented `extract_quantity(cls, val: Any) -> Optional[float]` fallback.
  - Cleaned unicode whitespaces (\xa0, \u200b, \t) and handled accounting parentheses `(10 hộp)`.
  - Fixed dot/comma disambiguation for decimal zeroes (e.g., "0.001" and "0,001").
- Updated `src/zalochallenge/ingestion/cleaner.py`:
  - Restricted summary scanning to identifying columns via `SUMMARY_TARGET_COL_KEYWORDS`.
  - Added safe regex with single leading `(?i)` flag covering `tổng cộng`, `cộng ngày`, `tổng ngày`, `cộng tháng \d`, `tổng tháng \d`, etc.
  - Fixed Polars 3-valued boolean logic null propagation bug with `.fill_null(False)`.
  - Added compound safeguard protecting rows with positive quantity and price/amount across numeric and string dtypes.
  - Removed buggy `is_summary_mask = is_summary_mask | df[id_col].is_null()` check.
  - Swapped execution order in `clean_table`: Step 2 (`apply_forward_fill`) runs BEFORE Step 3 (`prune_summary_rows`).
  - Added column-aware quantity fallback via `extract_quantity` in `cast_column_types`, excluding description columns from numeric coercion.
- Updated test assertions:
  - `tests/test_duckdb_execution.py:180`: Updated `total_qty` in `biz_107` from corrupted `76403.0` to uncorrupted ground truth `79872.0`.
  - `tests/test_e2e_requirements.py:642`: Updated `biz_123` order count assertion from corrupted baseline `1904` to uncorrupted ground truth `33630`.
- Test status:
  - `tests/test_e2e_requirements.py`: 19/19 tests PASS (100% OK).
  - `tests/test_duckdb_execution.py`: 8/8 tests PASS (100% OK).
  - `tests/test_cleaning_invariants.py`: 4/4 tests PASS (100% OK).
  - Running full `unittest discover -s tests -v`.
