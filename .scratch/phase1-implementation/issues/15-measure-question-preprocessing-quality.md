# 15: Measure question preprocessing quality on reviewed train evidence

**What to build:** Evaluate preservation and the quality of question preparation and refinement on train-only and synthetic evidence.

**Blocked by:** 01: Select and record the evaluation holdout; 03: Review reference normalized questions locally; 11: Prepare reversible question variants; 12: Refine questions from source search evidence.

**Status:** ready-for-agent

**Scope:** question-preprocessing half of the former "Measure Phase 1 quality on reviewed train evidence". Quality of structural, number/date, role and entity-search interpretations is 20 (handed off).

- [ ] Run contract checks (raw text preserved, span mappings reversible, alternatives retained) separately from labeled quality evaluation.
- [ ] Use the selected six-business holdout and fixed-seed initial sample, development and targeted train cases, and separately reported synthetic fixtures; lock rules, dictionaries and thresholds on development data before held-out assessment.
- [ ] Score against reviewed reference normalized questions; record alternatives, uncertainty, unresolved denominators and independent human review of at least 20% including ambiguous and random cases; disclose if a second reviewer is unavailable.
- [ ] Report candidate recall, incorrect promotions, protected-span damage (names, numbers, codes), cost and per-business counts with appropriate uncertainty; compare against the unchanged-question baseline without claiming unavailable model or downstream results.
- [ ] If real entity search (19) is unavailable, measure refinement with fake search evidence and report that limitation explicitly.
- [ ] Treat verified contract violations as blockers for affected scope; if held-out findings guide changes, record contamination and reserve a fresh unseen set or report the limitation.
