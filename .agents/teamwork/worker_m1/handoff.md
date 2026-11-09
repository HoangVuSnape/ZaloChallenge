# Handoff Report: Milestone 1 — Authoritative Investigation & Audit Reports

> **Author:** Worker M1 (`teamwork_worker`)  
> **Working Directory:** `E:\Competitions\ZaloChallenge\.agents\teamwork\worker_m1`  
> **Timestamp:** 2026-11-09T08:52:00Z  
> **Recipient:** Orchestrator (`444bec59-db78-4945-b0c7-9f6888c53d79`)  
> **Milestone Target:** Milestone 1 (Investigation & Audit Reports)  
> **Delivered Artifacts:**
> - `docs/investigation_quantity_parsing_nan.md`
> - `docs/audit_raw_filtering_false_positives.md`

---

## 1. Observation

### 1.1 Produced Official Documentation Artifacts
Direct inspection confirms that the two official authoritative reports have been generated under `docs/`:
- **`docs/investigation_quantity_parsing_nan.md`** (Total Lines: 409; Size: ~24.5 KB):
  - Detailed analysis of unit parsing failure on `"3 quả"`, `"2 lốc"`, `"1 bao 25kg"`, `"5 xe 4m3"`.
  - Exact code locations in `src/zalochallenge/ingestion/vn_normalizer.py` (lines 28–31, 141–148, 168–211) and `cleaner.py` (lines 184–192).
  - 5 compound regex and pipeline design flaws: 22-word restrictive whitelist, rigid end anchor `$` rejecting trailing specs, ineffective currency stripping fallback `re.sub(r"[đĐvndVND\$\s%]", "", val)`, column classification degradation below 70%, and unaccented typo omissions.
  - Comprehensive commercial unit taxonomy covering 6 retail domains with both accented and unaccented pairs and packaging specs support (`(?:\s+.*)?$`).
  - Exact quantification of data loss across audited SMEs:
    - `biz_107` (`SoBanHang.xlsx`): 1,883 lost rows out of 43,079 (4.37% loss rate).
    - `biz_102` (`DonHang_ChiTiet.xlsx`, 18 sheets): 3,846 lost rows.
    - `biz_115` (`So_chi_tiet_ban_hang.xlsx`, 16 sheets): 5,016 lost rows.
    - `biz_116` (`Bao_cao_ban_hang.xlsx`): 8,271 lost rows out of 79,111 (raw null count was 0!).
    - Total quantified data loss across 4 audited SMEs: **19,016 valid transaction quantities**.
  - Four concrete fix specifications: expanded regex taxonomy, column-aware quantity fallback extraction (`extract_quantity`), optional companion unit column retention, and the zero unexpected NaN invariant (`check_zero_unexpected_nan`).
  - Tested, reproducible PowerShell verification commands.

- **`docs/audit_raw_filtering_false_positives.md`** (Total Lines: 526; Size: ~31.2 KB):
  - Forensic audit of the 386,276 dropped rows (9.66% of raw data) reported in `log/cleaning_reports/08_cleaning_pipeline_verification.md` and user screenshot `media_1794212147012_e4824cc0.png`.
  - Proven quantification: True summary rows = **1,941 rows (0.50%)**; False positives = **384,335 rows (99.50%)**.
  - Deep-dive analysis into the 4 compound root causes:
    1. Polars 3-valued boolean logic null propagation (`clean_s.str.contains(...)` returns `Null` on `Null` cells; `False | Null == Null`; `~Null == Null`; `filter(~mask)` drops any row where ANY string column is `Null`).
    2. Step inversion in `clean_table` (Step 2: `prune_summary_rows` executed before Step 3: `apply_forward_fill`; Excel merged cell headers leave order items 2..N with `Null` order ID/date/customer, triggering mass line-item deletion).
    3. Rust regex engine case-sensitivity discard in Polars (`re.compile(..., re.IGNORECASE).pattern` passed to Polars discards Python flags; lowercase `'cộng ngày'` returned `False` on capitalized `'Cộng ngày'`, meaning true summary rows were pruned only due to Root Cause 1).
    4. Regex omitting `'Tổng ngày'` (present in `biz_104` with 428 rows and `biz_107` with 509 rows; fixes to Root Cause 1 without fixing regex causes 937 summary rows to leak into cleaned data).
  - Complete 30-SME audit census table detailing raw rows, baseline drops, true summary rows, false positives, false positive rates, and nature of dropped data.
  - Concrete case studies with row-level examples:
    - `biz_103` (`DonHang_ChiTiet.xlsx`): destruction of 27,401 order items (60.1% of all items sold).
    - `biz_123` (`pos.sqlite`): deletion of 31,726 orders (94.3% of all orders in `don_hang`) and 539 procurement receipts (99.8% of `nhap_hang`) due to optional null fields `SoHoaDonDienTu` and `DienGiai`.
  - Exposure of testing blind spots: tautological identity in `invariants.py` ($Cleaned + Pruned \equiv Original$ by algebraic identity $Pruned = Original - Cleaned$), schema checks ignoring float `NaN` surge, and test assertions hardcoding buggy numbers (`total_qty = 76403.0`).
  - Concrete code fix specifications: safe summary pruning with `.fill_null(False)`, identifying column targeting, compound check protecting lines with quantity and price > 0, pipeline step reordering, and non-tautological row retention anomaly invariants.

