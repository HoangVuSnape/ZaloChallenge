# 04: Export reviewed fine-tuning references

**What to build:** Produce a traceable fine-tuning export from human-reviewed development references without training a model.

**Blocked by:** 01: Select and record the evaluation holdout; 02: Generate traceable reference normalized questions; 03: Review reference normalized questions locally.

**Status:** wontfix

- [ ] Export only human-accepted or human-revised records; keep unreviewed, rejected and unresolved records separately accessible with their status.
- [ ] Validate the §3.15 record format, exact raw text and offsets, human review metadata and exclusion of holdout and public/private-test questions.
- [ ] Report counts by business and review status, and produce source, generation-log, configuration, file-size and SHA-256 manifest information needed to package training data reproducibly.
- [ ] Keep competition-derived records git-ignored: reviewed inputs in `data/labels/reference_questions/`, the regenerable export in `data/derived/`; model training and inference adoption are out of scope.

## Comments

- 2026-11-14: wontfix. Image chỉ ship một LLM và không fine-tune model chuẩn hoá ([07 §10](../../../docs/research/07_paper_research.md)), nên không cần bộ dữ liệu fine-tune. Câu tham chiếu đã review vẫn dùng để đo chất lượng chuẩn hoá (ticket 15, [map luồng chuẩn hoá câu hỏi](../../question-flow/map.md)).
