# 18: Agree the search-evidence contract with the data and integration groups

**What to build:** A small shared type in `contracts/` describing the source search evidence that `refine_question` consumes, agreed with the groups that will produce it, so question refinement can be built and tested against fakes without waiting for business-data code.

**Blocked by:** None (can start immediately).

**Status:** ready-for-human

- [ ] Draft the contract from spec §3.0 and §3.8: per question span, the candidate original values with source references, the retrieval method and transformation, and coverage state (completed, partial, failed, unstarted) with truncation.
- [ ] Review the draft with the Business data + DuckDB and Integration groups; record who agreed and any changes they requested in this ticket.
- [ ] Add the agreed type to `src/datamate/contracts/` with tests; keep `tests/test_import_boundaries.py` passing (`question_preprocessing` imports only `contracts` and `values`).
- [ ] Provide a test helper that builds fake search evidence for 12 and 15.

## Comments

- 2026-11-14: hoãn đến sau 16/11. Bản MVP cho bản nộp (từ điển viết tắt + LLM viết lại có guard) được lập lại trong [map luồng chuẩn hoá câu hỏi](../../question-flow/map.md); ticket này giữ nguyên làm bản đầy đủ theo spec Phase 1.
