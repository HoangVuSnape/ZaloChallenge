# 16: Measure Phase 1 resources and catalog coverage

**What to build:** Give operators evidence about Phase 1 performance, bounded progress and supported source coverage without claiming full-pipeline readiness.

**Blocked by:** 06: Read spreadsheet source evidence; 07: Read SQLite source snapshots safely; 08: Inspect structural candidates and sheet views; 10: Discover column roles and relationships; 19: Search source values for entity links; 14: Recover from cache and resource failures.

**Status:** handed-off

**Owner:** Business data + DuckDB with Integration group. Handed off on 2026-11-10: outside the question-preprocessing scope of `tuan/preprocessing`. Kept as a reference proposal; the owning group decides whether to reuse, change or drop it. Do not implement it on this branch.

- [ ] Benchmark startup, source reads, index/view work, retrieval, cache hits and misses, eviction and rebuilding across varied and resource-limited workloads; measure time, RAM, full temporary footprint, concurrency, coverage and failures.
- [ ] Record environment, versions, workload, input scale, order, repetitions and provisional limits; compare repeated runs and disclose wall-clock cutoff variability and unavailable target hardware.
- [ ] Attempt catalog loading for every train and public-test file and report unsupported and failed scopes; do not derive labels, rules or quality thresholds from public-test data.
- [ ] Do not claim that Phase 1 timing alone proves a complete offline run fits six hours; full-pipeline measurements remain conditional on its availability.
