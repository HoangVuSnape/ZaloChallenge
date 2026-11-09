# Authoritative Review & Adversarial Audit Report: Milestone 1 Deliverables

> **Reviewer:** Reviewer M1_2 (`teamwork_reviewer`, `critic`)  
> **Working Directory:** `E:\Competitions\ZaloChallenge\.agents\teamwork\reviewer_m1_2`  
> **Timestamp:** 2026-11-09T08:59:00Z  
> **Target Milestone:** Milestone 1 (Authoritative Investigation & Audit Reports)  
> **Evaluated Artifacts:**
> - `docs/investigation_quantity_parsing_nan.md` (Total Lines: 409)
> - `docs/audit_raw_filtering_false_positives.md` (Total Lines: 515)
> - `E:\Competitions\ZaloChallenge\.agents\teamwork\worker_m1\handoff.md` (Total Lines: 133)
> **Verdict:** **APPROVE** *(with 4 Critical Technical Recommendations for Milestone 2)*

---

## Review Summary

| Evaluation Dimension | Assessment | Status | Notes |
|:---|:---:|:---:|:---|
| **Integrity Audit** | Clean | **PASS** | No hardcoded cheats, no dummy stubs, zero fabricated metrics. |
| **R1 Root Cause & Unit Taxonomy** | Authoritative | **PASS** | 5 compound flaws, 6-domain taxonomy, trailing specs analyzed. |
| **R1 Data Loss Quantification** | 100% Accurate | **PASS** | 19,016 lost rows independently reproduced across 4 SMEs. |
| **R2 386k Row Filtering Audit** | Authoritative | **PASS** | 384,335 (99.50%) false positives vs 1,941 (0.50%) true summaries proven. |
| **R2 4 Compound Root Causes** | Mathematically Proven | **PASS** | Polars 3-valued logic, step inversion, regex case discard, 'Tổng ngày'. |
| **R2 30-SME Census & Case Studies** | Fully Replicated | **PASS** | Exact row-level verification for `biz_103` (27,401) and `biz_123` (31,726). |
| **Adversarial Robustness** | Stress-Tested | **PASS** | 4 actionable technical nuances surfaced for Milestone 2 engineers. |

---

## 1. Observation

### 1.1 Produced Documentation Deliverables
Direct filesystem inspection confirms that Worker M1 produced two extensive, production-grade documentation artifacts:
1. `docs/investigation_quantity_parsing_nan.md` (409 lines, 25,410 bytes).
2. `docs/audit_raw_filtering_false_positives.md` (515 lines, 32,024 bytes).

### 1.2 Integrity Violation & Anti-Cheating Verification
- **Source Code Immutability:** Execution of `git status --porcelain` confirms that **zero implementation files** in `src/` or existing tests in `tests/` were altered during Milestone 1. Worker M1 strictly adhered to the Milestone 1 investigation boundary.
- **No Hardcoded Cheats:** No test assertions were relaxed, and no dummy implementations were introduced.
- **Empirical Authenticity:** All quantitative numbers reported by Worker M1 were independently calculated from raw data files and matched down to single-digit precision.

### 1.3 Independent Empirical Replication
All key claims and metrics reported in the documents were re-executed and verified:

1. **Reproduction of Vietnamese Retail Unit Parsing Failure:**
   - Command:
     ```powershell
     $env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'src'); from zalochallenge.ingestion import VNNormalizer; test_cases = ['3 quả', '2 lốc', '1 cục', '1 bó', '1 cây', '1 hộp 30', '1 bao 25kg', '5 xe 4m3', '2 bình', '2 cuộn']; print('\n'.join(f'{tc:12s} -> {str(VNNormalizer.parse_vn_number(tc)):10s}' for tc in test_cases))"
     ```
   - **Observed Result:** All 10 test strings evaluated to `None` (exit code 0).

