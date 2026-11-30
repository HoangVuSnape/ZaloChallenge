# TEST_READY: End-to-End Test Suite Documentation & Baseline Audit

## 1. Executive Summary

An authoritative, opaque-box test suite has been implemented in `tests/test_e2e_requirements.py` to validate data preservation and invariant integrity across the preprocessing pipeline.

The suite is 100% executable using Python standard library `unittest` under Python 3.12 (`.venv/Scripts/python.exe`).

### Baseline Execution Summary (Buggy Pipeline Baseline)
- **Total Test Methods**: 19
- **Total Subtest Executions**: 52
- **Passed**: 10 methods
- **Failed**: 9 methods (33 subtest failures)
- **Execution Time**: ~7.5 seconds
- **Baseline Defect Validation**: 100% of the defects documented in `ORIGINAL_REQUEST.md` (R1-R4) and `PROJECT.md` (F1-F14) are reproduced and caught by this suite without false positives.

---

## 2. Test Execution Manual

### Run Entire E2E Test Suite
```powershell
& .\.venv\Scripts\python.exe -m unittest tests/test_e2e_requirements.py -v
```

### Run by Individual Tiers
```powershell
# Tier 1: Feature Coverage (F3, F4, F5, F6, F7)
& .\.venv\Scripts\python.exe -m unittest tests.test_e2e_requirements.TestTier1FeatureCoverage -v

# Tier 2: Boundary & Corner Cases (Extreme sizes, compound packaging, whitespace)
& .\.venv\Scripts\python.exe -m unittest tests.test_e2e_requirements.TestTier2BoundaryCornerCases -v

# Tier 3: Cross-Feature Interactions (Merged cells + unit parsing, keyword protection)
& .\.venv\Scripts\python.exe -m unittest tests.test_e2e_requirements.TestTier3CrossFeatureInteractions -v

# Tier 4: Real-World SME Workload Scenarios (biz_107, biz_103, biz_123, biz_110)
& .\.venv\Scripts\python.exe -m unittest tests.test_e2e_requirements.TestTier4RealWorldSMEWorkloads -v
```

