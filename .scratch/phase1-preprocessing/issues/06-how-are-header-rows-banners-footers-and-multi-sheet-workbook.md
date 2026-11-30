# How are header rows, banners, footers and multi-sheet workbooks handled

Type: grilling
Status: resolved
Blocked by: 01, 15
Map: [map.md](../map.md)

## Question

Given the profiling report and the business-data contract, how should generic detection propose headers, banners, footer/total rows and compatible sheets? Specify how source rows and provenance stay accessible, how candidates and uncertainty are exposed, and when any derived view may exclude rows or combine sheets. How are schema drift, multiple tables per sheet, duplicate headers and uncertain detection handled? Revisit earlier provisional suggestions; none is a finalized decision. HITL.

## Related decision

Respect the original-source access, interpretation, coverage and provenance guarantees in [What is the business-data preparation contract](15-what-is-the-business-data-preparation-contract.md).

## Answer

Decided with the driver and confirmed as a whole on 2026-11-08. These are structural interpretations, not business-rule application or a guarantee of semantic correctness.

### Regions, headers and source access

- Discover zero, one or multiple candidate table regions per source unit. Use generic, reproducible signals such as occupied-cell patterns, repeated row structure, header-like text, spreadsheet formatting and merged-cell geometry. A blank row or merged cell alone does not establish a boundary. Expose candidate boundaries, header rows, locations, supporting evidence, examined scope, uncertainty and alternatives; leave the result unknown when evidence is insufficient.
- Support single- and multi-row headers and candidate repeated headers. Derive optional readable labels with links to their original header cells. Give duplicate column names distinct technical identifiers and retain source positions and order. When no header is sufficiently supported, allow source access through position-based technical names without asserting business meaning.
- Keep all source rows and cells, including material outside candidates, independently accessible. Do not silently fill blank data cells from preceding rows or merged-cell layout. Where an additional fill interpretation is proposed, expose its evidence and provenance separately. Preserve duplicate-row multiplicity.
- Discover hidden sheets and rows and expose their status; do not silently exclude them because they are hidden. For formula cells, expose formula and cached value when available from the reader, and disclose missing or unsupported information instead of inventing a result.

### Banners, totals and repeated headers

- Propose banner, footer, group-total and repeated-header row roles with evidence and source positions. A keyword or arithmetic agreement alone is not enough to establish a total. Supporting evidence can include a clear label, row structure, position, group boundary and, when available, arithmetic agreement. Ambiguous rows remain visible and flagged.
- Preserve every source row. An optional interpreted view may exclude proposed non-data rows only through rules supported by train or self-generated validation; list the exclusions, their source locations, evidence and reasons. Until such support exists, expose candidates without selecting the exclusion view as preferred. Consumers can inspect source data and alternatives.

### Combining sheets and schema drift

- Propose sheet relationships using available structural and contextual evidence. Matching normalized headers or period-like sheet names alone is not sufficient to establish that sheets should be combined. Keep each source sheet accessible and retain the source of every row in any combined view.
- A mapped view requires unambiguous correspondence for mapped columns. Expose extra columns when supported and distinguish a column absent from a source sheet from an empty cell in an existing source column. Normalized-name collisions, ambiguous mappings and semantic or type conflicts must not lead to an arbitrary mapping or a lossy coercion; keep sources separate or expose unresolved alternatives.
- Never automatically deduplicate rows. Disclose overlapping or unknown periods without assuming that an overlap proves duplication or that distinct periods prove compatibility. A view must identify the sheets and regions it covers and any source scope it did not examine or failed to read.

### Optional model assistance and evaluation

- Generic rule-based detection need not be the only source of candidates. A suitable locally available model may propose structural interpretations on demand when the layout is ambiguous or a question warrants reconsideration. Give it source-grounded evidence, including locations, relevant structural context and README content when available. It may request additional source regions within resource limits; disclose sampling and coverage. Model use is optional, not mandatory for every file or question.
- Validate proposed source references, regions, mappings and exclusions against the source using deterministic checks. Such checks establish structural validity only; they do not prove semantic correctness. Keep rejected, uncertain or alternative interpretations and source access available as appropriate. Never silently treat a model assertion as verified data.
- Prefer evaluating reuse of the main inference model when suitable, rather than assuming a separate model. No model is selected here. All inference must be offline, fit the total 15B parameter cap across models, respect the six-hour budget and remain reproducible. Do not hard-code file/business-specific fixes or branch on business identifiers.
- Specify train/self-generated evaluation comparing rule-only, model-assisted and source-on-demand baselines, using held-out businesses where feasible. Measure source and value preservation, region/header and row-role errors, wrong exclusions and merges, provenance/coverage, answer quality including abstentions, and time. The quality-evaluation ticket owns sampling and thresholds. Until adequate evidence supports a choice, model assistance is optional and not a default.
- Design the comparison in Phase 1 without blocking the spec on an unavailable main model or end-to-end pipeline. Perform structural measurements when feasible and end-to-end quality/runtime measurements when a runnable pipeline exists. Track the experiment separately; its completion is not a prerequisite for assembling the Phase 1 spec.

### Evidence and boundaries