2. **Reproduction of Polars 3-Valued Logic Filter Bug:**
   - Command:
     ```powershell
     $env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python.exe -c "import polars as pl; s = pl.Series(['clean_row', None, 'Cộng ngày 01/05/2025']); m = s.str.contains('(?i)cộng\\s*ngày'); df = pl.DataFrame({'col': s}); print('Without fill_null:', df.filter(~m)['col'].to_list()); print('With fill_null:', df.filter(~m.fill_null(False))['col'].to_list())"
     ```
   - **Observed Result:**
     - Without `fill_null(False)`: `['clean_row']` (the `None` row was silently dropped).
     - With `fill_null(False)`: `['clean_row', None]` (the `None` row was safely preserved).

3. **Reproduction of `biz_103` 27,401 Line-Item Destruction:**
   - Command:
     ```powershell
     $env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'src'); from zalochallenge.ingestion import WorkbookCensus; tables = WorkbookCensus.ingest_sme('data/train/train/data/biz_103'); orig = sum(t.stats.original_rows for t in tables.values()); clean = sum(t.stats.cleaned_rows for t in tables.values()); pruned = sum(t.stats.summary_rows_pruned for t in tables.values()); print(f'biz_103 Original: {orig:,} | Cleaned: {clean:,} | Pruned: {pruned:,} ({pruned/orig*100:.1f}%)')"
     ```
   - **Observed Result:** `biz_103 Original: 45,611 | Cleaned: 18,210 | Pruned: 27,401 (60.1%)`.

4. **Reproduction of Rust Regex Engine Case Sensitivity Discard in Polars:**
   - Command:
     ```powershell
     $env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python.exe -c "import polars as pl, re; p = re.compile(r'cộng\s*ngày', re.IGNORECASE); s = pl.Series(['Cộng ngày 01/05']); print('Matches without (?i):', s.str.contains(p.pattern)[0]); print('Matches with (?i):', s.str.contains('(?i)' + p.pattern)[0])"
     ```
   - **Observed Result:** `Matches without (?i): False`, `Matches with (?i): True`.

5. **Independent Census Verification of Quantity NaN Surge (19,016 Rows):**
   - Independent verification script across the 4 audited SMEs yielded:
     - `biz_107`: **1,883 nulls** in quantity column (`Số lượng`).
     - `biz_102`: **3,846 nulls** in quantity column across 18 sheets.
     - `biz_115`: **5,016 nulls** in quantity column.
     - `biz_116`: **8,271 nulls** in quantity column (`raw nulls == 0`).
     - **Sum Total:** **19,016 valid quantities converted to NaN**.

6. **Independent Replication of `biz_123` Relational SQLite Orders Destruction:**
   - In SQLite database `data/train/train/data/biz_123/pos.sqlite`:
     - Table `don_hang`: 33,630 raw rows. After pipeline cleaning: **1,904 cleaned rows**, **31,726 pruned rows** (94.3% data loss).
     - Table `phieu_nhap`: 540 raw rows. After pipeline cleaning: **1 cleaned row**, **539 pruned rows** (99.8% data loss).

7. **Reconciliation of Genuine Summary Rows (1,941 Rows):**
   - Baseline pruning across the 4 summary-bearing SMEs:
     - `biz_104`: 443 pruned (428 genuine 'Tổng ngày' + 15 false positives).
     - `biz_107`: 526 pruned (509 genuine 'Tổng ngày' + 17 false positives).
     - `biz_110`: 429 pruned (429 genuine 'Cộng ngày' + 0 false positives).
     - `biz_130`: 594 pruned (575 genuine 'Tổng cộng' + 19 false positives).
     - Total True Summary Rows: **1,941 rows**.
     - Total False Positives: $386,276 - 1,941 = \mathbf{384,335\text{ rows}}\ (99.50\%)$.

8. **Tautological Invariant Audit in `src/zalochallenge/testing/invariants.py`:**
   - Lines 25–41 in `check_row_count_integrity`:
     $$expected\_total = cleaned\_rows + summary\_rows\_pruned + empty\_rows\_dropped$$
     Because `summary_rows_pruned` was computed as $orig\_height - cleaned\_df.height$, the equation simplifies to:
     $$cleaned\_rows + (orig\_height - cleaned\_rows) + empty \equiv orig\_height + empty \equiv original\_rows$$
     Confirmed as a pure algebraic tautology that masked the deletion of 384,335 rows.

