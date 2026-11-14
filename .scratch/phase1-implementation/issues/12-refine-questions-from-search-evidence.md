# 12: Refine questions from source search evidence

**What to build:** Let a consumer refine a prepared question using source search evidence it is handed, promoting a repair only when completed coverage and validated rules justify it.

**Blocked by:** 11: Prepare reversible question variants; 18: Agree the search-evidence contract with the data and integration groups.

**Status:** ready-for-agent

**Scope:** question-preprocessing half of the former "Find entity links and refine questions". Searching business data for candidate values is 19 (handed off). `refine_question` receives search evidence as `contracts` types and never imports `business_data`, `storage` or `linking`.

- [ ] Accept search evidence for question spans through the agreed contract type, keeping question spans, original values, leading-zero codes and retrieval evidence attached to each alternative.
- [ ] Promote a repair only for a qualified versioned rule after a completed scoped search with no significant source, number or code conflict; partial, failed and unstarted searches cannot promote.
- [ ] Keep unpromoted alternatives and conflicts visible; do not equate an empty completed search with unanswerability or semantic recall.
- [ ] Verify consumer behavior with fake search evidence built in tests (no real business-data reader): identical values in distinct locations, ambiguous names, leading zeros, and truncated or failed searches.

## Comments

- 2026-11-14: hoãn đến sau 16/11. Bản MVP cho bản nộp (từ điển viết tắt + LLM viết lại có guard) được lập lại trong [map luồng chuẩn hoá câu hỏi](../../question-flow/map.md); ticket này giữ nguyên làm bản đầy đủ theo spec Phase 1.
