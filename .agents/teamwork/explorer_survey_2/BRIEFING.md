# BRIEFING — 2026-11-09T08:41:00Z

## Mission
Investigate raw data row filtering in ZaloChallenge codebase: how 386,276 rows (9.66%) were identified/filtered out, analyze summary/junk heuristics, identify false positives (valid products dropped), quantify risks, and recommend preservation strategies.

## 🔒 My Identity
- Archetype: explorer
- Roles: Raw Data Row Filtering Investigator
- Working directory: E:\Competitions\ZaloChallenge\.agents\teamwork\explorer_survey_2
- Original parent: 444bec59-db78-4945-b0c7-9f6888c53d79
- Milestone: milestone_survey

## 🔒 Key Constraints
- Read-only investigation — do NOT implement
- Do NOT modify production code in this milestone; write reports and proposals to working directory only
- Focus on row filtering logic, 386,276 filtered rows, false positive risk, keywords, and preservation

## Current Parent
- Conversation ID: 444bec59-db78-4945-b0c7-9f6888c53d79
- Updated: 2026-11-09T08:41:00Z

## Investigation State
- **Explored paths**:
  - `log/cleaning_reports/08_cleaning_pipeline_verification.md` & `media_1794212147012_e4824cc0.png`
  - `src/zalochallenge/ingestion/cleaner.py` (`DataCleaner.prune_summary_rows`, `DataCleaner.clean_table`, `DataCleaner.strip_empty_rows_and_columns`)
  - `src/zalochallenge/ingestion/census.py` (`WorkbookCensus`)
  - `src/zalochallenge/ingestion/header_detector.py` (`HeaderDetector`)
  - `src/zalochallenge/testing/invariants.py` (`DataQualityAuditor`)
  - `tests/test_cleaning_invariants.py`
  - All 30 SME raw datasets in `data/train/train/data/` (Excel, CSV, SQLite)
  - Public test structures in `data/public_test/public_test/data/`
- **Key findings**:
  - Out of 386,276 dropped rows (9.66%), only **1,941 rows (0.50%)** are True Summary Rows (`biz_104`: 428, `biz_107`: 509, `biz_110`: 429, `biz_130`: 575).
  - **384,335 rows (99.50%)** are CATASTROPHIC FALSE POSITIVES (valid business transactions/products dropped).
  - 4 Root Causes identified:
    1. Polars 3-valued boolean logic NULL propagation in `clean_s.str.contains(...)`: missing values in ANY string column cause row deletion.
    2. Step inversion: `prune_summary_rows` executed BEFORE `apply_forward_fill`, deleting merged Excel order items (e.g. 27,401 item rows in `biz_103`).
    3. Case-sensitivity mismatch: `re.compile(..., re.IGNORECASE)` pattern passed to Polars Rust regex without `(?i)`, matching 0 summary rows.
    4. Missing keywords: `Tổng ngày` completely absent from regex keywords.
  - Test suite failure: Invariant check `check_row_count_integrity` was a tautology, masking 384,335 dropped valid rows.
- **Unexplored areas**: None regarding row filtering logic. Complete 30-SME empirical audit finished.

## Key Decisions Made
- Reconstruct the full 30-SME table comparing original rows, currently pruned rows, true summary rows, and false positive counts.
- Design concrete code fixes for `DataCleaner.prune_summary_rows`, `DataCleaner.clean_table`, and `DataQualityAuditor`.

## Artifact Index
- `E:\Competitions\ZaloChallenge\.agents\teamwork\explorer_survey_2\handoff.md` — Final comprehensive investigation report
- `E:\Competitions\ZaloChallenge\.agents\teamwork\explorer_survey_2\progress.md` — Heartbeat log
