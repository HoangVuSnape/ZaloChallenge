# 13: Continue bounded work and reuse compatible artifacts

**What to build:** Let a consumer inspect and continue bounded operations and reuse compatible source and question evidence within a run.

**Blocked by:** 05: Catalog a business and read original CSV evidence; 19: Search source values for entity links.

**Status:** handed-off

**Owner:** Business data + DuckDB (storage) with Integration group. Handed off on 2026-11-10: outside the question-preprocessing scope of `tuan/preprocessing`. Kept as a reference proposal; the owning group decides whether to reuse, change or drop it. Do not implement it on this branch.

- [ ] Expose operation lifecycle, scoped coverage, stable result pagination and continuation; a new scope or method starts a new operation and invalid or evicted cursors report `invalid_cursor`.
- [ ] Keep run-scoped state and suitable artifacts in DuckDB with one coordinating writer; retain source access and build indexes incrementally on demand.
- [ ] Fingerprint actual dependencies, reader/configuration/dictionary versions and relevant source files; hash each source at most once per run and invalidate only affected artifacts and cursors.
- [ ] Verify consumer-visible continuation, cache hits, scoped invalidation, stable references and failure isolation using synthetic inputs; source and question artifacts must not be invalidated by unrelated changes.
