# 02: Generate traceable reference normalized questions

**What to build:** Generate train reference normalized questions with a Python LangChain pipeline using OpenRouter free models, preserving uncertainty and provenance.

**Blocked by:** None (the holdout manifest is retired; the generator processes all train questions).

**Status:** ready-for-agent

- [ ] Generate only from train questions; reject every public-test or private-test question before generation.
- [ ] Produce UTF-8 JSONL records conforming to canonical spec §3.15, with exact raw text, proposed text or null, alternatives, valid zero-based end-exclusive code-point offsets and `unreviewed` status.
- [ ] Preserve meaning, names, codes and numbers unless source evidence supports a reading; do not resolve relative time, apply business rules or invent information.
- [ ] Store records and per-run pipeline/model, date, settings, exact instructions and raw responses under git-ignored `data/derived/reference_questions/`; do not use the hosted pipeline at inference.
