# What is the business-data preparation contract

Type: grilling
Status: resolved
Blocked by: 01, 02
Map: [map.md](../map.md)

## Question

What must Phase 1 provide for heterogeneous, previously unseen business files before question-time reasoning? Decide the boundary between loading raw source data, optional structural or typed interpretations, and later question-dependent reasoning; what source information and provenance remain accessible; how uncertainty and alternative interpretations are exposed; and the interface consumed by entity linking and later phases. Consider multiple tables in a sheet, irregular files and read failures without assuming every source maps perfectly to a single relational table. Which parts are materialized or queried on demand, and how are time and memory limits handled? HITL.

## Answer

Decided with the driver and confirmed as a whole on 2026-11-08.

### Scope and source access

- Phase 1 provides a business data catalog, access to original business files and their README, and optional structural or typed interpretations. An XLSX sheet, CSV or SQLite table is a source unit, not a guarantee of exactly one logical business table: zero, one or multiple candidate tables may be proposed. No universal business schema, successful cleaning, mandatory sheet merge or exhaustive index is assumed.
- Keep `/data` read-only and retain access to original content, including banners, headers, footers, blank cells, duplicates and content outside proposed tables. Source rows, columns and original values can be read incrementally independently of guessed table boundaries or column roles. Where a reader cannot expose source information, report the limitation and retain access to the original file rather than claiming a complete representation. No physical copy per cell is required.
- Phase 1 may expose structural interpretations as candidates, but later phases apply question-dependent reasoning and business rules using the split's runtime rulebook. Do not silently prefilter records by a question's as-of date or apply revenue, cancellation, return or unit-conversion semantics during preparation.

### Consumer capabilities and provenance

- Consumers can inspect discovered files and README accessibility, source units, candidate tables, available source and derived data, interpretation evidence and coverage; read source or interpreted data in parts; and enumerate original values relevant to entity linking without requiring a guessed role. Search or retrieval reports its scope and completeness. The contract does not force irregular sources into a single SQL table, prescribe an entity-matching algorithm, or claim that scanning a scope proves every semantic match was found.
- Consumers explicitly choose source data or an interpretation. A preferred interpretation must expose its status, evidence and available alternatives; an unresolved interpretation remains unknown rather than becoming a fact. A numeric confidence score is not mandatory without a way to evaluate it. Do not silently turn a failed parse into zero or treat the first alternative as certain.
- Use references stable for the same inputs and configuration. Provide the business-relative source path, sheet or SQLite table name and row/column position or record identifier where available. Distinguish duplicate column names by position, preserve duplicate-row multiplicity, and allow derived values to reference multiple source locations. When unique attribution is not possible, expose that limitation; do not invent a key.

### Coverage and failure

- Track not started, completed within a declared scope, partial and failed states for relevant operations and source scopes, with reasons where known. Listing a file's sheets is distinct from reading their cells, and a completed read does not certify a semantic interpretation. A region that was not examined is not known to be empty.
- Isolate failures and report their extent so later phases may still use independent evidence. A failed, unsupported or unprocessed source is not by itself proof that data is absent and must not be used alone to conclude `unanswerable`. If the remaining evidence does not support a reliable answer, the agent can `abstain`.

### Startup, on-demand work and limits

- Replace the charting assumption of completing all preprocessing for each business at container start. At startup, attempt lightweight catalog initialization for each business, recording discovered files, README accessibility and any incomplete discovery; read the split's rulebook during the run. Full scans, derived tables and indexes may be created on demand. Reuse compatible results in `/tmp`, never stale results for different inputs or relevant configuration. Exact layouts and invalidation mechanisms remain open.
- Process large inputs in bounded parts; configure limits for memory, concurrency and preparation work, track the overall deadline, report unfinished work and continue with other answerable questions where possible. Model load, preparation and question-time work all count toward the six-hour limit. Write each final answer promptly and keep the required per-question logs.
- Determine concrete budgets from later measurement, not from unsupported guesses. Verify reproducibility, including the effect of wall-clock cutoffs. The physical interface, storage, cache policy and resource-measurement decisions are tracked separately.

### Evidence and limits