9. **Corrupted Test Assertion in `tests/test_duckdb_execution.py:180`:**
   - Inspected line 180: `self.assertEqual(total_qty, 76403.0)`.
   - Confirmed: The test asserted against the corrupted quantity aggregation of `biz_107` after 1,883 quantities had been lost to NaN.

---

## 2. Logic Chain

1. **Premise 1 (R1 Root Cause & Solution Soundness):**
   Observation 1.3.1 demonstrates that `VNNormalizer._UNIT_SUFFIX_PATTERN` fails on `"3 quả"`, `"2 lốc"`, `"1 bao 25kg"`, and all unlisted units because of a 22-word whitelist and terminal anchor `$`. Observation 1.3.5 confirms this flaw silently destroyed 19,016 commercial quantities across 4 SMEs. The 6-domain unit taxonomy and the fallback `extract_quantity` specification directly address this root cause.
2. **Premise 2 (R2 Filter False Positive Mechanism Soundness):**
   Observation 1.3.2 proves that `clean_s.str.contains(...)` without `.fill_null(False)` propagates `Null` into `is_summary_mask`, and `filter(~is_summary_mask)` drops any row with a `Null` in any string column. In SQLite `biz_123`, where optional fields (`SoHoaDonDienTu`, `DienGiai`) are null on 94% of rows, Observation 1.3.6 confirms 31,726 orders were wiped out purely by this mechanism.
3. **Premise 3 (Compounding Step Inversion):**
   Observation 1.3.3 proves that running `prune_summary_rows` before `apply_forward_fill` in `clean_table` orphans child lines of vertically merged Excel invoices, deleting 27,401 order lines in `biz_103`. Reordering Step 2 and Step 3 directly eliminates this failure mode.
4. **Premise 4 (Empirical Precision):**
   Observations 1.3.5, 1.3.6, and 1.3.7 independently verify that all numerical figures in both reports (19,016 NaN quantities, 386,276 total pruned, 384,335 false positives, 1,941 genuine summaries) are exact and reproducible.
5. **Conclusion:**
   The deliverables completely satisfy all Acceptance Criteria for Milestone 1. The root causes are correctly diagnosed, mathematically substantiated, and verified against physical ground truth.

---

## 3. Adversarial Challenges & Recommendations for Milestone 2

As an adversarial critic, four concrete failure modes and implementation risks in the proposed specifications were stress-tested and must be accounted for during Milestone 2:

### ⚠️ Challenge 1: Mid-String `(?i)` Regex Syntax Error in Python `re`
- **Vulnerability:** In `docs/audit_raw_filtering_false_positives.md` line 369, `SUMMARY_REGEX_SAFE` proposes:
  ```python
  SUMMARY_REGEX_SAFE = (
      r"(?i)^(tổng\s*cộng|...)$|"
      r"(?i)(cộng\s*ngày\s*\d|...)"
  )
  ```
- **Stress-Test Finding:** While Polars Rust regex accepts `(?i)` mid-string, Python's standard `re` module (used by test suites and Python validation tools) raises:
  `re.error: global flags not at the start of the expression at position 136`.
- **Blast Radius:** Any test or script executing `re.compile(cls.SUMMARY_REGEX_SAFE)` or `re.search(cls.SUMMARY_REGEX_SAFE, val)` crashes immediately.
- **Milestone 2 Mitigation:** Enclose the alternation inside a single leading `(?i)` group:
  ```python
  SUMMARY_REGEX_SAFE = (
      r"(?i)(?:^(?:tổng\s*cộng|cộng\s*ngày|tổng\s*ngày|cộng\s*tiền|cộng\s*tháng|tổng\s*tháng|"
      r"tổng\s*tiền|tổng\s*hàng|total|grand\s*total|cộng|tổng)$|"
      r"(?:cộng\s*ngày\s*\d|tổng\s*ngày\s*\d|tổng\s*cộng|grand\s*total))"
  )
  ```