### 1.2 Verification Commands Executed
1. Environment and test runner check:
   - Tool: `run_command`
   - Command: `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`
   - Result: 19 tests ran in 46.093s, `OK`. Confirmed that existing tests pass but fail to catch the data loss due to hardcoded buggy assertions.
2. Current quantity parsing failure reproduction:
   - Command:
     ```powershell
     $env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'src'); from zalochallenge.ingestion import VNNormalizer; test_cases = ['3 quả', '2 lốc', '1 cục', '1 bó', '1 cây', '1 hộp 30', '1 bao 25kg', '5 xe 4m3', '2 bình', '2 cuộn']; print('\n'.join(f'{tc:12s} -> {str(VNNormalizer.parse_vn_number(tc)):10s}' for tc in test_cases))"
     ```
   - Result: All 10 cases returned `None` (exit code 0).
3. Polars 3-valued boolean logic bug reproduction:
   - Command:
     ```powershell
     $env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python.exe -c "import polars as pl; s = pl.Series(['clean_row', None, 'Cộng ngày 01/05/2025']); m = s.str.contains('(?i)cộng\\s*ngày'); df = pl.DataFrame({'col': s}); print('Without fill_null:', df.filter(~m)['col'].to_list()); print('With fill_null:', df.filter(~m.fill_null(False))['col'].to_list())"
     ```
   - Result: Without `fill_null(False)`, `[None]` was dropped; with `fill_null(False)`, `[None]` was preserved.
4. `biz_103` row loss verification:
   - Command:
     ```powershell
     $env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'src'); from zalochallenge.ingestion import WorkbookCensus; tables = WorkbookCensus.ingest_sme('data/train/train/data/biz_103'); orig = sum(t.stats.original_rows for t in tables.values()); clean = sum(t.stats.cleaned_rows for t in tables.values()); pruned = sum(t.stats.summary_rows_pruned for t in tables.values()); print(f'biz_103 Original: {orig:,} | Cleaned: {clean:,} | Pruned: {pruned:,} ({pruned/orig*100:.1f}%)')"
     ```
   - Result: `biz_103 Original: 45,611 | Cleaned: 18,210 | Pruned: 27,401 (60.1%)`.
5. Polars regex case-sensitivity verification:
   - Command:
     ```powershell
     $env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python.exe -c "import polars as pl, re; p = re.compile(r'cộng\s*ngày', re.IGNORECASE); s = pl.Series(['Cộng ngày 01/05']); print('Matches without (?i):', s.str.contains(p.pattern)[0]); print('Matches with (?i):', s.str.contains('(?i)' + p.pattern)[0])"
     ```
   - Result: `Matches without (?i): False`, `Matches with (?i): True`.

---

## 2. Logic Chain

1. **Premise 1 (R1 Quantity Loss Root Cause)**:
   Observation 1.1 and 1.2 demonstrate that `VNNormalizer._UNIT_SUFFIX_PATTERN` restricts matching to 22 units terminated by end-of-string anchor `$`. When unlisted units (`quả`, `lốc`, `cục`, `bó`, `cây`) or trailing specifications (`1 bao 25kg`, `1 hộp 30`) are encountered, unit extraction fails. The currency cleaning fallback does not strip non-currency text characters, causing `float()` to throw a `ValueError` and return `None`. In `cleaner.py`, `cast_column_types` converts these `None`s into `Float64` `NaN`s, permanently destroying transaction quantities.
2. **Premise 2 (R2 Raw Filtering False Positive Root Cause)**:
   Observation 1.1 and 1.2 demonstrate that in `DataCleaner.prune_summary_rows`, `clean_s.str.contains(...)` is evaluated across all string columns without `.fill_null(False)`. Under Polars three-valued logic, any row with a `Null` in any string column evaluates to `is_summary_mask = Null`, which when inverted via `~is_summary_mask` remains `Null`, causing `pl.DataFrame.filter` to delete the row.
