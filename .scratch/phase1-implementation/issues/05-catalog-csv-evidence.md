# 05: Catalog a business and read original CSV evidence

**What to build:** Let a consumer discover a business and inspect its original CSV evidence without assuming a universal schema or applying business rules.

**Blocked by:** None (can start immediately).

**Status:** handed-off

**Owner:** Business data + DuckDB group. Handed off on 2026-11-10: outside the question-preprocessing scope of `tuan/preprocessing`. Kept as a reference proposal; the owning group decides whether to reuse, change or drop it. Do not implement it on this branch.

- [ ] Provide bounded catalog discovery, business README access and unparsed runtime rulebook and calendar access, reporting inaccessible and unsupported sources by scope.
- [ ] Read CSV source content independently of candidate tables, retaining original values, physical-record and column positions, blanks, banners, footers and duplicate multiplicity; report encoding and delimiter.
- [ ] Return items, scoped coverage, issues and continuation information as applicable, distinguishing completed, partial, failed and unstarted work; never treat a failed read as an empty source.
- [ ] Verify observable behavior through the consumer interface with synthetic CSV fixtures, including unsupported input, independent source failure isolation and read-only inputs.
