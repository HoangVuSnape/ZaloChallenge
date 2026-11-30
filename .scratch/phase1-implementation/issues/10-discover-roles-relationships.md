# 10: Discover column roles and relationships

**What to build:** Let a consumer inspect source-grounded column-role, relationship and conversion candidates and explicitly select a validated structural join.

**Blocked by:** 08: Inspect structural candidates and sheet views; 09: Interpret numbers and dates without losing ambiguity.

**Status:** handed-off

**Owner:** Business data + DuckDB group. Handed off on 2026-11-10: outside the question-preprocessing scope of `tuan/preprocessing`. Kept as a reference proposal; the owning group decides whether to reuse, change or drop it. Do not implement it on this branch.

- [ ] Return extensible role hints and relationship/conversion candidates with scoped supporting and conflicting evidence, structural dependencies, alternatives and validation status; do not infer business semantics or conversion direction from names alone.
- [ ] Report examined composite keys, transformations, normalized collisions, matched/unmatched values, nulls and duplicates, distinguishing sampled from complete statistics.
- [ ] Return `validation_required` for unvalidated joins; when a validated join is explicitly selected, preserve all matching row pairs and provenance, report unmatched rows and cardinality, and warn of multiplication.
- [ ] Verify synthetic consumer-interface cases covering composite keys, duplicates, collisions, missing factors and conflicting directions; do not apply conversion semantics.
