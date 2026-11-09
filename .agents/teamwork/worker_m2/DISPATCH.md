# Task Assignment for Worker M2 (Pipeline Fix & Preservation of Valid Rows)

## 2026-11-09T09:00:04Z
You are Worker M2: Pipeline Implementation Specialist.
Your working directory is: E:\Competitions\ZaloChallenge\.agents\teamwork\worker_m2
Your identity: teamwork_worker
Authoritative Request File: E:\Competitions\ZaloChallenge\.agents\teamwork\ORIGINAL_REQUEST.md
Scope Document: E:\Competitions\ZaloChallenge\PROJECT.md

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

Context and References:
- Read `ORIGINAL_REQUEST.md`, `PROJECT.md`, `TEST_INFRA.md`, and `TEST_READY.md`.
- Read `docs/investigation_quantity_parsing_nan.md` and `docs/audit_raw_filtering_false_positives.md`.
- Read Reviewer recommendations in `reviewer_m1_1/handoff.md` and `reviewer_m1_2/handoff.md`.

Your Exclusive File Ownership:
- `src/zalochallenge/ingestion/vn_normalizer.py`
- `src/zalochallenge/ingestion/cleaner.py`
- `tests/test_duckdb_execution.py`
- `tests/test_cleaning_invariants.py`

Key Tasks for Milestone 2:
1. Update `src/zalochallenge/ingestion/vn_normalizer.py`:
   - Expand `_UNIT_SUFFIX_PATTERN` with the comprehensive 6-domain commercial unit taxonomy (both accented and unaccented) and packaging specifications (e.g. '1 hộp 30', '1 bao 25kg', '2 lốc 6 lon', '5 xe 4m3').
   - CRITICAL (from Reviewer): Suffix regex matching must NOT simply do `float(m.group(1).replace(",", "."))` or `"1.000 cái"` becomes `1.0`! Instead, strip the matched unit suffix from `val_str` and forward the numeric part through the full number normalization logic.
   - Implement `extract_quantity(cls, val: Any) -> Optional[float]` as a robust fallback for quantity columns.
2. Update `src/zalochallenge/ingestion/cleaner.py`:
   - Fix `prune_summary_rows`:
     - Target identifying columns (`SUMMARY_TARGET_COL_KEYWORDS`: "mã", "ma", "ngày", "ngay", "date", "thời gian", "tên", "ten", "nội dung", "bên mua", "khách", "stt").
     - Use `SUMMARY_REGEX_SAFE` with a single leading `(?i)` covering `tổng cộng`, `cộng ngày`, `tổng ngày`, `cộng tiền`, `tổng tiền`, `total`, `grand total`, etc.
     - CRITICAL: Always use `.fill_null(False)` on Polars boolean string matching expressions.
     - Compound check: Protect lines with valid quantity and price, handling string dtypes as well.
     - Remove the buggy check for `is_summary_mask = is_summary_mask | df[id_col].is_null()`.
   - In `clean_table`:
     - Swap execution order: Step 2 (`apply_forward_fill`) must execute BEFORE Step 3 (`prune_summary_rows`).
   - In `cast_column_types`:
     - For quantity-named columns (`so_luong`, `sl`, `quantity`), use `VNNormalizer.extract_quantity` as fallback.
3. Fix test assertions:
   - Update `tests/test_duckdb_execution.py:180` and `tests/test_cleaning_invariants.py` where corrupted outputs (`76403.0`) were hardcoded.
4. Run builds and tests:
   - Run `& .\.venv\Scripts\python.exe -m unittest tests/test_e2e_requirements.py -v`. All 19 tests must pass!
   - Run `& .\.venv\Scripts\python.exe -m unittest discover -s tests -v`. All tests must pass!
5. Deliver a comprehensive handoff report at:
   `E:\Competitions\ZaloChallenge\.agents\teamwork\worker_m2\handoff.md`
6. Notify the orchestrator via send_message when complete.
