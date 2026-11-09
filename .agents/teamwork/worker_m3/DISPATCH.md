## 2026-11-09T09:40:31Z
You are Worker M3: Data Validation & Auditing Suite Specialist.
Your working directory is: E:\Competitions\ZaloChallenge\.agents\teamwork\worker_m3
Your identity: teamwork_worker
Authoritative Request File: E:\Competitions\ZaloChallenge\.agents\teamwork\ORIGINAL_REQUEST.md
Scope Document: E:\Competitions\ZaloChallenge\PROJECT.md

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

Context and Architecture:
- Read `ORIGINAL_REQUEST.md`, `PROJECT.md`, `TEST_INFRA.md`, and `TEST_READY.md`.
- Read Explorer 3 report `explorer_survey_3/handoff.md`.
- Read Milestone 2 completion report `worker_m2/handoff.md`.

Your Exclusive File Ownership:
- `src/zalochallenge/testing/invariants.py`
- `src/zalochallenge/testing/data_auditor.py`
- `src/zalochallenge/testing/reporting.py`
- `scripts/audit_cleaning_quality.py`
- `tests/test_data_quality_suite.py`

Key Tasks for Milestone 3 (R4 / Features F9-F13):
1. `src/zalochallenge/testing/invariants.py`:
   - Enhance with non-tautological, rigorous data quality invariants:
     - `check_zero_unexpected_nan(raw_df, cleaned_df, table_name)`: verifies zero unexpected NaNs on extractable patterns ('3 quả', '2 lốc', etc.). Flags any new NaN on extractable cells with exact row index, column, raw string.
     - `check_row_retention_anomaly(table)`: detects suspicious pruning (>5% or non-summary rows dropped).
     - `check_mass_conservation(table)`: verifies transaction item financial sum vs totals, or daily summary consistency.
2. `src/zalochallenge/testing/data_auditor.py`:
   - Implement `DataQualityAuditor`:
     - Method `audit_sme(sme_dir: Path) -> SMEReport`
     - Method `audit_all(data_dir: Path) -> MasterAuditReport`
     - Runs the suite of invariants across all tables of an SME.
3. `src/zalochallenge/testing/reporting.py`:
   - Implement dual reporting:
     - Markdown exporter: `log/data_quality_report.md`
     - JSON exporter: `log/data_quality_report.json`
4. `scripts/audit_cleaning_quality.py`:
   - Standalone CLI runner with argparse: `--sme <name>`, `--all`, `--data-dir <path>`, `--report-md <path>`, `--report-json <path>`.
5. `tests/test_data_quality_suite.py`:
   - Automated unit tests covering all invariant checks, auditor execution, and CLI options.
6. Execution & Verification:
   - Run `& .\.venv\Scripts\python.exe -m unittest tests/test_data_quality_suite.py -v`.
   - Run `& .\.venv\Scripts\python.exe scripts/audit_cleaning_quality.py --sme biz_107`.
   - Run `& .\.venv\Scripts\python.exe -m unittest discover -s tests -v`.
7. Deliver a self-contained handoff report at:
   `E:\Competitions\ZaloChallenge\.agents\teamwork\worker_m3\handoff.md`
8. Notify the orchestrator via send_message when complete.