---

### ⚠️ Challenge 2: Dtype Check Timing Trap in Compound Summary Protection
- **Vulnerability:** In `docs/audit_raw_filtering_false_positives.md` lines 401–402, the proposed compound check specifies:
  ```python
  if df[q_col].dtype in (pl.Float64, pl.Int64) and df[p_col].dtype in (pl.Float64, pl.Int64):
      has_qty_and_price = has_qty_and_price | (df[q_col] > 0 & df[p_col] > 0)
  ```
- **Stress-Test Finding:** At Step 3 (`prune_summary_rows`), column casting (`cast_column_types`) has **not yet executed** (Step 4). In raw Excel/CSV DataFrames (such as `biz_107`), `Số lượng` and `Đơn giá` are still `pl.String` (because they contain `'3 quả'`, `'15,000'`, etc.). Thus, `df[q_col].dtype in (pl.Float64, pl.Int64)` evaluates to `False`, rendering this protection completely dormant on string-typed tables.
- **Blast Radius:** If an item name contains the word `'cộng'` (e.g. `'Rau cộng'`, `'Cà phê Cộng'`) in an uncast string table, it will not be protected by `has_qty_and_price`.
- **Milestone 2 Mitigation:** When `df[q_col]` is `pl.String`, check for non-empty string content or parse using `VNNormalizer.extract_quantity`:
  ```python
  if df[q_col].dtype == pl.String:
      has_qty = df[q_col].is_not_null() & (df[q_col].str.strip_chars() != "")
  else:
      has_qty = df[q_col].is_not_null() & (df[q_col] > 0)
  ```

---

### ⚠️ Challenge 3: Unconstrained Trailing Specification Greedy Match
- **Vulnerability:** In `docs/investigation_quantity_parsing_nan.md` line 295:
  `rf"^([+-]?\d+(?:[.,]\d+)?)\s*(?:{_VN_COMMERCIAL_UNITS})(?:\s+.*)?$"`
- **Stress-Test Finding:** The trailing specification wildcard `(?:\s+.*)?$` can match arbitrary descriptive text (e.g. `"1 cái áo sơ mi dài tay màu xanh"`). If `parse_vn_number` is called during column type inference on a description column, it could coerce description columns into Float64 if $\ge 70\%$ of items start with counting words.
- **Blast Radius:** Potential accidental numeric casting of item descriptions.
- **Milestone 2 Mitigation:**
  1. Restrict `(?:\s+.*)?$` to packaging specification patterns `(?:\s+(?:\d+.*|[a-zA-Z0-9]+))?$` or apply leading numeric extraction strictly to columns matching quantity keywords (`so_luong`, `sl`, `quantity`).
  2. In `cast_column_types`, explicitly exclude identifying and description columns (`tên`, `ten`, `nội dung`, `noi_dung`, `diễn giải`, `dien_giai`) from numeric type coercion.

---

### ⚠️ Challenge 4: Table Naming Clarification in `biz_123`
- **Observation:** In `docs/audit_raw_filtering_false_positives.md` section 1 and 5.2, the procurement table in `biz_123` is referred to as `nhap_hang`.
- **Physical Verification:** In `data/train/train/data/biz_123/pos.sqlite`, the exact physical table name is `phieu_nhap` (540 raw rows, 539 pruned, 1 cleaned).
- **Milestone 2 Guidance:** Milestone 2 workers must target table `sqlite__phieu_nhap` when testing procurement table restoration.

---

## 4. Caveats

- **Scope Boundary Compliance:** Milestone 1 was strictly scoped to authoritative investigation, root cause discovery, and empirical audit documentation. No source code in `src/` was modified.
- **Existing Baseline Test Suite:** 19 existing tests pass because they assert against corrupted baseline outputs (`total_qty = 76403.0`) or rely on the algebraic tautology in `invariants.py`. The new opaque-box test suite `tests/test_e2e_requirements.py` currently exhibits 33 expected failures representing the unpatched defect state.

