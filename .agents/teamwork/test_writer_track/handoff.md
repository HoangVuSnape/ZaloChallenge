# Handoff Report: E2E Test Suite Creation & Baseline Defect Identification

## 1. Observation

### Executed Commands & Verbatim Outputs
1. **Runtime Verification**:
   - Command: `& .\.venv\Scripts\python.exe -c "import polars, duckdb, unittest; print('Python & core packages OK')"`
   - Output: `Python & core packages OK`
2. **Existing Test Suite Baseline**:
   - Command: `& .\.venv\Scripts\python.exe -m unittest discover -s tests -v`
   - Output: `Ran 19 tests in 45.804s. OK.`
   - Note: Existing tests in `tests/test_cleaning_invariants.py` verify row counts and summary row leakage on selected tables (`biz_110`, `biz_112`, `biz_107`, `biz_105`), but do not verify whether `3 quả` or other commercial units are cast to NaN or dropped.
3. **Investigation of Unit Parsing Flaw**:
   - File: `src/zalochallenge/ingestion/vn_normalizer.py:28-31`
     ```python
     _UNIT_SUFFIX_PATTERN = re.compile(
         r"^([+-]?\d+(?:[.,]\d+)?)\s*(?:ly|cốc|hộp|gói|chai|lon|bát|tô|cái|chiếc|đôi|bộ|kg|g|ml|lít|m|viên|vỉ|thùng|bao|két)$",
         re.IGNORECASE
     )
     ```
   - Test Command:
     ```python
     from zalochallenge.ingestion.vn_normalizer import VNNormalizer
     print('3 quả ->', VNNormalizer.parse_vn_number('3 quả'))
     print('2 lốc ->', VNNormalizer.parse_vn_number('2 lốc'))
     ```
   - Verbatim Output:
     ```
     3 quả -> None
     2 lốc -> None
     ```
   - In `biz_107/SoBanHang.xlsx`: In raw data, `43,079` rows exist with `9,043` rows containing retail unit strings (`3 quả`, `2 lốc`, `1 hộp`, `5 chai`). In the cleaned DataFrame (`t107.df`), `Số lượng` has `1,883` nulls (unexpected NaNs).
4. **Investigation of 386k Row Filtering False Positives**:
   - File: `src/zalochallenge/ingestion/cleaner.py:93-101`:
     ```python
     for col in df.columns:
         if df[col].dtype == pl.String:
             clean_s = df[col].str.strip_chars()
             is_summary_mask = is_summary_mask | (
                 clean_s.str.contains(cls.SUMMARY_PATTERNS.pattern)
                 | clean_s.str.contains(cls.SUMMARY_SUBSTRING_PATTERNS.pattern)
             )
     ```
   - In Polars 3-valued boolean logic, when `clean_s` has `null` values, `str.contains(...)` returns `null`. `False | null` evaluates to `null`.
   - In `DataCleaner.prune_summary_rows` line 111: `cleaned_df = df.filter(~is_summary_mask)`. Because `~null` evaluates to `null`, Polars `filter` drops every row containing a `null` in ANY string column.
   - In `DataCleaner.clean_table` lines 231-239: Step 2 (`prune_summary_rows`) executes BEFORE Step 3 (`apply_forward_fill`).
   - In `biz_103/DonHang_ChiTiet.xlsx` sheet `04_2025`: Out of `2,753` raw rows, `1,655` rows were pruned, leaving only `1,098` rows. Secondary line items under merged invoice headers were discarded as false positives.
5. **Execution of New E2E Requirements Test Suite**:
   - Command: `& .\.venv\Scripts\python.exe -m unittest tests/test_e2e_requirements.py -v`
   - Result:
     ```
     Ran 19 tests in 7.466s
     FAILED (failures=33)
     ```
   - Specific failure points:
     - `test_f3_vietnamese_retail_unit_parsing`: FAILED for `'3 quả'`, `'2 lốc'`, `'5 bịch'`, `'1 bó'`, `'2 cục'`, `'4 cây'`, `'1 can'`, `'2 bình'`.
     - `test_f4_column_aware_quantity_fallback`: FAILED (`hasattr(VNNormalizer, "extract_quantity")` is False).
     - `test_f5_polars_boolean_mask_null_safety`: FAILED (valid rows with nulls in optional columns were dropped).
     - `test_f6_pipeline_step_order_ffill_before_pruning`: FAILED (merged rows dropped due to pruning before forward-fill).
     - `test_compound_packaging_specifications`: FAILED (`'1 hộp 30'`, `'2 lốc 6 lon'`, `'1 thùng 24 lon'`, `'bao 25kg'` returned None).
     - `test_unaccented_and_mixed_diacritics`: FAILED (`'3 qua'`, `'2 loc'`, `'5 bich'`, `'10 hop'` returned None).
     - `test_merged_cells_with_varied_units_interaction`: FAILED (`df.height` 0 != 5).
     - `test_scenario_biz_107_retail_unit_preservation`: FAILED (`AssertionError: 1883 != 0 : Zero Unexpected NaN violation in biz_107: found 1883 NaNs in 'Số lượng'. '3 quả' and '2 lốc' were dropped/converted to NaN.`).
     - `test_scenario_biz_103_invoice_line_item_preservation`: FAILED (`AssertionError: 1098 not greater than 2500 : Massive false positive row drop in biz_103: 1655 rows were pruned!`).

