# 14: Recover from cache and resource failures

**What to build:** Keep bounded preparation safe and interpretable when publication is interrupted, cache data is corrupt or resource limits are reached.

**Blocked by:** 13: Continue bounded work and reuse compatible artifacts.

**Status:** handed-off

**Owner:** Business data + DuckDB (storage) with Integration group. Handed off on 2026-11-10: outside the question-preprocessing scope of `tuan/preprocessing`. Kept as a reference proposal; the owning group decides whether to reuse, change or drop it. Do not implement it on this branch.

- [ ] Publish validated artifacts recoverably, reconcile interruptions and orphans, and resume explicitly partial work only after compatibility checks; report corruption and fall back to source or recomputation when feasible.
- [ ] Account for DuckDB, WAL, spills, temporary files and artifacts under a configurable storage limit; evict unpinned reproducible artifacts by stable logical LRU and invalidate affected cursors.
- [ ] Enforce configured startup, operation, memory and concurrency limits and a monotonic overall deadline with output reserve; stop at safe boundaries and report actual scoped coverage and valid continuation.
- [ ] Verify interruption, corruption, exhaustion, deterministic eviction, safe deadline behavior and continued progress on independent work through the consumer interface; use lower-level tests only when necessary.
