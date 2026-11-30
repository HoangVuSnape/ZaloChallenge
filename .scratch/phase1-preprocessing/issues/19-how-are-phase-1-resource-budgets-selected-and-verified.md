# How are Phase 1 resource budgets selected and verified

Type: grilling
Status: resolved
Blocked by: 12, 15, 17, 18
Map: [map.md](../map.md)

## Question

How should the Phase 1 spec select, configure, enforce and validate preparation budgets for startup work, on-demand processing, memory, temporary storage and concurrency within the complete six-hour run? Decide the measurement protocol, fallback when limits are reached, expected progress and reproducibility checks. Account for model loading and incremental answers; avoid inventing measured limits if the implementation or target hardware is unavailable. Do not train or fit thresholds on public/private test data or collect test answers; public-test timing is for operational measurement within the official rules. HITL.

## Related decisions

Respect the graceful-degradation and on-demand contract in [What is the business-data preparation contract](15-what-is-the-business-data-preparation-contract.md), the quality checks in [How is the train-sample check for preprocessing quality built](12-how-is-the-train-sample-check-for-preprocessing-quality-buil.md), and the eventual storage and cache design in [How are Phase 1 data and caches stored and invalidated](18-how-are-phase-1-data-and-caches-stored-and-invalidated.md).

Account for the storage decision’s SQLite/WAL, Parquet, temporary and partial artifact footprint, eviction and cache-rebuild costs; measure the proposed stack and cutoff reproducibility without treating the exploratory probe as a production benchmark.

## Answer

**Storage update, 2026-11-08:** the driver selected DuckDB-first internal storage in the updated storage decision. References below to the SQLite-based internal stack are historical; measure DuckDB, its WAL and spill files, optional Parquet and all temporary artifacts under the same budget and reproducibility protocol.

Decided with the driver and confirmed as a whole on 2026-11-08. This is a specification for selecting and verifying budgets, not an implementation, benchmark result or selection of numeric limits.

### Allocation and enforcement

- The six-hour wall-clock limit belongs to the complete run, including initialization, model loading, preparation, question-time work and output. Configure separate limits for Phase 1 startup and on-demand operations, memory, temporary storage and concurrency within that shared limit. Reserve configurable time for finishing and writing answers and logs; do not assume a later-phase implementation or allocate the entire run to Phase 1. The approximately 40 seconds per question obtained by dividing six hours by 500 is not a measured Phase 1 budget.
- Track the overall deadline using a monotonic clock. Bound startup separately and give each on-demand operation a child budget no greater than the remaining time. Near the deadline stop accepting new preparation work and use the configured reserve for completion and output. Process questions in stable input order, bound costly work so later questions can make progress, and reuse compatible published cache entries. This is an orchestration requirement, not a prescribed later-phase concurrency design.
- Limit concurrent tasks and controllable memory use, including query-engine settings where supported. Account for SQLite and WAL, Parquet, temporary, partial and other artifacts in the configured `/tmp` quota, and check actual free space. Apply the storage decision's safe eviction and publication rules. A process-level configuration is not a guaranteed hard cap on total RAM when underlying libraries cannot enforce one.
- At a limit, stop at a safe boundary and return the actual operation state, examined and unexamined scope, reason, truncation and continuation information where valid. Use source access or recomputation only if resources permit. Preserve independently usable evidence and continue other work when possible; an unread scope is not empty and resource failure does not establish `unanswerable`. The consumer decides whether sufficient evidence remains or abstention is appropriate. Flush each final answer promptly and retain the required per-question logs.

### Selecting and measuring limits

- Do not invent numeric budgets or claim readiness before measurements. Develop limits on train and self-generated workloads, allowing for observed variability and headroom; record trial values as provisional. Lock the selected configuration before the corresponding evaluation. Public-test timing and resource measurements are operational checks under the official rules; do not collect test answers or fit quality thresholds on public/private test data.
- Benchmark Phase 1 independently across startup, on-demand source reads, index and view creation and retrieval, cache hits and misses, eviction and rebuild. Include small and large inputs, multi-sheet and irregular sources, resource exhaustion and partial work. Measure the selected SQLite/Parquet/DuckDB stack and its full temporary footprint; the earlier local lookup probe is exploratory, not a representative production benchmark.
- Once an answering pipeline exists, measure the complete container run from startup through final output, including model load, all preparation, reasoning, answer and log writes. A Phase 1 benchmark alone does not establish that the full run fits six hours. Use repeated runs where feasible and record hardware, environment, versions, input scale, workload, configuration, order and run count.
- Report total and startup time, operation timings and per-question time distribution, completed answers over time, peak RAM and `/tmp`, actual concurrency, cache hits/misses, evictions and limit events. Report unfinished scopes, failures and run-to-run variation alongside averages. Interpret results against the workload and measurement environment; target-hardware validation remains pending until available.

### Reproducibility

- Prefer deterministic work units and stable ordering for cutoffs, fixed configuration and compatible cache behavior. Repeat identical-input runs and compare answers, coverage, order and interrupted operations. Wall-clock deadline enforcement remains a safety boundary and may vary between runs; disclose and investigate differences rather than promise identical results across different cutoffs.
- On train, assess the resulting PA variation using the official matching rules and the organizer's reproducibility requirement of |PA(uploaded) − PA(re-run)| ≤ 0.03. Check output and coverage differences as well: matching PA alone does not prove identical processing. The final submission must also be checked in the actual offline environment when available.

The [official Docker guide](../../../docs/00_reviews/Official_competition_rules.md) defines the six-hour limit, incremental output, logs, target hardware and reproducibility requirement. [Evaluation](../../../docs/00_reviews/Official_competition_rules.md) defines scoring. Quality sampling and thresholds remain governed by [the train-sample quality decision](12-how-is-the-train-sample-check-for-preprocessing-quality-buil.md); storage and invalidation remain governed by [the storage decision](18-how-are-phase-1-data-and-caches-stored-and-invalidated.md).