---

## 2. Logic Chain

1. **Premise 1**: `ORIGINAL_REQUEST.md` R1 specifies that `3 quả` is converted to NaN during preprocessing.
2. **Observation Connection**: Observation 3 confirms that `VNNormalizer._UNIT_SUFFIX_PATTERN` does not match `quả` or `lốc`, and `VNNormalizer.parse_vn_number('3 quả')` evaluates to `None`. In `biz_107`, this converts 1,883 valid quantities into NaNs.
3. **Premise 2**: `ORIGINAL_REQUEST.md` R2 states that 386,276 raw rows were dropped (9.66%), requiring an audit of false positives.
4. **Observation Connection**: Observation 4 demonstrates that `DataCleaner.prune_summary_rows` does not call `.fill_null(False)` on Polars string matching expressions, causing rows with null optional fields to be pruned. Furthermore, `prune_summary_rows` runs prior to `apply_forward_fill`, orphaning child rows in merged Excel workbooks (e.g. 1,655 rows dropped in `biz_103/04_2025`).
5. **Premise 3**: Test writer must write opaque-box tests covering Tiers 1-4 that fail on the current buggy code and pass when the implementation is fixed in M2-M4.
6. **Observation Connection**: Observation 5 establishes that `tests/test_e2e_requirements.py` compiles cleanly, runs in 7.47 seconds under standard `unittest`, passes invariant checks on working features, and fails on the 9 exact buggy behaviors with 33 subtest failures.

---

## 3. Caveats

1. **No Implementation Code Modified**: In strict adherence to the QA / Test Writer role constraints, no changes were made to `src/zalochallenge/ingestion/vn_normalizer.py`, `src/zalochallenge/ingestion/cleaner.py`, or any other implementation files. Implementation fixes must be executed by the Milestone 2 implementation agent.
2. **Test Independence**: Every test in `tests/test_e2e_requirements.py` is self-contained. Tier 4 tests test live datasets if available in `data/train/train/data/` and provide deterministic, high-fidelity synthetic fallbacks if the local environment is missing data.
3. **Pytest Absence**: As noted in constraints, `pytest` is absent from `.venv`. All tests and runner scripts rely strictly on standard library `unittest`.

---

## 4. Conclusion

1. **Deliverables Completed**:
   - `TEST_INFRA.md` created at project root defining testing philosophy, F1-F14 inventory, 4-tier architecture, SME scenarios, and quality invariant thresholds.
   - `tests/test_e2e_requirements.py` created containing 19 test methods covering Tiers 1-4 with zero facade tests.
   - `TEST_READY.md` created at project root summarizing the runner manual, baseline failure analysis, coverage matrix, and feature checklist.
2. **Readiness**:
   - The test suite is fully functional and ready for Milestone 2 (`M2: Pipeline Fix & Preservation of Valid Rows`).
   - The failing tests provide a clear, unambiguous specification and regression verification suite for the implementing agents.

---

## 5. Verification Method

To independently verify the test suite and baseline defect reproduction:

1. **Run the complete E2E requirement test suite**:
   ```powershell
   & .\.venv\Scripts\python.exe -m unittest tests/test_e2e_requirements.py -v
   ```
   *Expected Result*: Ran 19 tests in ~7.5s, with 10 passes and 9 failures (33 subtest failures).
2. **Verify specific failure on '3 quả' (R1 / Feature F3)**:
   ```powershell
   & .\.venv\Scripts\python.exe -m unittest tests.test_e2e_requirements.TestTier1FeatureCoverage.test_f3_vietnamese_retail_unit_parsing -v
   ```
   *Expected Result*: FAIL on `'3 quả'` and `'2 lốc'`.
3. **Verify specific failure on merged cell row drop (R2 / Feature F5, F6)**:
   ```powershell
   & .\.venv\Scripts\python.exe -m unittest tests.test_e2e_requirements.TestTier1FeatureCoverage.test_f5_polars_boolean_mask_null_safety -v
   & .\.venv\Scripts\python.exe -m unittest tests.test_e2e_requirements.TestTier1FeatureCoverage.test_f6_pipeline_step_order_ffill_before_pruning -v
   ```
   *Expected Result*: Both tests FAIL.
4. **Verify real SME workload defect on biz_107 and biz_103**:
   ```powershell
   & .\.venv\Scripts\python.exe -m unittest tests.test_e2e_requirements.TestTier4RealWorldSMEWorkloads.test_scenario_biz_107_retail_unit_preservation -v
   & .\.venv\Scripts\python.exe -m unittest tests.test_e2e_requirements.TestTier4RealWorldSMEWorkloads.test_scenario_biz_103_invoice_line_item_preservation -v
   ```
   *Expected Result*: `biz_107` fails with 1,883 NaNs in 'Số lượng'; `biz_103` fails with 1,655 rows pruned.
5. **Invalidation Condition**: If any test in `test_e2e_requirements.py` passes falsely without exercising the code, or if tests crash due to syntax errors or missing third-party dependencies, this handoff is invalidated.
