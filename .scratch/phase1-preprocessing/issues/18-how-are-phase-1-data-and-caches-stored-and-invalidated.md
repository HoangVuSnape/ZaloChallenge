# How are Phase 1 data and caches stored and invalidated

Type: grilling
Status: resolved
Blocked by: 15, 16, 17
Map: [map.md](../map.md)

## Question

Which physical representations, layout and cache lifecycle should implement the Phase 1 business-data and question-preparation interfaces? Decide how source identities, derived data and indexes are stored or reused, how changes in inputs and relevant configuration invalidate cached results, and how partial results, failures and bounded temporary storage are handled. Preserve the original read-only `/data`, use `/tmp` for temporary writes, and do not assume every source is a relational table. HITL.

## Related decisions

Implement the boundaries in [What is the business-data preparation contract](15-what-is-the-business-data-preparation-contract.md) and the interface settled by [What is the concrete Phase 1 consumer interface](17-what-is-the-concrete-phase-1-consumer-interface.md). Specific performance budgets are decided separately.


## Answer

**Superseding decision, confirmed by the driver on 2026-11-08:** use DuckDB for the internal catalog, state, lookup indexes and suitable derived tables, with optional Parquet. SQLite is an input format only. A single process owns read-write DuckDB; preserve source evidence, bounded work, invalidation, publication recovery and failure handling. Measure DuckDB lookup, ingest, concurrency and full workload rather than assume performance. Account for DuckDB database, WAL and spill files. See the [updated specification](../../../docs/02_data_normalization/01_phase_1_preprocessing_spec.md). The original SQLite-based division below is historical and superseded wherever it conflicts.

Decided with the driver and confirmed as a whole on 2026-11-08. This is a Phase 1 spec decision, not an implementation or a claim that an end-to-end benchmark has selected an optimal stack.

### Default representation and lifetime

- Use a run-specific directory under `/tmp`; reuse compatible results across questions within that run, without depending on persistence between runs. `/data` remains read-only and the original files remain accessible. Cache loss requires recomputation, not loss of source evidence.
- Use SQLite for catalog, source references, operation states, coverage, issues, artifact manifests and exact source-value lookup indexes. Use optional, scoped Parquet artifacts for table-shaped derived data, and DuckDB to query suitable derived tables and Parquet, including explicitly selected structural joins. These are physical defaults behind the logical interface, not a requirement that all sources become relational tables or that all content be materialized. Keep evidence and structures that do not fit a table in SQLite or a suitable structured artifact; disclose representation limitations and retain source access.
- Build artifacts and indexes incrementally and on demand; do not require a complete startup index or physical copy of every cell. Search keys retain original values and source occurrences or scopes. Index coverage and search coverage remain distinct. Question representations and entity-search results may be cached per compatible request; they are reproducible derived data, not final answers or certainty. More specialized retrieval structures require evaluation.
- A single component coordinates SQLite metadata writes. Preparation tasks may run in parallel within configured limits, write separate temporary artifacts, and hand them to the coordinator for publication. This does not assume any later phase or mandate a multi-process architecture.

### Identity and invalidation

- Identify a source by its business-relative path and a content fingerprint, with source-unit and row/column or record location where available. Compute hashes incrementally and on demand; path, size or modification time alone cannot establish compatibility. Do not reuse a cache until its required dependencies have been verified. Preserve attribution limitations and duplicate multiplicity.
- Each artifact records its actual input fingerprints, relevant configuration and implementation/reader versions, transformations and dependencies on other artifacts. Include model or dictionary revisions and relevant settings when used. An input, dependency or relevant configuration change invalidates its dependent artifacts and cursors, not unrelated ones. If dependencies or compatibility cannot be established, treat the entry as incompatible.
- Include question content, as-of date, rulebook or calendar fingerprints only where the operation depends on them; changing a dictionary invalidates dependent question and search results, not unrelated source artifacts. This does not remove the requirement to read the split's rulebook at runtime. Cursors are valid only for compatible inputs and configuration; invalid or evicted state is reported, never silently restarted or marked complete.

### Publication, failure and limits

- Write artifacts in temporary locations, validate completion, then publish them with metadata. A filesystem artifact and SQLite transaction are not one atomic transaction: the implementation must reconcile interruptions and orphaned files so consumers never mistake an incomplete artifact for a completed one. Partial results are usable only when explicitly marked partial with scope and a valid checkpoint; resume only after compatibility is verified, otherwise discard the partial work and recompute within budget.
- Report corrupt cache, read/write failures and exhausted temporary storage by affected scope. Fall back to source reading or recomputation if resources permit; otherwise return partial or failed status while allowing independent work to continue. Failures do not imply an empty source or `unanswerable`.
- Enforce a configurable temporary-storage limit accounting for SQLite and WAL, temporary and partial files, and artifacts. Evict reproducible artifacts not pinned by active operations using least-recently-used order with a stable tie-break; do not remove in-use artifacts. Update metadata and invalidate affected cursors. If sufficient space cannot be freed, report the resource limit. Concrete limits and operational measurement belong to [How are Phase 1 resource budgets selected and verified](19-how-are-phase-1-resource-budgets-selected-and-verified.md).
- Verify dependency changes and scoped reuse, stale cursors, interruption during publication, corruption, storage exhaustion, eviction, and repeatability for identical input/configuration. Measure the impact of wall-clock cutoff on reproducibility; do not promise identical outcomes under different cutoffs. Runtime, memory, storage and full workload benchmarking remain for the resource-budget decision.

### Evidence and limits

SQLite's [WAL documentation](https://www.sqlite.org/wal.html) describes concurrent readers with one writer; [DuckDB concurrency documentation](https://duckdb.org/docs/1.4/connect/concurrency) states that automatic multi-process writes are not supported. DuckDB can [query Parquet directly](https://duckdb.org/docs/1.4/guides/file_formats/query_parquet). A local exploratory probe on 56,501 values from one train CSV column measured median seven warm exact lookups of 0.020 ms in SQLite and 0.290 ms in DuckDB, and length-filter scans of 0.865 ms and 0.482 ms respectively. This is one machine, column and synthetic access pattern, not an end-to-end or representative benchmark; Python row-wise loading was not a fair ingest comparison. The default division of responsibilities is a design choice, subject to appropriate measurement, not proof of overall superiority.