3. **Premise 3 (Compounding False Positives via Inverted Pipeline Execution)**:
   Observation 1.1 shows that `DataCleaner.clean_table` executes `prune_summary_rows` (Step 2) before `apply_forward_fill` (Step 3). In spreadsheets with vertically merged invoice headers (`biz_103`, `biz_109`, `biz_121`), line items 2..N have `Null` order codes and are deleted before forward-fill can populate them, resulting in 27,401 deleted items in `biz_103` alone.
4. **Premise 4 (Empirical Quantification)**:
   Rigorous cross-checking of all 30 SMEs establishes that true summary rows across the entire dataset account for only **1,941 rows** (428 in `biz_104`, 509 in `biz_107`, 429 in `biz_110`, 575 in `biz_130`). Therefore, out of the 386,276 dropped rows documented in `08_cleaning_pipeline_verification.md`, exactly **384,335 rows (99.50%)** are false positives.
5. **Conclusion**:
   Both defects are thoroughly investigated, mathematically proven, empirically quantified, and documented in authoritative, production-grade reports under `docs/`. All necessary fix specifications and verification methods are fully defined to guide Milestone 2 (Pipeline Fix) and Milestone 3 (Validation Suite).

---

## 3. Caveats

- **Scope Boundary**: In strict accordance with Milestone 1 requirements, no production code in `src/` or `tests/` was altered during this turn. All implementation code modifications are reserved for Milestone 2.
- **Python Unicode Terminal Encoding**: On Windows PowerShell, inline python scripts printing Vietnamese diacritics must run with `$env:PYTHONIOENCODING='utf-8'` to prevent `charmap` codec errors in `cp1252`. All documentation commands have been updated to include this environment variable.

---

## 4. Conclusion

Milestone 1 is complete:
1. `docs/investigation_quantity_parsing_nan.md` delivers an authoritative, comprehensive root cause analysis of Vietnamese commercial unit parsing failures, complete with an exhaustive unit taxonomy, quantification of 19,000+ lost quantities across audited SMEs, and concrete implementation specifications.
2. `docs/audit_raw_filtering_false_positives.md` delivers an authoritative forensic audit of the 386,276 dropped rows, proving that 384,335 rows (99.50%) were false positives caused by Polars 3-valued boolean logic, pipeline step inversion, Rust regex case sensitivity, and summary keyword omissions, supported by a full 30-SME census table, case studies, and concrete code fixes.

The project is fully prepared for Milestone 2 implementation.

---

## 5. Verification Method

To independently verify this milestone's deliverables:

1. **Inspect Documentation Files**:
   - `docs/investigation_quantity_parsing_nan.md`
   - `docs/audit_raw_filtering_false_positives.md`
2. **Execute Single-Line Reproduction Commands**:
   - Quantity Parsing Failure:
     ```powershell
     $env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'src'); from zalochallenge.ingestion import VNNormalizer; test_cases = ['3 quả', '2 lốc', '1 cục', '1 bó', '1 cây', '1 hộp 30', '1 bao 25kg', '5 xe 4m3', '2 bình', '2 cuộn']; print('\n'.join(f'{tc:12s} -> {str(VNNormalizer.parse_vn_number(tc)):10s}' for tc in test_cases))"
     ```
   - Polars 3-Valued Logic Bug:
     ```powershell
     $env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python.exe -c "import polars as pl; s = pl.Series(['clean_row', None, 'Cộng ngày 01/05/2025']); m = s.str.contains('(?i)cộng\\s*ngày'); df = pl.DataFrame({'col': s}); print('Without fill_null:', df.filter(~m)['col'].to_list()); print('With fill_null:', df.filter(~m.fill_null(False))['col'].to_list())"
     ```
   - `biz_103` 27,401 Row Loss:
     ```powershell
     $env:PYTHONIOENCODING='utf-8'; .\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'src'); from zalochallenge.ingestion import WorkbookCensus; tables = WorkbookCensus.ingest_sme('data/train/train/data/biz_103'); orig = sum(t.stats.original_rows for t in tables.values()); clean = sum(t.stats.cleaned_rows for t in tables.values()); pruned = sum(t.stats.summary_rows_pruned for t in tables.values()); print(f'biz_103 Original: {orig:,} | Cleaned: {clean:,} | Pruned: {pruned:,} ({pruned/orig*100:.1f}%)')"
     ```
3. **Invalidation Conditions**:
   - The report findings would be invalidated if genuine summary rows across all 30 SMEs exceeded 1,941 rows, or if `"3 quả"` was currently parsed into a float without code changes. Both conditions have been verified as false.
