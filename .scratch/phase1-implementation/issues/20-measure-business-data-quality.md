# 20: Measure business-data and entity-search quality on reviewed train evidence

**What to build:** Evaluate consumer-facing preservation and the quality of structural, number/date, role, relationship and entity-search interpretations on train-only and synthetic evidence.

**Blocked by:** 01: Select and record the evaluation holdout; 08: Inspect structural candidates and sheet views; 09: Interpret numbers and dates without losing ambiguity; 10: Discover column roles and relationships; 19: Search source values for entity links; 14: Recover from cache and resource failures.

**Status:** handed-off

**Owner:** Business data + DuckDB with Integration. Handed off on 2026-11-10: split from the former ticket 15; outside the question-preprocessing scope of `tuan/preprocessing`. Kept as a reference proposal; the owning group decides whether to reuse, change or drop it. Do not implement it on this branch.

- [ ] Run contract checks separately from labeled quality evaluation, including question-level access to at least one identified sufficient evidence set under declared scope and budget.
- [ ] Use the selected six-business holdout and fixed-seed initial sample, development and targeted train cases, and separately reported synthetic fixtures; lock rules and thresholds on development data before held-out assessment.
- [ ] Record source-grounded labels, alternatives, uncertainty, unresolved denominators and independent human review of at least 20% including ambiguous and random cases; disclose if a second reviewer is unavailable.
- [ ] Report candidate recall, incorrect preferences, preservation, entity retrieval, coverage, cost, per-business counts and appropriate uncertainty; compare unchanged and available rule/source baselines without claiming unavailable model or downstream results.
- [ ] Treat verified contract violations as blockers for affected scope; if held-out findings guide changes, record contamination and reserve a fresh unseen set or report the limitation.