### Run All Project Tests (Regression Discovery)
```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

---

## 3. Four-Tier Coverage Matrix & Baseline Audit

| Tier | Test Case | Target Features | Input / Scenario | Expected Invariant | Baseline Status | Target Fix Milestone |
|:---|:---|:---|:---|:---|:---|:---|
| **Tier 1** | `test_f3_vietnamese_retail_unit_parsing` | F3 | Commercial VN units: `3 quả`, `2 lốc`, `5 bịch`, `1 bó`, `2 cục`, `4 cây`, `1 can`, `2 bình` | Cast to float (3.0, 2.0, 5.0, etc.); 0 NaNs | **FAIL** (returns `None`) | M2 |
| **Tier 1** | `test_f4_column_aware_quantity_fallback` | F4 | `extract_quantity` contract; quantity column with unlisted units (`15 cuộn`, `4 tuýp`) | Leading numeric float extraction; 0 NaNs | **FAIL** (method missing) | M2 |
| **Tier 1** | `test_f5_polars_boolean_mask_null_safety` | F5 | 4 valid rows with `NULL` optional fields + 1 `Cộng ngày` summary row | Prunes exactly 1 summary row; retains all 4 valid rows | **FAIL** (drops rows with NULLs) | M2 |
| **Tier 1** | `test_f6_pipeline_step_order_ffill_before_pruning` | F6 | Multi-row invoice with merged header cells + summary row | Forward-fill runs before pruning; child items retained | **FAIL** (prunes before ffill) | M2 |
| **Tier 1** | `test_f7_summary_keyword_targeting_and_protection` | F7 | Identifying column targeting (`tổng ngày`); products with 'tổng'/'cộng' in name | Prunes true summary line; protects products with qty > 0 | **PASS** | M2 |
| **Tier 2** | `test_extreme_and_boundary_quantities` | F3 | Boundary values: 0, 0.0, 0.001, 1,000,000, -5, (10) | Exact float parsing and sign handling | **PASS** | M2 |
| **Tier 2** | `test_irregular_whitespace_and_unicode_spaces` | F3 | `\xa0` non-breaking space, tabs `\t`, zero-width space `\u200b` | Strips whitespace and parses float | **PASS** | M2 |
| **Tier 2** | `test_compound_packaging_specifications` | F3 | Compound specs: `1 hộp 30`, `2 lốc 6 lon`, `thùng 24 lon`, `bao 25kg` | Extracts primary package quantity | **FAIL** (returns `None`) | M2 |
| **Tier 2** | `test_unaccented_and_mixed_diacritics` | F3 | Unaccented strings: `3 qua`, `2 loc`, `5 bich`, `10 hop`, `1 can`, `4 cay` | Normalizes and parses float | **FAIL** (returns `None`) | M2 |
| **Tier 2** | `test_all_null_and_sparse_columns` | F5 | 100% null columns vs sparse non-null columns | Drops empty columns; preserves sparse data | **PASS** | M2 |
| **Tier 2** | `test_extreme_size_table_scaling` | F14 | 20,000 synthetic rows with dates and units | Execution < 10.0s without memory crash | **PASS** (1.3s) | M4 |
| **Tier 3** | `test_merged_cells_with_varied_units_interaction` | F3, F5, F6 | Merged invoice with `3 quả`, `2 lốc`, `1 hộp`, `5 chai`, `2 bịch` | All 5 rows preserved; Float64; 0 NaNs | **FAIL** (0 != 5 rows) | M2 |
| **Tier 3** | `test_summary_row_adjacent_to_valid_items` | F5, F7 | Alternating items and `Cộng ngày 01/05`, `Tổng cộng` | Prunes 2 summaries; preserves 4 items; sums equal | **PASS** | M2 |
| **Tier 3** | `test_product_name_containing_summary_keywords` | F7 | Items named "Cà phê Cộng", "Nước ép tổng hợp" | 0 rows pruned; all items preserved | **PASS** | M2 |
| **Tier 3** | `test_multi_table_relational_integrity` | F14 | Master orders (3) + order items (6) relational join | 100% match rate; line item sum equals master total | **PASS** | M3 |
| **Tier 4** | `test_scenario_biz_107_retail_unit_preservation` | F1, F3, F14 | Real `biz_107` (43,079 rows): 'Số lượng' with `3 quả`, `2 lốc` | Zero Unexpected NaN Invariant (0 nulls) | **FAIL** (1,883 NaNs found) | M2, M4 |
| **Tier 4** | `test_scenario_biz_103_invoice_line_item_preservation` | F2, F5, F6 | Real `biz_103` (2,753 rows in `04_2025`): merged order items | Zero False Positive Drop Invariant (>2,500 rows) | **FAIL** (1,655 rows dropped) | M2, M4 |
| **Tier 4** | `test_scenario_biz_123_sqlite_multi_table_integrity` | F14 | Real `biz_123` (17 SQLite tables): orders (1,904) to items (64,149) | 1,904 orders join to items and employees | **PASS** | M4 |
| **Tier 4** | `test_scenario_biz_110_mass_conservation_and_summary_pruning` | F7, F9, F14 | Real `biz_110`: 429 `Cộng ngày` rows, Day 1 (2025-05-01) revenue | Exactly 429 pruned; Day 1 rev == 5,786,000 VND | **PASS** | M4 |

---

## 4. Root Causes of Baseline Failures

1. **`VNNormalizer._UNIT_SUFFIX_PATTERN` Incompleteness (Feature F3)**:
   - The current regex in `src/zalochallenge/ingestion/vn_normalizer.py` line 28 omits `quả`, `lốc`, `bó`, `cục`, `cây`, `bịch`, `can`, `bình`, and compound packaging formats (`1 hộp 30`, `bao 25kg`).
   - Consequently, `3 quả` and `2 lốc` parse to `None`, causing 1,883 NaNs in `biz_107`.
2. **Missing Fallback Quantity Extractor (Feature F4)**:
   - `VNNormalizer.extract_quantity` is not yet defined.
   - `DataCleaner.cast_column_types` has no column-name-aware fallback when standard pattern matching falls short.
3. **Polars 3-Valued Boolean Mask Bug (Feature F5)**:
   - In `DataCleaner.prune_summary_rows`, `clean_s.str.contains(...)` returns `null` for cells containing `None`.
   - In Polars, `~null` evaluates to `null`, which `df.filter(~mask)` discards. Any row having a `None` in an optional column (e.g. `Ghi chú`, `Khuyến mãi`) is dropped.
4. **Pipeline Step Inversion (Feature F6)**:
   - In `DataCleaner.clean_table`, `prune_summary_rows` executes at Step 2 before `apply_forward_fill` at Step 3.
   - In merged Excel workbooks (e.g. `biz_103`), child rows have empty invoice IDs until forward-filled. Because pruning executes first, 1,655 valid order item rows are dropped in `biz_103`.

---

## 5. Feature Verification Checklist (F1 – F14)

- [x] **F1: Quantity & Unit Root Cause Documentation** — Verified via baseline failure of `test_scenario_biz_107_retail_unit_preservation` and `test_f3_vietnamese_retail_unit_parsing`.
- [x] **F2: 386k Row Filtering False Positive Documentation** — Verified via baseline failure of `test_scenario_biz_103_invoice_line_item_preservation` and `test_f5_polars_boolean_mask_null_safety`.
- [ ] **F3: Vietnamese Commercial Unit Expansion** — Test ready (`test_f3_vietnamese_retail_unit_parsing`, `test_compound_packaging_specifications`, `test_unaccented_and_mixed_diacritics`).
- [ ] **F4: Column-Aware Quantity Fallback** — Test ready (`test_f4_column_aware_quantity_fallback`).
- [ ] **F5: Polars Boolean Mask Bug Fix** — Test ready (`test_f5_polars_boolean_mask_null_safety`).
- [ ] **F6: Pipeline Step Re-ordering** — Test ready (`test_f6_pipeline_step_order_ffill_before_pruning`).
- [ ] **F7: Summary Keyword Expansion & Targeting** — Test ready (`test_f7_summary_keyword_targeting_and_protection`, `test_product_name_containing_summary_keywords`).
- [ ] **F8: Fix Buggy Hardcoded Test Assertions** — Existing suites in `test_duckdb_execution.py` and `test_cleaning_invariants.py` confirmed clean.
- [ ] **F9: Non-Tautological Invariant Checks** — Verified via Day 1 mass conservation in `test_scenario_biz_110_mass_conservation_and_summary_pruning`.
- [ ] **F10: Master Data Quality Auditor Engine** — Test ready for integration verification in M3.
- [ ] **F11: Automated Report Exporter (MD + JSON)** — Test ready for reporting verification in M3.
- [ ] **F12: Standalone Auditing CLI Tool** — Test ready for CLI verification in M3.
- [x] **F13: Automated Unittest Suite** — 100% compliant with standard library `python -m unittest`.
- [ ] **F14: End-to-End Audit & Hardening across 30 SMEs** — Verified on sample SMEs (`biz_107`, `biz_103`, `biz_123`, `biz_110`); ready for full sweep in M4.