The [raw table profile](../../../docs/02_data_normalization/00_raw_table_profile.md) found heterogeneous sheets and candidate totals; its header and footer heuristics are not validated structural labels. [SpreadsheetLLM](https://arxiv.org/abs/2407.09025) motivates source-aware structural encoding, but its benchmark does not establish performance on DataMate or on an unspecified local model. Exact numeric gates and model selection are not decided here. The source access, coverage and failure guarantees in [What is the business-data preparation contract](15-what-is-the-business-data-preparation-contract.md) remain binding.

## Comments

### Round 1 — 2026-11-08

Agreed with the driver:

- Propose candidate table regions and headers with source locations and evidence; retain multiple alternatives or mark them unknown when unclear. Source cells remain independently readable, including outside candidate regions. A source unit may contain multiple tables.
- Treat banners and total/footer rows as candidate row roles. Retain source rows; an optional derived view may exclude rows only with sufficiently strong evidence and must disclose the excluded rows and reasons. Ambiguous rows remain exposed for downstream examination. Specific evidence rules remain to be decided.
- Propose possible relationships among sheets and permit optional combined views with supporting evidence. Preserve separate sheets and row provenance. Identical headers or period-like sheet names alone do not prove they should be combined. Schema drift and merge conditions remain to be decided.

### Round 2 — 2026-11-08

Agreed with the driver:

- Use combined signals from occupied cells, repeated row structure, header text and merged-cell layout to propose table regions and one or more header rows. Neither a blank row nor a merged cell alone establishes a boundary. When a reliable header is unavailable, technical column names tied to source positions enable access without asserting a business meaning. Preserve links to original cells for multi-level and duplicate headers.
- A row can be proposed as a group total using mutually supporting label, position or group-boundary, and row-structure evidence. Arithmetic agreement may add evidence but is not sufficient by itself; a keyword alone is insufficient. Ambiguous rows remain visible and flagged.
- When sheets have evidence of representing the same kind of table but differ in columns, a combined-view candidate may represent additional columns, distinguishing a source column absent from a sheet from an empty cell in an existing column. If column mapping is unreliable, keep sheets separate or expose unresolved alternatives. Preserve duplicate-row multiplicity.
- Prefer an interpretation only where rules and evidence have been checked on train or self-generated data. Otherwise leave it unresolved; do not invent confidence scores. A preferred view still exposes examined scope, modifications and alternatives, and does not assert correctness.

### Round 3 — 2026-11-08

Agreed with the driver:

- For multi-level or merged headers, proposed readable column names must retain their source header-cell positions. Duplicate names receive distinct technical names and preserve source order. Do not silently forward-fill blank data cells from preceding values or merged-cell layout; any such interpretation needs separate evidence and provenance.
- A mapped combined-view candidate requires unambiguous correspondence for each mapped column. On normalized-name collisions, conflicting meanings or types, do not silently pick a match or perform a lossy conversion; retain separate sheets or expose unresolved alternatives. Preserve row provenance and disclose overlapping or unidentified periods. Duplicate rows are not automatically removed.
- Without sufficient validation, the system may expose exclusion or merge candidates for inspection but must not select them as preferred views. Use train or self-generated data to validate rules; the quality-evaluation ticket determines precise metrics and acceptance thresholds.

### Round 4 — 2026-11-08

Agreed with the driver:

- Identify repeated headers as row-role candidates. Do not automatically classify them as transactions or delete them; only a validated interpretation may exclude them from an optional view, with excluded locations disclosed.
- Include hidden sheets and rows in discovery and retain their hidden status, rather than silently excluding them. For Excel formula cells expose the formula and cached result where the reader can access them; disclose missing or unreadable parts and never invent a result. Hidden status alone does not decide whether a row contributes to an answer.
- Each candidate or view exposes the examined source scope, unread or failed portions, exclusions and column mappings. If only part of a workbook is included, disclose that scope and incompleteness. Missing coverage alone does not establish unanswerability; downstream must inspect further evidence or consider abstention when needed.

### Round 5 — 2026-11-08

Agreed with the driver after revisiting generalization:

- Do not assume structural heuristics alone are sufficient for unseen business layouts. Permit a hybrid approach in which a locally available model proposes structural interpretations from source-grounded evidence when useful; retain the original data, alternative interpretations and uncertainty.
- Validate model proposals structurally against actual source references, mappings and changes; these checks cannot establish semantic correctness on their own. Keep business-rule application and question-time decisions in later phases.
- Prefer evaluating reuse of the main inference model, when suitable and available, before assuming a separate model. Any additional inference model counts toward the combined parameter limit; inference remains offline and within the overall time budget. No specific model is selected.
- Before making model assistance a default, compare it with rule-only and source-on-demand baselines using train and self-generated data, including held-out businesses. Measure structural errors, incorrect exclusions or merges, provenance, end-to-end answer quality including abstention, and runtime. Evidence on external benchmarks is motivation rather than proof of DataMate performance.

### Round 6 — 2026-11-08

Agreed with the driver:

- Allow a suitable local model to propose source-grounded structural interpretations on demand when layout is ambiguous or a question calls for reconsideration. Provide relevant source locations, structural information and README context; allow bounded requests for more source regions. No model call is mandatory for every file or every question. Coverage and sampling limitations must remain visible.
- Specify comparisons in Phase 1 without blocking the spec solely because the main model or end-to-end answering pipeline is not yet available. Measure structure on train or synthetic examples when feasible; measure answer quality and end-to-end runtime once a runnable pipeline exists. Until adequate results exist, model assistance remains optional and is not the default.