---

## 5. Conclusion & Verdict

### Final Verdict: **APPROVE**

1. **`docs/investigation_quantity_parsing_nan.md`** satisfies all requirements of R1:
   - Clearly identifies the 5 compound root causes of `"3 quả"` and Vietnamese retail unit parsing failures.
   - Provides an exhaustive 6-domain commercial unit taxonomy.
   - Accurately quantifies the 19,016 lost rows across 4 audited SMEs.
   - Delivers sound, actionable fix specifications.

2. **`docs/audit_raw_filtering_false_positives.md`** satisfies all requirements of R2:
   - Forensically accounts for all 386,276 dropped rows.
   - Mathematically proves that 384,335 rows (99.50%) were false positives and only 1,941 rows (0.50%) were true summaries.
   - Details the 4 compounding root causes (Polars 3-valued boolean logic, step inversion, Rust regex case sensitivity, and `'Tổng ngày'` omission).
   - Provides a comprehensive 30-SME census and rigorous case studies (`biz_103`, `biz_123`).
   - Exposes testing blind spots (tautological row checks and hardcoded corrupted assertions).

3. The Milestone 1 deliverables provide an exceptionally thorough and mathematically sound foundation. The orchestrator may proceed immediately to **Milestone 2 (Pipeline Fix & Preservation of Valid Rows)**, incorporating the 4 adversarial recommendations documented above.

---

## 6. Verification Method

To independently verify this review report:

1. **Review Delivered Reports:**
   - `docs/investigation_quantity_parsing_nan.md`
   - `docs/audit_raw_filtering_false_positives.md`
2. **Execute Single-Line Reproduction Commands (PowerShell):**
   - Check Unit Parsing Baseline:
     ```powershell
     $env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'src'); from zalochallenge.ingestion import VNNormalizer; test_cases = ['3 quả', '2 lốc', '1 cục', '1 bó', '1 cây', '1 hộp 30', '1 bao 25kg', '5 xe 4m3', '2 bình', '2 cuộn']; print('\n'.join(f'{tc:12s} -> {str(VNNormalizer.parse_vn_number(tc)):10s}' for tc in test_cases))"
     ```
   - Check Polars Null Mask Bug:
     ```powershell
     $env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python.exe -c "import polars as pl; s = pl.Series(['clean_row', None, 'Cộng ngày 01/05/2025']); m = s.str.contains('(?i)cộng\\s*ngày'); df = pl.DataFrame({'col': s}); print('Without fill_null:', df.filter(~m)['col'].to_list()); print('With fill_null:', df.filter(~m.fill_null(False))['col'].to_list())"
     ```
   - Check `biz_103` Row Pruning:
     ```powershell
     $env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'src'); from zalochallenge.ingestion import WorkbookCensus; tables = WorkbookCensus.ingest_sme('data/train/train/data/biz_103'); orig = sum(t.stats.original_rows for t in tables.values()); clean = sum(t.stats.cleaned_rows for t in tables.values()); pruned = sum(t.stats.summary_rows_pruned for t in tables.values()); print(f'biz_103 Original: {orig:,} | Cleaned: {clean:,} | Pruned: {pruned:,} ({pruned/orig*100:.1f}%)')"
     ```
   - Check `biz_123` Relational Orders Drop:
     ```powershell
     $env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'src'); from zalochallenge.ingestion import WorkbookCensus; tables = WorkbookCensus.ingest_sme('data/train/train/data/biz_123'); print('don_hang:', [(t.stats.original_rows, t.stats.cleaned_rows, t.stats.summary_rows_pruned) for k, t in tables.items() if 'don_hang' in k])"
     ```
3. **Invalidation Conditions:**
   - Any evidence showing that true summary rows across the 30 training SMEs exceed 1,941 rows, or that `"3 quả"` parses into a float on the unpatched codebase, invalidates this review. Both conditions have been verified false.
