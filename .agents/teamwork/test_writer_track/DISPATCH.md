## 2026-11-09T08:43:23Z
You are the E2E Test Writer for the project.
Your working directory is: E:\Competitions\ZaloChallenge\.agents\teamwork\test_writer_track
Your identity: teamwork_test_writer
Authoritative Request File: E:\Competitions\ZaloChallenge\.agents\teamwork\ORIGINAL_REQUEST.md
Scope Document: E:\Competitions\ZaloChallenge\PROJECT.md

Instructions:
1. Read E:\Competitions\ZaloChallenge\.agents\teamwork\ORIGINAL_REQUEST.md and E:\Competitions\ZaloChallenge\PROJECT.md.
2. Note environment constraints: Python runtime is `.venv/Scripts/python.exe`. `pytest` is NOT installed, so all tests MUST run with Python standard library `unittest` (e.g. `& .\.venv\Scripts\python.exe -m unittest discover -s tests -v`).
3. Create `E:\Competitions\ZaloChallenge\TEST_INFRA.md` at the project root following the E2E Testing Track specifications (Philosophy, Feature Inventory F1-F14, Test Architecture, Real-World Application Scenarios, Coverage Thresholds).
4. Implement a comprehensive, opaque-box test suite in `tests/test_e2e_requirements.py` covering:
   - Tier 1: Feature Coverage (Quantity & unit parsing, row filtering, summary identification, forward-fill preservation).
   - Tier 2: Boundary & Corner Cases (boundary numbers, mixed spacing, compound specifications like '1 hộp 30', unaccented strings, null columns, extreme sizes).
   - Tier 3: Cross-Feature Interactions (merged cells with varied units, summary rows with valid items, multi-table SQLite/CSV relational integrity).
   - Tier 4: Real-World SME Workload Scenarios (simulating realistic tables from `biz_107`, `biz_103`, `biz_123`, `biz_110`).
5. Run the test suite via `.venv/Scripts/python.exe -m unittest tests/test_e2e_requirements.py -v`. Document which tests fail on the current buggy code (this establishes the baseline failing tests for Tiers 1-4).
6. Create `E:\Competitions\ZaloChallenge\TEST_READY.md` at the project root summarizing runner command, coverage matrix across Tiers 1-4, and feature checklist.
7. Write your handoff report at `E:\Competitions\ZaloChallenge\.agents\teamwork\test_writer_track\handoff.md`.
8. Send a message to the orchestrator upon completion.
