# 08: Inspect structural candidates and sheet views

**What to build:** Let a consumer inspect candidate table structures and explicit sheet views while retaining independent access to all original evidence.

**Blocked by:** 06: Read spreadsheet source evidence.

**Status:** handed-off

**Owner:** Business data + DuckDB group. Handed off on 2026-11-10: outside the question-preprocessing scope of `tuan/preprocessing`. Kept as a reference proposal; the owning group decides whether to reuse, change or drop it. Do not implement it on this branch.

- [ ] Propose zero, one or multiple regions, multi-row or repeated headers, row roles and sheet relationships with scoped evidence, alternatives and source positions; preserve duplicate headers and row multiplicity.
- [ ] Offer candidate combined views with row provenance and mappings; distinguish absent columns from empty cells and expose ambiguous mappings, schema drift and unexamined scope.
- [ ] Default to no preferred interpretation; expose a validation reference only for qualified rules and return `validation_required` for unvalidated exclusion views. Do not silently fill blanks, exclude rows or deduplicate.
- [ ] Verify synthetic irregular XLSX and CSV cases through the consumer interface, including multiple tables, banners, group totals, repeated headers and conflicting sheet mappings.