The official [Data](../../../docs/00_reviews/Official_competition_rules.md), [Evaluation](../../../docs/00_reviews/Official_competition_rules.md) and [Docker guide](../../../docs/00_reviews/Official_competition_rules.md) establish the split-specific rulebook, scoring, I/O and runtime constraints. The [raw table profile](../../../docs/02_data_normalization/00_raw_table_profile.md) describes 502 train/public source units, varied sheets and ambiguous value formats; its header/footer detections are candidate heuristics, not validated parsing. A small train-file inspection found a banner, a blank row and a third-row header, as well as grouped rows with blank source cells. Multiple tables in one sheet and unsupported files are cases the contract must handle, not claims that the profile established their prevalence.

The prior glossary definition that assumed a real header, merged sheets and typed columns was too strong; [CONTEXT.md](../../../CONTEXT.md) now describes optional and uncertain interpretations. The header/sheet, number/date, column-role, entity-linking and evaluation tickets retain their detailed decisions. Further questions on lookup tables, the concrete consumer interface, storage and caching, and resource budgets are separate open tickets.

## Comments

### Round 1 — 2026-11-08

Agreed with the driver during the discussion:

- Phase 1 provides a catalog of source units and optional structural interpretations, not a mandatory universal schema or a guarantee of a completely cleaned table. A unit can have zero, one or multiple candidate tables; uncertain interpretations remain visible. Question-dependent reasoning and applying business rules remain in later phases, using the split's runtime rulebook.
- Keep the original files and README accessible. Derived data must be traceable to its source, source location where identifiable, original value, transformations and uncertainty. Physical copies of every cell are not required.
- Distinguish read failures and unprocessed data from information that is actually absent. Isolate failures and expose their scope; a later consumer may answer if sufficient independent evidence is available. A read failure alone does not establish `unanswerable`; abstain when there is insufficient reliable evidence for an answer.

### Round 2 — 2026-11-08

Agreed with the driver during the discussion:

- The consumer contract exposes a business data catalog; access to the README, source units and optional interpreted data in parts with provenance; and original values usable by entity linking, with the coverage of the retrieval disclosed. It does not force all sources into a SQL table or decide entity matching and ranking.
- Interpretations expose their status, evidence, available alternatives and unknowns alongside the original. A numeric confidence score is not mandatory without a way to evaluate it. Header, date, number and column-role details remain for their respective tickets.
- Revise the charting assumption that preprocessing must run to completion for each business at container start: initialize a lightweight catalog, allow expensive reading, interpretations and indexes on demand, and reuse results in `/tmp`. Process in parts, bound resource use, expose incomplete work and write completed answers promptly. Concrete limits require measurement and remain to be decided later.

### Round 3 — 2026-11-08

Agreed with the driver during the discussion:

- Track not started, completed within a declared scope, partial and failed states for individual scopes and operations, including reasons where known. Enumeration, content reading and semantic interpretation are distinct; completion of one does not imply completion or correctness of the others. An unexamined region is not known to be empty.
- Allow incremental access to source rows, columns, original values and locations independently of table or column-role guesses, including material outside candidate tables, blank cells and duplicate rows. Disclose unsupported portions; keep the original file accessible. Transformations in optional derived views remain traceable.
- At initialization inventory discovered files and README accessibility, expose unexamined portions, and read the split's runtime rulebook. Large content scans, interpreted tables and indexes may be deferred. Use `/tmp` for caches and reuse them only while compatible with the source and current configuration; physical layout and invalidation mechanisms remain open.
- Process in bounded parts with configured limits on memory, concurrency and preparation work. Monitor the overall time limit, expose incomplete work on stopping, and continue with other answerable questions where possible. Choose concrete budgets from later measurements; verify reproducibility, especially when wall-clock cutoffs affect which work completes.

### Round 4 — 2026-11-08

Agreed with the driver during the discussion:

- Source units and candidate tables have references stable for the same inputs and configuration. Track business-relative source paths, sheet or SQLite table names, and row/column positions or record identifiers where available. Distinguish duplicate column names by position and preserve the multiplicity of duplicate rows. A derived value can point to multiple sources; disclose where a unique source location cannot be established.
- A consumer chooses source data or an interpretation explicitly. A preferred interpretation is allowed only with its status, supporting evidence and available alternatives exposed; never silently convert a parse failure to zero or treat the first candidate as certain. Consumers can inspect the source before applying the question and runtime rulebook.
