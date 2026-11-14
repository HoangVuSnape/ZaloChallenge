---
id: "01_phase_1_preprocessing_spec"
title: "Phase 1 — Data and question preprocessing specification"
category: "data_normalization"
status: "approved"
last_updated: "2026-11-10"
author: "Codex"
model: "GPT-6"
role: "Specification author"
source_ref: "Phase 1 preprocessing wayfinder decisions"
tags: [preprocessing, specification, datamate]
---

# Phase 1 — Data and question preprocessing specification

> [!IMPORTANT]
> **Scope note (2026-11-10).** Team assignment changed after approval: the author's branch (`tuan/preprocessing`) now implements **question preprocessing only**. The question sections (§3.6 teencode dictionary, §3.7 typing artifacts, §3.13 and §3.15, the question parts of §3.0, §3.9 and §3.12, and the refinement side of §3.8) remain binding for that work. The business-data, storage and resource sections (§3.1–3.5, §3.10, §3.11, §3.14 and the search side of §3.8) are a **reference proposal** for the group that owns business-data preprocessing, which decides its own design. The seam between the two is the search-evidence contract in `contracts/`.

## 1. Objective

Define the source-preserving preparation of business data and questions and the contract offered to later consumers. This document assembles the confirmed decisions for implementation and was approved by the driver on 2026-11-08. It settles contracts, integration, boundaries and evaluation requirements; the specific detection and matching algorithms that satisfy them are chosen in the implementation tickets, within these contracts and evaluated under §3.12. The linked decisions remain the detailed decision record; official challenge documents take precedence.

## 2. Context and constraints

Inference is offline, with all models combined at most 15B parameters, and the whole run including initialization fits six hours. Read the split rulebook at runtime; `/data` is read-only and temporary artifacts belong under `/tmp`. Final answers must be flushed incrementally and per-question logs retained. Never hard-code answers or select logic by question or business ID. Model weights must be publicly released before 26 October 2026 under a licence permitting use, load from local paths inside the image, and be declared in the solution README with name, source, revision, release date, licence and parameter count. The target machine is 2 × RTX 5090 (32 GB VRAM each) with 512 GB RAM. The entry point is `bash /code/predict.sh` with no arguments; every default for model, seed, temperature, batch size and Phase 1 limits is fixed inside the image, with greedy decoding for any model call. Answers go to `/result/submission.jsonl` and per-question logs to `/result/logs/`. Dictionaries, rules, thresholds and their train or self-generated inputs are packaged under `/code/training_code/` and declared in `data_manifest.json` with sources, versions, sizes and checksums. Train or self-generated data alone supports quality tuning; public-test timing is operational measurement, not a source of labels or quality thresholds. See [official evaluation](../00_reviews/Official_competition_rules.md), [data](../00_reviews/Official_competition_rules.md), and [Docker guide](../00_reviews/Official_competition_rules.md).

Phase 1 preserves raw evidence, alternatives and coverage. Phase 2 owns business rules, relative time and calendar semantics. Later phases own question-time reasoning, answer formatting and abstention. No later-phase implementation is assumed. An incomplete search, failed parse or unsupported interpretation is not proof of unanswerability. Terminology follows [CONTEXT.md](../../CONTEXT.md).

## 3. Specification

§3.0 integrates the decisions and closes the contract points they left open; where §3.0 is more specific than a later subsection, §3.0 governs. §3.1–3.13 carry the confirmed decision resolutions, including their caveats and links, grouped by topic, §3.14 records the deferred structural experiment, and §3.15 specifies the development-time reference normalized question deliverable. They specify logical behavior, not an assertion that an implementation or its performance already exists. Where an interpretation depends on an unevaluated rule or model, it remains a candidate until the stated evidence gate is met.

### 3.0 Integration and closure decisions

Confirmed by the driver on 2026-11-08 during review of this spec.

#### End-to-end flow

1. **Startup.** Attempt `get_catalog` initialization for each business under `/data/data/`. Make the rulebook and calendar available through `read_rulebook()` and `read_calendar()`. No full scan or index is required.
2. **Per question, in stable input order.** `prepare_question` builds the business-independent representation.
3. **Evidence.** `search_entity_links` retrieves candidates for the question's business. `refine_question` may then promote source-checked variants. `read_source`, `list_candidates`, `request_interpretations` and `read_view` supply further evidence within budget.
4. **Later phases.** They read the runtime rulebook, resolve relative time and calendar windows, apply business rules and unit conversion, compute, format, decide on `unanswerable` or `abstain`, flush the answer and write the log record.

Steps 1–3 are Phase 1. Step 4 is not, and no implementation of it is assumed.

#### Question preparation order

`prepare_question` depends on question text and dictionary and rule configuration only, not on business sources or as-of date. Its steps run in this order:

1. Keep `raw_text` and make an NFC working copy with span mappings.
2. Generate number-expression, unit and code-like protection candidates.
3. Generate Telex/VNI candidates on the NFC copy. A span overlapping a number or code candidate keeps both readings, and VNI digit keys in it are never promoted.
4. Apply teencode rules to original spans and repair candidates.
5. Derive the diacritic-free variant from the NFC copy of the raw text, mapping `đ` to `d`. Candidate chains may carry their own diacritic-free forms for retrieval.

The `normalized_text` returned at this stage is the NFC copy with no source-dependent promotion.

`refine_question(question_ref, search_operation_id)` returns a new question version. A repair or expansion is promoted only if its rule qualifies under the preferred gate below and the referenced search has `completed` coverage over its declared scope. A *significant conflict* blocks promotion: any exact, NFC, case, punctuation or diacritic-free match between the affected span and a source value in that scope, or any overlap with a number or code candidate. With `partial`, `failed` or `not_started` coverage nothing is promoted. The refined version records its scope and source fingerprints, so its cache depends on them.

#### Preferred gate and views

The default is no preferred interpretation. A rule may set `preferred` only when a versioned rule has passed a gate whose thresholds were locked on development data before held-out assessment (§3.12). If no unseen set remains, the limitation must be recorded with the rule. `validation_ref` names the rule version and evaluation record, and is null otherwise.

Until a gate exists, candidates are listed through `list_candidates` with their rows and evidence. `read_view` returns the issue `validation_required` for exclusion views and structural joins. A combined sheet view may be read for inspection with status `candidate`, full provenance and `validation_ref` null, and is never preferred.

#### Minimum contract values

Python names are free; these value sets are fixed and extensible only by adding values.

| Field | Values |
|---|---|
| Coverage `state` | `not_started`, `completed`, `partial`, `failed`, reported per requested scope and rolled up per operation (`completed` only if all are) |
| Operation `lifecycle` | `running`, `finished` |
| Interpretation `status` | `candidate`, `preferred`, `ambiguous`, `unknown`, `rejected`, `invalid` |
| Value `state` | `present`, `empty`, `unprocessed`, `read_failure`, `parse_failure` |
| Interpretation `kind` | `region`, `header`, `row_role`, `sheet_relationship`, `view`, `number`, `date`, `column_role`, `relationship`, `conversion` |
| Issue `category` | `unsupported_source`, `unreadable_source`, `resource_limit`, `invalid_cursor`, `validation_required`, `corrupt_cache`, `storage_exhausted`, `internal_error` |

`scope` is a business plus `all` or a list of `SourceRef`, with an optional region. `budget` holds `max_items`, `max_cells` and `max_wall_ms`. The deterministic limits `max_items` and `max_cells` are the normal stopping condition; `max_wall_ms` is a safety boundary. `prepare_question` accepts the same `budget`. `SourceRef` rows and columns are 1-based sheet coordinates, and CSV rows are 1-based physical records, so a reader that returns an offset window must be translated.

#### Readers

- **XLSX:** use python-calamine for bounded value reads and a separate openpyxl metadata pass for merged ranges, hidden rows and sheets, cell formats, the workbook date system, formulas and cached values. openpyxl read-only mode lacks merged ranges and row dimensions, so the metadata pass uses full loading, on demand and under budget; exceeding the budget reports `partial`.
- **CSV:** try UTF-8 with BOM handling and sniff the delimiter, recording both as reader metadata. A file that fails reports `unsupported_source` and stays accessible as an original file.
- **SQLite input:** use DuckDB with its SQLite extension packaged and version-pinned inside the image; never download it during inference. Open input read-only without modifying `/data`. Account for an accompanying WAL and any other files needed to read the committed snapshot; verify read-only behavior and include all relevant input files in the fingerprint. If a consistent snapshot cannot be read, report the affected scope as failed or partial. SQLite values can violate declared column affinity: preserve original values and storage types via a source-preserving reader where the extension cannot represent them faithfully; report unsupported values or conversions instead of silently coercing them. Source access remains available independently of ingestion into DuckDB.

Reader versions are pinned and included in artifact fingerprints.

#### Cursors, pinning and verification

- An invalid or evicted cursor returns `invalid_cursor`. The caller starts a new operation with a new identifier; recomputation never continues under the old identifier.
- An artifact is pinned only while an operation is executing within the current question. Holding a cursor across questions does not pin anything.
- LRU recency uses a logical operation sequence number, not the clock, with artifact identifier as the tie-break.
- Each source file is hashed at most once per run, because `/data` is read-only. Reuse compares an artifact's recorded fingerprints with that per-run value.

#### Logging model and code work

Operation results carry a `trace` whenever a model or predefined function ran: function or executed code, actual inputs, actual computed output, optional output reference, model revision, and raw model reasoning in call order. The question's log record concatenates the traces produced during that question into `thinking`, `code`, `inputs` and `output`. Reused results are logged by reference to the operation that produced them and do not repeat its reasoning. Model calls made during startup go to a run-level log under `/result/logs/`. `elapsed_ms` includes on-demand Phase 1 work done for that question, but not shared startup or model loading.

#### Rulebook boundary

Phase 1 exposes the rulebook and calendar as original text and does not parse or apply them. A yearless date yields a conditional candidate naming the sheet-year assumption, and a later phase activates it. Hence these candidates do not depend on the rulebook fingerprint.

#### What Phase 1 offers for `unanswerable`

No Phase 1 state concludes `unanswerable`. A later phase applying the runtime rulebook can use positive evidence that Phase 1 reports: `completed` coverage over a declared scope, and date-value ranges read from the sources with their coverage.

#### Evaluation sets and independent review

Business identifiers below are evaluation records only and never select runtime logic.

| Name | Businesses | Status |
|---|---|---|
| Pilot holdout sample | biz_105, 107, 110, 115, 127, 130 | Used; reviewed nonblind, so not fresh |
| QA feasibility sample | biz_102, 108, 112, 114, 119, 125 | Used; development data |
| Entity-surface convenience sample | First 20 questions of biz_101, 102, 103 | Exploratory; aggregate counts only |
| Evaluation holdout | Six of the 16 businesses outside all three used samples | Not yet selected |

All three used samples are excluded from the evaluation holdout for both branches. The raw-table and question profiles cover all businesses in aggregate; report that as a limitation. *Independent review* means a person other than the labeler. Model review does not count. If no second person is available, report the review as not performed, as a limitation.

### 3.1 Business-data preparation

Decision record: [What is the business-data preparation contract](../../.scratch/phase1-preprocessing/issues/15-what-is-the-business-data-preparation-contract.md).

Decided with the driver and confirmed as a whole on 2026-11-08.

#### Scope and source access

- Phase 1 provides a business data catalog, access to original business files and their README, and optional structural or typed interpretations. An XLSX sheet, CSV or SQLite table is a source unit, not a guarantee of exactly one logical business table: zero, one or multiple candidate tables may be proposed. No universal business schema, successful cleaning, mandatory sheet merge or exhaustive index is assumed.
- Keep `/data` read-only and retain access to original content, including banners, headers, footers, blank cells, duplicates and content outside proposed tables. Source rows, columns and original values can be read incrementally independently of guessed table boundaries or column roles. Where a reader cannot expose source information, report the limitation and retain access to the original file rather than claiming a complete representation. No physical copy per cell is required.
- Phase 1 may expose structural interpretations as candidates, but later phases apply question-dependent reasoning and business rules using the split's runtime rulebook. Do not silently prefilter records by a question's as-of date or apply revenue, cancellation, return or unit-conversion semantics during preparation.

#### Consumer capabilities and provenance

- Consumers can inspect discovered files and README accessibility, source units, candidate tables, available source and derived data, interpretation evidence and coverage; read source or interpreted data in parts; and enumerate original values relevant to entity linking without requiring a guessed role. Search or retrieval reports its scope and completeness. The contract does not force irregular sources into a single SQL table, prescribe an entity-matching algorithm, or claim that scanning a scope proves every semantic match was found.
- Consumers explicitly choose source data or an interpretation. A preferred interpretation must expose its status, evidence and available alternatives; an unresolved interpretation remains unknown rather than becoming a fact. A numeric confidence score is not mandatory without a way to evaluate it. Do not silently turn a failed parse into zero or treat the first alternative as certain.
- Use references stable for the same inputs and configuration. Provide the business-relative source path, sheet or SQLite table name and row/column position or record identifier where available. Distinguish duplicate column names by position, preserve duplicate-row multiplicity, and allow derived values to reference multiple source locations. When unique attribution is not possible, expose that limitation; do not invent a key.

#### Coverage and failure

- Track not started, completed within a declared scope, partial and failed states for relevant operations and source scopes, with reasons where known. Listing a file's sheets is distinct from reading their cells, and a completed read does not certify a semantic interpretation. A region that was not examined is not known to be empty.
- Isolate failures and report their extent so later phases may still use independent evidence. A failed, unsupported or unprocessed source is not by itself proof that data is absent and must not be used alone to conclude `unanswerable`. If the remaining evidence does not support a reliable answer, the agent can `abstain`.

#### Startup, on-demand work and limits

- Replace the charting assumption of completing all preprocessing for each business at container start. At startup, attempt lightweight catalog initialization for each business, recording discovered files, README accessibility and any incomplete discovery; read the split's rulebook during the run. Full scans, derived tables and indexes may be created on demand. Reuse compatible results in `/tmp`, never stale results for different inputs or relevant configuration. Exact layouts and invalidation are specified in §3.10.
- Process large inputs in bounded parts; configure limits for memory, concurrency and preparation work, track the overall deadline, report unfinished work and continue with other answerable questions where possible. Model load, preparation and question-time work all count toward the six-hour limit. Write each final answer promptly and keep the required per-question logs.
- Determine concrete budgets from later measurement, not from unsupported guesses. Verify reproducibility, including the effect of wall-clock cutoffs. The logical interface is in §3.9, storage and cache policy in §3.10, and resource measurement in §3.11.

#### Evidence and limits

The official [Data](../00_reviews/Official_competition_rules.md), [Evaluation](../00_reviews/Official_competition_rules.md) and [Docker guide](../00_reviews/Official_competition_rules.md) establish the split-specific rulebook, scoring, I/O and runtime constraints. The [raw table profile](00_raw_table_profile.md) describes 502 train/public source units, varied sheets and ambiguous value formats; its header/footer detections are candidate heuristics, not validated parsing. A small train-file inspection found a banner, a blank row and a third-row header, as well as grouped rows with blank source cells. Multiple tables in one sheet and unsupported files are cases the contract must handle, not claims that the profile established their prevalence.

The prior glossary definition that assumed a real header, merged sheets and typed columns was too strong; [CONTEXT.md](../../CONTEXT.md) now describes optional and uncertain interpretations. Header and sheet handling, number and date parsing, column roles, entity linking and evaluation are specified in §3.2–3.4, §3.8 and §3.12. Lookup tables, the consumer interface, storage and caching, and resource budgets are specified in §3.5 and §3.9–3.11.

### 3.2 Structural discovery and views

Decision record: [How are header rows, banners, footers and multi-sheet workbooks handled](../../.scratch/phase1-preprocessing/issues/06-how-are-header-rows-banners-footers-and-multi-sheet-workbook.md).

Decided with the driver and confirmed as a whole on 2026-11-08. These are structural interpretations, not business-rule application or a guarantee of semantic correctness.

#### Regions, headers and source access

- Discover zero, one or multiple candidate table regions per source unit. Use generic, reproducible signals such as occupied-cell patterns, repeated row structure, header-like text, spreadsheet formatting and merged-cell geometry. A blank row or merged cell alone does not establish a boundary. Expose candidate boundaries, header rows, locations, supporting evidence, examined scope, uncertainty and alternatives; leave the result unknown when evidence is insufficient. Mark a region, header or other structural interpretation preferred only under the gate in §3.0.
- Support single- and multi-row headers and candidate repeated headers. Derive optional readable labels with links to their original header cells. Give duplicate column names distinct technical identifiers and retain source positions and order. When no header is sufficiently supported, allow source access through position-based technical names without asserting business meaning.
- Keep all source rows and cells, including material outside candidates, independently accessible. Do not silently fill blank data cells from preceding rows or merged-cell layout. Where an additional fill interpretation is proposed, expose its evidence and provenance separately. Preserve duplicate-row multiplicity.
- Discover hidden sheets and rows and expose their status; do not silently exclude them because they are hidden. For formula cells, expose formula and cached value when available from the reader, and disclose missing or unsupported information instead of inventing a result.

#### Banners, totals and repeated headers

- Propose banner, footer, group-total and repeated-header row roles with evidence and source positions. A keyword or arithmetic agreement alone is not enough to establish a total. Supporting evidence can include a clear label, row structure, position, group boundary and, when available, arithmetic agreement. Ambiguous rows remain visible and flagged.
- Preserve every source row. An optional interpreted view may exclude proposed non-data rows only through rules supported by train or self-generated validation; list the exclusions, their source locations, evidence and reasons. Until such support exists, expose candidates without selecting the exclusion view as preferred. Consumers can inspect source data and alternatives.

#### Combining sheets and schema drift

- Propose sheet relationships using available structural and contextual evidence. Matching normalized headers or period-like sheet names alone is not sufficient to establish that sheets should be combined. Keep each source sheet accessible and retain the source of every row in any combined view. Without validation on train or self-generated data, a merge may be exposed for inspection but must not be selected as a preferred view.
- A mapped view requires unambiguous correspondence for mapped columns. Expose extra columns when supported and distinguish a column absent from a source sheet from an empty cell in an existing source column. Normalized-name collisions, ambiguous mappings and semantic or type conflicts must not lead to an arbitrary mapping or a lossy coercion; keep sources separate or expose unresolved alternatives.
- Never automatically deduplicate rows. Disclose overlapping or unknown periods without assuming that an overlap proves duplication or that distinct periods prove compatibility. A view must identify the sheets and regions it covers and any source scope it did not examine or failed to read.

#### Optional model assistance and evaluation

- Generic rule-based detection need not be the only source of candidates. A suitable locally available model may propose structural interpretations on demand when the layout is ambiguous or a question warrants reconsideration. Give it source-grounded evidence, including locations, relevant structural context and README content when available. It may request additional source regions within resource limits; disclose sampling and coverage. Model use is optional, not mandatory for every file or question.
- Validate proposed source references, regions, mappings and exclusions against the source using deterministic checks. Such checks establish structural validity only; they do not prove semantic correctness. Keep rejected, uncertain or alternative interpretations and source access available as appropriate. Never silently treat a model assertion as verified data.
- Prefer evaluating reuse of the main inference model when suitable, rather than assuming a separate model. No model is selected here. All inference must be offline, fit the total 15B parameter cap across models, respect the six-hour budget and remain reproducible. Do not hard-code file/business-specific fixes or branch on business identifiers.
- Specify train/self-generated evaluation comparing rule-only, model-assisted and source-on-demand baselines, using held-out businesses where feasible. Measure source and value preservation, region/header and row-role errors, wrong exclusions and merges, provenance/coverage, answer quality including abstentions, and time. §3.12 owns sampling and thresholds. Until adequate evidence supports a choice, model assistance is optional and not a default.
- Design the comparison in Phase 1 without blocking the spec on an unavailable main model or end-to-end pipeline. Perform structural measurements when feasible and end-to-end quality/runtime measurements when a runnable pipeline exists. The experiment's status and handoff are in §3.14; its completion is not a prerequisite for this spec.

#### Evidence and boundaries

The [raw table profile](00_raw_table_profile.md) found heterogeneous sheets and candidate totals; its header and footer heuristics are not validated structural labels. [SpreadsheetLLM](https://arxiv.org/abs/2407.09025) motivates source-aware structural encoding, but its benchmark does not establish performance on DataMate or on an unspecified local model. Exact numeric gates and model selection are not decided here. The source access, coverage and failure guarantees in [What is the business-data preparation contract](../../.scratch/phase1-preprocessing/issues/15-what-is-the-business-data-preparation-contract.md) remain binding.

### 3.3 Number and date interpretations

Decision record: [How are Vietnamese numbers and dates parsed](../../.scratch/phase1-preprocessing/issues/07-how-are-vietnamese-numbers-and-dates-parsed.md).

Decided with the driver and confirmed as a whole on 2026-11-08. Phase 1 proposes interpretations; it does not assert that every source value has one correct, discoverable type or apply the split's business rules.

#### Scope and consumer contract

- Propose numeric and date interpretations per business-data value, and numeric, amount and absolute-date interpretations per question span. Retain access to the original source value or question span and its location. A numeric-looking value may also be a code or name; do not force an entire mixed column to one type. Resolving relative time and applying the runtime rulebook to determine periods remain in later phases.
- Expose each candidate's value and type, relevant unit or granularity, source reference, transformations, supporting evidence and assumptions. Distinguish unprocessed, empty, read failure, parse failure, ambiguous and preferred interpretations; expose alternatives and candidate-generation limitations. A single candidate does not prove alternatives are impossible. A preferred interpretation needs scoped evidence and rules checked on train or self-generated data; no unsupported numerical confidence score is required.
- Consumers explicitly choose source data or an interpretation and can request more evidence within the resource limits. Report the scope examined and failed or unprocessed values. Do not silently substitute zero or present a partial calculation as complete after dropping failed values. A consumer may inspect the source and resolve an interpretation; if the remaining evidence is insufficient, it may abstain. Parse failure alone does not establish `unanswerable`.
- Allow bounded, incremental or on-demand interpretation, with rules for a source scope and per-value exceptions; no full scan or physical copy per cell is required at startup. Operations and data shapes are specified in §3.0 and §3.9.

#### Numbers, units and percentages

- Generate valid candidates for locale-sensitive separators rather than imposing a Vietnamese locale globally: `1,234`, for example, can represent 1,234 or 1.234. README statements, source formats and related values may support a candidate within their actual scope; preserve conflicts and mixed-format exceptions.
- Recognize number-expression candidates such as `55k` → 55,000 and `1tr2` → 1,200,000 when the multiplier reading is supported. Preserve the original span, possible code/name readings, sign and transformations. Attach VND or another semantic unit only when evidence supports it. Product unit-conversion semantics remain in Phase 2.
- For `12,5%`, distinguish the percentage value 12.5 from its equivalent ratio 0.125 and record any conversion. An Excel value of 0.125 with percent formatting has a percent display interpretation, but keep the stored value and format separate from text `12,5%`. A percent-like span in a name or code is not necessarily a measurement. A plain `0.125` beneath a percent header may mean 0.125% or a 0.125 ratio; a header alone does not justify an automatic factor of 100.
- Preserve available source precision and use exact decimal processing where feasible; do not silently round during preparation. Apply answer formatting and rounding only at the relevant later stage. Source-reader limitations must be disclosed rather than inventing unavailable precision.
- The challenge's final-answer contract is mandatory: a `percent` answer is a JSON number on the percent scale (where 100 denotes 100%), without `%`; `12,4%` is `12.4`, not `0.124` or `"12,4%"`. It is matched after rounding to two decimal places, with the sign preserved. Thus a value already established as the ratio `0.124` must be multiplied by 100 exactly once for a percent answer; a value already established as 12.4 percent must not be multiplied again. A `number` answer is also a JSON number without grouping separators or units, with monetary values in integer VND. See [Evaluation](../00_reviews/Official_competition_rules.md), [Data](../00_reviews/Official_competition_rules.md) and the runtime rulebook's answer-format rules (§9 in the train and public-test rulebooks). This describes the answer boundary; it does not decide the units of every input cell.

#### Dates and Excel values

- Preserve valid alternatives for ambiguous day/month order, such as `05/06/2026`. Validate calendar components; invalid dates remain invalid or unresolved and are not silently repaired or treated as missing.
- Keep partial dates and their precision: `1/1` can remain day/month without a year, while `05/2025` can remain a month without an invented day. Where supported, offer a sheet-year interpretation as a conditional candidate; a later phase activates that condition according to the runtime split's rulebook (§3.0). Do not choose a century for a two-digit year without evidence, invent a timezone, or discard available time components.
- Propose an Excel serial-date interpretation only when relevant type, format or source context provides evidence; a number in a date-like range alone is insufficient. When available, retain or expose the source number, workbook date system, cell format and reader result separately, as well as hours, minutes and seconds. If the epoch or another source detail cannot be read, disclose that limitation and any conditional possibilities rather than asserting one as certain. Do not silently convert an invalid calendar date.

#### Optional model assistance and evaluation

- Rules and source evidence form the baseline. A suitable local inference model may optionally propose source-grounded interpretations for unfamiliar or conflicting formats. Validate source references, syntax and candidate values deterministically where possible; these checks do not prove the intended meaning. Preserve alternatives and uncertainty. Do not make model assistance the default without train or self-generated evaluation; all inference models and work remain within the combined 15B and six-hour limits. The gate on a separate question-normalization model in §3.13 continues to apply.
- The [train-sample quality decision](../../.scratch/phase1-preprocessing/issues/12-how-is-the-train-sample-check-for-preprocessing-quality-buil.md) owns sampling, metrics and thresholds. Require evaluation of candidate omissions, incorrect preferred readings, source and coverage preservation, and cost using train and self-generated examples. Cover mixed formats, locale, percent scaling, both Excel date systems, invalid and incomplete dates, times, and collisions with names/codes. Build and validate rules, prompts and thresholds using train and self-generated data only. Runtime source evidence is used to interpret the input being answered, not as training or evaluation data.

#### Evidence and limits

The [raw table profile](00_raw_table_profile.md) records many syntactically ambiguous dates and date-like numbers; its pattern counts do not establish the intended interpretations. A small read-only train inspection found `01/02/2025` beside numeric `45689` with `General` format in a date column, `1/1` on a sheet named for 2025, a timestamp with seconds, and percentage text inside product names. These examples do not establish prevalence or private-test behavior. Train rulebook §8 supplies a sheet-year rule, but the runtime rulebook can differ. Excel's [1900 and 1904 date systems](https://support.microsoft.com/en-us/excel/date-systems-in-excel) and [percentage formatting](https://support.microsoft.com/en-us/excel/format-numbers-as-percentages-in-excel) are distinct from the underlying value. No parser, evaluated accuracy or acceptance threshold is established by this decision.

#### Review clarification — 2026-11-08

On the driver's request, the answer contract was checked against the official [Evaluation](../00_reviews/Official_competition_rules.md), the original [evaluation image](../00_reviews/assets/evaluation_answer_types.png), and §9 of both the train and public-test rulebooks. Both rulebooks give `12.4` as the correct `percent` answer for 12.4% and reject `0.124` and `"12,4%"`. These requirements govern submitted answers, not a universal representation for all business-data cells.

`12.5%` is a percentage value, while percentage points describe a difference between percentage values. For example, a change from 10% to 12.5% is an increase of 2.5 percentage points and a 25% relative increase. The numeric equivalence `12.5% = 0.125` holds.

### 3.4 Column roles

Decision record: [What is the column-role vocabulary and its assignment rules](../../.scratch/phase1-preprocessing/issues/08-what-is-the-column-role-vocabulary-and-its-assignment-rules.md).

Decided with the driver and confirmed as a whole on 2026-11-08.

- Expose an extensible vocabulary of stable, optional column-role hints, not a universal schema or a required role for every column. Begin with families for identifiers and names; dates and associated events; quantities, units, prices, amounts, ratios and factors; categories and statuses; and descriptive attributes such as notes, addresses and phone numbers. These are families, not an exhaustive fixed list. Distinguish role kind from associated entity or event: an identifier or date may be recognized even when its entity or event remains unknown. Exact names and data shapes are specified in §3.0 and §3.9.
- Generate candidates using generic, reproducible rules over header variants and value patterns, with README and table context when available and applicable to the source scope. Header, values and README are evidence, not individually conclusive. Preserve conflicting as well as supporting evidence and avoid inferring business measures or formulas from names alone.
- Allow complementary hints and competing interpretations for a column. Expose candidates, evidence, source locations, examined scope, structural assumptions and exceptions. Distinguish not processed, examined but unknown, ambiguous and preferred interpretations, and separately disclose partial or failed processing. A preferred candidate is still a hint and requires supporting evidence and a rule evaluated on train or self-generated cases; a numerical confidence score is not required without evaluation. One candidate does not establish that other meanings are impossible.
- Scope hints to the examined column and candidate table region, including source positions and dependence on uncertain header or sheet interpretations. Preserve access to original values independently of all hints. Similar roles do not establish compatible sheets, units, keys, joins, conversion semantics or application of the runtime rulebook. Relationship and conversion representation is specified in §3.5; business rules remain in Phase 2.
- Evaluate using train and self-generated examples, including ambiguous headers, conflicting README, numeric-looking codes and unfamiliar columns. Assess missed candidates, incorrect preferred candidates, provenance and cost. §3.12 governs sampling, metrics and thresholds. Optional local model assistance may propose source-grounded candidates but is not the default without measured benefit; it must preserve uncertainty and obey the total inference-model and runtime limits.

Evidence: the [raw-table profile](00_raw_table_profile.md) observes varied Vietnamese and English headers and explicitly warns that similar labels need not share meaning. Its candidate heuristics do not establish role accuracy or prevalence in private test. The official [Data](../00_reviews/Official_competition_rules.md) describes unseen business types and split-specific rulebooks. No implementation, fixed complete vocabulary, calibrated confidence or measured accuracy is asserted here.

### 3.5 Relationships and lookup tables

Decision record: [How are lookup and unit-conversion tables represented](../../.scratch/phase1-preprocessing/issues/16-how-are-lookup-and-unit-conversion-tables-represented.md).

Decided with the driver and confirmed as a whole on 2026-11-08.

- Phase 1 exposes lookup and conversion source candidates, including table regions and README statements, without requiring a universal schema or a dedicated table. Preserve original source access and provenance. Column roles, matching labels or values alone do not establish a relationship.
- Propose relationship candidates between source regions or columns, including composite columns where appropriate. Expose source references, supporting and conflicting evidence, alternatives, structural assumptions, examined scope and incomplete or failed work. Report the columns, match transformations tested, applicable README evidence, matched and unmatched rows and values, nulls and duplicates where examined. Distinguish sample statistics from complete scoped statistics; high overlap does not establish uniqueness or semantic identity. A preferred candidate remains a hypothesis and requires supporting evidence and a rule evaluated on train or self-generated cases.
- Allow exact and transformed string matches as candidates, retaining original values and the transformations. Report collisions introduced by normalization; do not infer identity from them.
- A consumer may explicitly choose an optional structural join or view when evidence supports it and its rule has been evaluated on train or self-generated cases. Record join conditions, assumptions, source references and coverage. Generate on demand or cache compatibly within resource limits. A view does not establish business meaning or apply conversion semantics. If evidence is insufficient, expose candidates and source access without selecting a join.
- Preserve every matching row pair and source-row multiplicity, including identical duplicate rows; do not silently select the first match or deduplicate. Expose unmatched rows, null and duplicate keys, cardinality and incomplete coverage, and warn of multiplication when aggregating. Preserve references to both source rows; disclose attribution limitations.
- Expose source-linked candidate product, unit, factor and direction interpretations, including numeric alternatives and explicit source evidence where available. Preserve missing, ambiguous or conflicting direction and factor interpretations; do not infer a default factor, choose a direction or calculate converted quantities in Phase 1. Phase 2 applies question-dependent conversion and the split's runtime rulebook.
- Evaluate relationship candidates and joins using train and self-generated cases, including omissions, incorrect preferred relationships, composite keys, duplicates, unmatched rows, normalization collisions, provenance and partial coverage. §3.12 owns sampling, metrics and thresholds. Optional local model assistance may propose source-grounded relationships; it is not the default without measured benefit and remains within offline, parameter and time limits.

#### Evidence and limits

The [official data rules](../00_reviews/Official_competition_rules.md) require the split-specific runtime rulebook; the train rulebook describes product- and business-specific conversion and a base-unit default. Train README examples describe both dedicated conversion workbooks and conversion information in README or workbook contexts. These are examples, not prevalence estimates or guarantees for unseen businesses. No join algorithm, accuracy threshold or implementation is established by this decision.

### 3.6 Teencode dictionary

Decision record: [What goes into the teencode dictionary and how are ambiguous tokens handled](../../.scratch/phase1-preprocessing/issues/09-what-goes-into-the-teencode-dictionary-and-how-are-ambiguous.md).

Decided with the driver (2026-11-08):

- Curate entries by their usefulness in business questions: intent, metrics, entities, time and question words. Exclude unrelated social-media slang. A token with several senses can remain as a candidate; a business sense is not automatically correct. Do not set a target dictionary size before validation.
- Build candidates from train questions and checked self-generated variants; never mine public-test questions for dictionary construction. External sources may be added only after verifying the rights and provenance of the actual data file. ViSoLex is not approved for inclusion while its upstream provenance remains unresolved; this is not a legal conclusion that it is prohibited.
- Generate variants only through explicit transformations such as removing diacritics, known abbreviations or spacing changes. Review semantic and entity/code collisions before acceptance; generated variants do not automatically become expansion rules.
- Expand automatically only when a sufficiently specific context rule supports it. Otherwise preserve the token and expose candidate meanings to later interpretation; do not select a sense merely because it appears first or is common in business. Rules require validation on train or self-generated data, never on public-test or private-test data.
- Recognize number expressions such as `50k` and `1tr2` before word-level expansion, preserving the original and parsed result as a candidate. A nearby number alone does not prove a monetary meaning: a span may be a code or entity. Interpret standalone `k` as “không” and `tr` as a monetary unit only when the respective context supports it.
- Preserve the raw question and record expansions as interpretations with provenance. Do not automatically replace spans that may be names, codes or entities when their identity is uncertain; provide the original and candidates to entity linking. Entity recognition can miss unseen names, so this policy does not promise perfect protection.
- For each accepted entry record its variant, candidate meanings, applicability conditions, source and review status; retain conflicts rather than resolving them by dictionary order.
- §3.12 decides sampling, labels, metrics and thresholds, and must assess entity/code/number preservation, ambiguity handling and usefulness on train questions. §3.0, §3.7 and §3.8 specify the related interfaces and ordering.

The profiling probes and survey recommendations are exploratory, not validated entries or performance guarantees. The split rulebook remains authoritative at runtime.

### 3.7 Typing artifacts

Decision record: [How are Telex typing artifacts detected and repaired](../../.scratch/phase1-preprocessing/issues/10-how-are-telex-typing-artifacts-detected-and-repaired.md).

Decided with the driver (2026-11-08):

- Preserve the raw question. Make an NFC working copy with mappings back to the original spans. Identify possible numbers, units, codes and entities as protection candidates, without assuming unidentified spans are safe.
- Use deterministic rules for common Telex and VNI tone keys, vowel transformations and `dd`/`d9` → `đ`. Generate candidates only for valid Vietnamese syllables; retain distinct results of valid key placements. This is not general diacritic restoration. Syllable validity alone does not establish intent.
- A repair may enter the primary normalized question only when the key pattern is compatible, a checked vocabulary entry or specific context rule supports it, and there is no significant conflict with a plausible name, code, number or entity. Otherwise preserve the original and expose the alternatives. Entity detection cannot guarantee protection of unseen names. VNI digits in particular may belong to codes or quantities.
- Generate repairs on the NFC copy, then allow teencode dictionary rules to consider both original spans and relevant repair candidates. Preserve original spans, alternatives, transformations and provenance for entity linking and subsequent interpretation; do not turn chained ambiguous transformations into certainty. For example, `ddieenj` can propose `điện` and `vaayj` can propose `vậy`; these examples do not establish accuracy.
- The [train-sample evaluation](../../.scratch/phase1-preprocessing/issues/12-how-is-the-train-sample-check-for-preprocessing-quality-buil.md) must assess useful repairs, corruption of valid words, entity/code/number preservation and ambiguity handling. Sampling, metrics and acceptance thresholds are governed by §3.12. The profile reports unvalidated surface probes, not error rates; no rule or threshold is fitted on public-test questions or answers.

### 3.8 Entity linking

Decision record: [How does entity linking map question phrases to exact data values](../../.scratch/phase1-preprocessing/issues/11-how-does-entity-linking-map-question-phrases-to-exact-data-v.md).

Decided with the driver and confirmed as a whole on 2026-11-08.

- Retrieve candidate values from accessible source content independently of guessed table boundaries or column roles, prioritizing relevant evidence and expanding within resource limits. Report examined, unexamined, incomplete and failed scopes. A complete search within a scope does not establish semantic recall.
- An entity link is a hypothesis from an original question span to a specific original source value, with source locations, question variants, transformations and retrieval evidence. Preserve occurrences or their scopes. Group identical values for presentation only; identical names or codes do not establish identity, relationships or joins. Propose name/code relationships only with scoped source or README evidence and retain competing interpretations.
- Search names and codes, preserving original codes including leading zeros. Combine exact/NFC, case, punctuation/spacing, diacritic-free and supported teencode or Telex/VNI variants, with bounded character or token similarity where evaluated. Record the method; retrieval normalization is not the official answer matching rule. Search original spans and relevant variants; preserve overlapping entity, number, date and code interpretations and uncertainty in transformation chains.
- Return candidates and their supporting and conflicting evidence for later reasoning. A ranking score is not automatically a probability of correctness or sufficient grounds for selecting a link; role hints and README evidence remain scoped. Preserve plausible alternatives. When results are capped, report truncation, selection criteria and search scope, and permit additional work within limits. Distinguish unstarted, incomplete, completed-with-no-candidates and failed searches; none alone establishes `unanswerable`. Later consumers may inspect further evidence or abstain.
- Permit incremental, on-demand indexes by business or source scope, with keys pointing back to original values and locations. Report incomplete or failed indexing; neither complete startup indexing nor a physical copy of every cell is required. Reuse only for compatible inputs and relevant configuration; §3.10 owns the concrete policy.
- Source-grounded retrieval and rules are the foundation. Local model assistance may propose or rank candidates only when evaluation demonstrates benefit worth its cost; invented values must not be presented as source values. All inference models count toward the combined 15B parameter and runtime budgets; no model is chosen here.
- Evaluate using train and self-generated data: candidate recall and rank, incorrect preference, duplicates, similar codes, missing diacritics, typing errors, uncertain transformations, incomplete coverage, provenance, runtime and memory, and downstream answer impact where feasible. §3.12 decides sampling, labels, metrics and acceptance thresholds. The existing 60-question entity-surface convenience sample (§3.0) is exploratory and does not measure recall or justify thresholds.

Official [Evaluation](../00_reviews/Official_competition_rules.md) specifies answer matching, including retained diacritics, while the [business-data preparation decision](../../.scratch/phase1-preprocessing/issues/15-what-is-the-business-data-preparation-contract.md) requires access to original values and retrieval coverage. These are constraints; the retrieval methods above are design choices awaiting evaluation, not measured performance claims. The [consumer interface](../../.scratch/phase1-preprocessing/issues/17-what-is-the-concrete-phase-1-consumer-interface.md) owns concrete operations and data shapes.

### 3.9 Consumer interface

Decision record: [What is the concrete Phase 1 consumer interface](../../.scratch/phase1-preprocessing/issues/17-what-is-the-concrete-phase-1-consumer-interface.md).

Decided with the driver and confirmed as a whole on 2026-11-08. This is an internal logical contract, suitable for an in-process Python API; it does not require a network service or choose a storage technology. Names and signatures below are conceptual, not a requirement for positional arguments or asynchronous execution. Phase 2 and later consumers are not assumed to exist yet.

#### Operations and scope

- `get_catalog(business)` inventories discovered files, README accessibility, source units, candidate tables and available interpretations, with preparation states and unknowns. `read_readme(business)` accesses the original business README and reports limitations. `read_rulebook()` and `read_calendar()` are specified in §3.0.
- `list_candidates(scope, kind)` lists known structural, value, column-role, relationship and view candidates; it does not imply exhaustive generation. `request_interpretations(scope, kinds, budget)` requests bounded additional work.
- `read_source(source_ref, region, page)` reads source content independently of guessed roles or table boundaries. `read_view(view_id, region, page)` explicitly selects a particular interpreted view. There is no implicit best-cleaned-table mode.
- `prepare_question(question)` returns the question representation. `search_entity_links(question_ref, scope, budget)` returns source-grounded link candidates; another bounded request can expand its scope or methods. `refine_question(question_ref, search_operation_id)` is specified in §3.0.
- `get_operation(operation_id)` inspects progress and `continue_operation(operation_id, cursor, budget)` continues the same defined work. Pagination retrieves more results from the same operation; a request for additional source scope or methods is a new operation. The implementation need not make every operation asynchronous.

Requests identify the business and relevant source scope; question preparation takes a separate question record. The business identifier locates input and never selects business-specific logic. Requests specify applicable limits, including result count and work budget. Results disclose truncation, selection criteria, limits reached and continuation information. A cursor is valid only with compatible inputs and configuration; an invalid cursor is reported, not silently restarted or treated as complete. Concrete budget values are governed by §3.11 and cache policy by §3.10.

#### Shared result and references

Each operation returns `items`, `coverage`, `issues`, and continuation information when applicable. Coverage identifies the operation and requested, examined, unexamined, incomplete and failed source scopes as applicable. Its processing state is `not_started`, `completed`, `partial` or `failed`; completion is limited to the declared scope and does not certify semantic correctness or recall. An empty completed search means no candidates were returned within that scope, not that the required information is absent. Indexing and retrieval coverage are reported separately when relevant.

`SourceRef` identifies a business-relative path, source-unit kind and identifier (such as a sheet or SQLite table), plus region, row and column positions or record identifier when available. Distinguish duplicate columns by position and preserve duplicate rows. References are stable for the same inputs and relevant configuration. Where unique attribution is unavailable, disclose the limitation rather than inventing a key. Derived items may refer to multiple source locations.

Source reads return original values, locations and available reader metadata, including hidden status, formula, cached value and cell format where accessible; disclose unsupported or unavailable information. Preserve access to blanks, banners, headers, footers, duplicates and content outside candidate tables. Retain access to the original file when the reader cannot represent part of it.

#### Interpretations and views

Each interpretation has an identifier, kind, subject references, proposed content, interpretation status, `validation_ref`, supporting and conflicting evidence, assumptions, alternatives, coverage and structural dependencies where applicable. Processing status is separate from interpretation status: a completed operation may leave an interpretation unknown or ambiguous. Distinguish an unprocessed value, empty value, read failure and parse failure; a preferred candidate remains a hypothesis. Do not require an unsupported numerical confidence score.

Kind-specific content includes structural regions and header cells, row-role and exclusion evidence, sheet-to-column mappings and validation evidence; number/date values, types, units or granularity, transformations and alternatives; role kind and entity/event context; and relationship columns, matching transformations, collisions, scoped matched/unmatched counts, nulls and duplicates. Distinguish sampled from complete scoped statistics. Preserve missing and conflicting conversion factor or direction candidates without applying unit-conversion semantics.

An explicitly selected view exposes source references for contributing rows or values, covered and unexamined sources, mappings, transformations and exclusions with reasons and evidence. A combined view distinguishes absent columns from empty cells. An optional structural join preserves every matching pair and source-row multiplicity, reports unmatched rows, nulls, duplicate keys and cardinality where examined, and warns about multiplication. Access to candidates and original sources remains available even when no view is supported.

#### Questions and entity links

The question record retains `id`, `business_id`, `as_of_date`, `raw_text`, normalized and diacritic-free variants, transformation chains and alternatives, plus source-linked numeric, amount and absolute-date candidates. Preserve overlapping span interpretations and the original span. Relative-time resolution and runtime business rules remain in later phases.

Each entity-link candidate includes the original question span, relevant question variants and transformations, the original source value, occurrence references or their scopes, retrieval method, supporting and conflicting evidence, alternatives and any ranking score with its method and meaning. Preserve original codes and leading zeros. Grouping identical values is only a presentation choice and does not establish identity. A score is not automatically a probability of correctness. Report search and index coverage, truncation, selection criteria, failures and bounded expansion options; a complete scoped search does not prove semantic recall or `unanswerable`.

#### Failures and boundaries

Isolate item- and scope-level failures where independent work can continue. `issues` identify affected scope, error category, diagnostic detail and whether continuation is possible when known. Distinguish unsupported or unreadable sources, resource limits and invalid cursors. Failed, partial or unstarted work is not evidence that data is absent; later consumers decide whether evidence supports an answer or abstention.

The [storage and cache decision](../../.scratch/phase1-preprocessing/issues/18-how-are-phase-1-data-and-caches-stored-and-invalidated.md) owns physical storage and invalidation; the [resource-budget decision](../../.scratch/phase1-preprocessing/issues/19-how-are-phase-1-resource-budgets-selected-and-verified.md) owns measured limits; the [quality decision](../../.scratch/phase1-preprocessing/issues/12-how-is-the-train-sample-check-for-preprocessing-quality-buil.md) owns evaluation and thresholds. This contract does not prescribe later-phase prompts, model choice, business-rule application or answer generation.

### 3.10 Storage and cache lifecycle

Decision record: [How are Phase 1 data and caches stored and invalidated](../../.scratch/phase1-preprocessing/issues/18-how-are-phase-1-data-and-caches-stored-and-invalidated.md).

Decided with the driver and confirmed as a whole on 2026-11-08. This is a Phase 1 spec decision, not an implementation or a claim that an end-to-end benchmark has selected an optimal stack.

#### Default representation and lifetime

- Use a run-specific directory under `/tmp`; reuse compatible results across questions within that run, without depending on persistence between runs. `/data` remains read-only and the original files remain accessible. Cache loss requires recomputation, not loss of source evidence.
- Use DuckDB as the internal database for catalog, source references, operation states, coverage, issues, artifact manifests, lookup indexes and suitable table-shaped derived data and structural joins. Use optional scoped Parquet artifacts. These physical defaults do not require all sources to become relational tables or all content to be materialized. Keep non-tabular evidence in DuckDB where suitable or in structured artifacts; disclose representation limitations and retain source access. SQLite remains a supported input format, not the internal database. DuckDB performance for this workload remains to be measured.
- Build artifacts and indexes incrementally and on demand; do not require a complete startup index or physical copy of every cell. Search keys retain original values and source occurrences or scopes. Index coverage and search coverage remain distinct. Question representations and entity-search results may be cached per compatible request; they are reproducible derived data, not final answers or certainty. More specialized retrieval structures require evaluation.
- A single process owns the read-write DuckDB database and coordinates metadata writes; serialize conflicting index operations as needed. Preparation tasks may run in parallel within configured limits, write separate temporary artifacts, and hand them to the coordinator for publication. This does not assume any later phase or mandate a multi-process architecture.

#### Identity and invalidation

- Identify a source by its business-relative path and a content fingerprint, with source-unit and row/column or record location where available. Compute hashes incrementally and on demand; path, size or modification time alone cannot establish compatibility. Do not reuse a cache until its required dependencies have been verified. Preserve attribution limitations and duplicate multiplicity.
- Each artifact records its actual input fingerprints, relevant configuration and implementation/reader versions, transformations and dependencies on other artifacts. Include model or dictionary revisions and relevant settings when used. An input, dependency or relevant configuration change invalidates its dependent artifacts and cursors, not unrelated ones. If dependencies or compatibility cannot be established, treat the entry as incompatible.
- Include question content, as-of date, rulebook or calendar fingerprints only where the operation depends on them; changing a dictionary invalidates dependent question and search results, not unrelated source artifacts. This does not remove the requirement to read the split's rulebook at runtime. Cursors are valid only for compatible inputs and configuration; invalid or evicted state is reported, never silently restarted or marked complete.

#### Publication, failure and limits

- Write artifacts in temporary locations, validate completion, then publish them with metadata. A filesystem artifact and DuckDB transaction are not one atomic transaction: the implementation must reconcile interruptions and orphaned files so consumers never mistake an incomplete artifact for a completed one. Partial results are usable only when explicitly marked partial with scope and a valid checkpoint; resume only after compatibility is verified, otherwise discard the partial work and recompute within budget.
- Report corrupt cache, read/write failures and exhausted temporary storage by affected scope. Fall back to source reading or recomputation if resources permit; otherwise return partial or failed status while allowing independent work to continue. Failures do not imply an empty source or `unanswerable`.
- Enforce a configurable temporary-storage limit accounting for DuckDB database and WAL, spill files, Parquet, temporary and partial files, and artifacts. Evict reproducible artifacts not pinned by active operations using least-recently-used order with a stable tie-break; do not remove in-use artifacts. Update metadata and invalidate affected cursors. If sufficient space cannot be freed, report the resource limit. Concrete limits and operational measurement belong to [How are Phase 1 resource budgets selected and verified](../../.scratch/phase1-preprocessing/issues/19-how-are-phase-1-resource-budgets-selected-and-verified.md).
- Verify dependency changes and scoped reuse, stale cursors, interruption during publication, corruption, storage exhaustion, eviction, and repeatability for identical input/configuration. Measure the impact of wall-clock cutoff on reproducibility; do not promise identical outcomes under different cutoffs. Runtime, memory, storage and full workload benchmarking remain for the resource-budget decision.

#### Evidence and limits

SQLite's [WAL documentation](https://www.sqlite.org/wal.html) describes concurrent readers with one writer; [DuckDB concurrency documentation](https://duckdb.org/docs/1.4/connect/concurrency) states that automatic multi-process writes are not supported. DuckDB can [query Parquet directly](https://duckdb.org/docs/1.4/guides/file_formats/query_parquet). A local exploratory probe on 56,501 values from one train CSV column measured median seven warm exact lookups of 0.020 ms in SQLite and 0.290 ms in DuckDB, and length-filter scans of 0.865 ms and 0.482 ms respectively. This is one machine, column and synthetic access pattern, not an end-to-end or representative benchmark; Python row-wise loading was not a fair ingest comparison. The DuckDB-first design is a user decision, subject to appropriate measurement, not proof of overall superiority. The earlier SQLite/DuckDB comparison is exploratory and does not select the storage architecture.

### 3.11 Resource budgets

Decision record: [How are Phase 1 resource budgets selected and verified](../../.scratch/phase1-preprocessing/issues/19-how-are-phase-1-resource-budgets-selected-and-verified.md).

Decided with the driver and confirmed as a whole on 2026-11-08. This is a specification for selecting and verifying budgets, not an implementation, benchmark result or selection of numeric limits.

#### Allocation and enforcement

- The six-hour wall-clock limit belongs to the complete run, including initialization, model loading, preparation, question-time work and output. Configure separate limits for Phase 1 startup and on-demand operations, memory, temporary storage and concurrency within that shared limit. Reserve configurable time for finishing and writing answers and logs; do not assume a later-phase implementation or allocate the entire run to Phase 1. The approximately 40 seconds per question obtained by dividing six hours by 500 is not a measured Phase 1 budget.
- Track the overall deadline using a monotonic clock. Bound startup separately and give each on-demand operation a child budget no greater than the remaining time. Near the deadline stop accepting new preparation work and use the configured reserve for completion and output. Process questions in stable input order, bound costly work so later questions can make progress, and reuse compatible published cache entries. This is an orchestration requirement, not a prescribed later-phase concurrency design.
- Limit concurrent tasks and controllable memory use, including query-engine settings where supported. Account for DuckDB database and WAL, spill files, Parquet, temporary, partial and other artifacts in the configured `/tmp` quota, and check actual free space. Apply the storage decision's safe eviction and publication rules. A process-level configuration is not a guaranteed hard cap on total RAM when underlying libraries cannot enforce one.
- At a limit, stop at a safe boundary and return the actual operation state, examined and unexamined scope, reason, truncation and continuation information where valid. Use source access or recomputation only if resources permit. Preserve independently usable evidence and continue other work when possible; an unread scope is not empty and resource failure does not establish `unanswerable`. The consumer decides whether sufficient evidence remains or abstention is appropriate. Flush each final answer promptly and retain the required per-question logs.

#### Selecting and measuring limits

- Do not invent numeric budgets or claim readiness before measurements. Develop limits on train and self-generated workloads, allowing for observed variability and headroom; record trial values as provisional. Lock the selected configuration before the corresponding evaluation. Public-test timing and resource measurements are operational checks under the official rules; do not collect test answers or fit quality thresholds on public/private test data.
- Benchmark Phase 1 independently across startup, on-demand source reads, index and view creation and retrieval, cache hits and misses, eviction and rebuild. Include small and large inputs, multi-sheet and irregular sources, resource exhaustion and partial work. Measure the selected DuckDB/Parquet stack and its full temporary footprint; the earlier local lookup probe is exploratory, not a representative production benchmark.
- Once an answering pipeline exists, measure the complete container run from startup through final output, including model load, all preparation, reasoning, answer and log writes. A Phase 1 benchmark alone does not establish that the full run fits six hours. Use repeated runs where feasible and record hardware, environment, versions, input scale, workload, configuration, order and run count.
- Report total and startup time, operation timings and per-question time distribution, completed answers over time, peak RAM and `/tmp`, actual concurrency, cache hits/misses, evictions and limit events. Report unfinished scopes, failures and run-to-run variation alongside averages. Interpret results against the workload and measurement environment; target-hardware validation remains pending until available.

#### Reproducibility

- Prefer deterministic work units and stable ordering for cutoffs, fixed configuration and compatible cache behavior. Repeat identical-input runs and compare answers, coverage, order and interrupted operations. Wall-clock deadline enforcement remains a safety boundary and may vary between runs; disclose and investigate differences rather than promise identical results across different cutoffs.
- On train, assess the resulting PA variation using the official matching rules and the organizer's reproducibility requirement of |PA(uploaded) − PA(re-run)| ≤ 0.03. Check output and coverage differences as well: matching PA alone does not prove identical processing. The final submission must also be checked in the actual offline environment when available.

The [official Docker guide](../00_reviews/Official_competition_rules.md) defines the six-hour limit, incremental output, logs, target hardware and reproducibility requirement. [Evaluation](../00_reviews/Official_competition_rules.md) defines scoring. Quality sampling and thresholds remain governed by [the train-sample quality decision](../../.scratch/phase1-preprocessing/issues/12-how-is-the-train-sample-check-for-preprocessing-quality-buil.md); storage and invalidation remain governed by [the storage decision](../../.scratch/phase1-preprocessing/issues/18-how-are-phase-1-data-and-caches-stored-and-invalidated.md).

### 3.12 Quality evaluation

Decision record: [How is the train-sample check for preprocessing quality built](../../.scratch/phase1-preprocessing/issues/12-how-is-the-train-sample-check-for-preprocessing-quality-buil.md).

Decided with the driver and confirmed as a whole on 2026-11-08. This specifies evaluation, not an implemented pipeline or measured quality.

#### Design and boundaries

- Use two complementary layers: contract checks for source access, preservation, provenance, coverage, truncation and failure reporting; and labeled quality evaluation of structural and typed interpretations, question normalization, entity links, relationships and access to evidence. Successful loading or completed coverage alone does not establish semantic correctness.
- Evaluate both branches and their interaction. For a sampled question, assess whether a consumer can discover and access sufficient source evidence under declared scope and budget; Phase 1 need not apply business rules, resolve relative time or produce the final answer. Measure end-to-end answer quality, abstention and runtime only when a runnable later-phase pipeline exists.

#### Splits, sampling and labels

- Divide train by business, using six of the 30 businesses as held-out evaluation businesses, drawn from the 16 businesses outside all used samples listed in §3.0 and selected deliberately for diverse business and source structures. Within each, sample ten questions randomly using a fixed seed: 60 questions initially. Record business selection criteria, seed, manifests, question selection and probabilities where applicable. Report results per business; do not treat deliberately selected businesses as a random population sample. This is a feasibility starting point, not proof of generalization or sufficient evidence about rare errors. Record any necessary adjustment before seeing results.
- Use the remaining businesses for development. Supplement the random question sample with deliberately selected difficult train cases and independently reported self-generated fixtures, covering the edge cases required in this section and in §3.2–3.8. Do not extrapolate prevalence from targeted cases or synthetic fixtures. Use train and self-generated data only for rules, prompts, thresholds and quality evaluation. External dictionary sources (§3.6) may supply candidate entries only, which are then validated on train or self-generated data.
- Keep held-out business labels out of rule, prompt and threshold development. If held-out findings guide changes, record that the set has become development data and reserve a different unseen set for final assessment; if none remains, explicitly report the limitation. Never fit on public/private test answers or collect them.
- Derive labels from train questions, the train rulebook and relevant source evidence. Record source positions, valid interpretations, alternatives, transformations, uncertainty and reasons; `answers.jsonl` helps check final answers but is not a source of structural, provenance or entity-link labels by itself. Mark unresolved labels and exclude them from applicable denominators while reporting their counts.
- For question-level evidence, label one or more identified sufficient evidence sets, including source regions, values and relationships when known. A question passes when a consumer can discover and access at least one sufficient set within declared scope and budget. Score only when sufficiently certain; record whether the enumerated sets may be incomplete and review alternative valid evidence found by the system.
- Independently review (as defined in §3.0) at least 20% of labels, including ambiguous cases and some randomly selected cases; record disagreements, adjudication and unresolved cases. Add synthetic fixtures with known structure for rare cases, including Excel 1904 dates, code collisions and join multiplication; report them separately.

#### Measures and comparisons

- Report counts, denominators, unresolved labels and results by sample group and business, with suitable uncertainty intervals and caution for small counts. Do not collapse distinct measures into one score.
- Check original access, values, row/sheet references, duplicate multiplicity, exclusions and merges, explicit interpretation selection, provenance, coverage, partial failure and truncation reporting. Check relationships and optional joins for missing or wrongly preferred candidates, composite keys, unmatched and duplicate rows, collisions and multiplication.
- Measure valid-candidate recall, wrong preferred interpretations and appropriate preservation of ambiguity for structural regions, headers, row roles, number/date readings, column roles and relationships. Cover mixed locales, percent scaling, Excel date systems, incomplete or invalid dates, times and code/name collisions. Distinguish mistakes from unread or failed scope and resource limits.
- Measure entity/code/number preservation, useful dictionary expansions and Telex/VNI repairs versus corruption of valid words, names and codes, and ambiguity handling. For entity linking measure candidate recall at declared k, rank, wrong preference, source provenance, index and search coverage and truncation. Measure question-level evidence accessibility against the labeled sufficient sets.
- Compare source-on-demand, rule-only and optional model-assisted structural approaches when available; for question normalization and linking also compare unchanged questions and exact/NFC retrieval. Use the same labeled cases and disclose comparable scope, budgets and settings. Report preparation and retrieval time and memory where feasible, plus downstream answer impact when a runnable pipeline exists. Model assistance is not a default without measured benefit and must obey offline, model-budget and runtime constraints.

#### Acceptance and handoff

- Treat any verified contract violation in the check as a blocker for the affected scope until corrected or explicitly recorded; a clean sample does not prove absence of defects. Quality metrics and model-benefit thresholds have no defensible numeric value yet. Select them using development data and baseline evidence, then lock them before held-out assessment; report small samples and uncertainty.
- The Phase 1 spec may be completed with this evaluation design before implementations, numeric quality gates or measured results exist. It must state these are pending, not claim quality has been achieved. The separate structural experiment performs measurements when its prerequisites exist; resource-budget selection and later-phase answer evaluation remain separate.

### 3.13 Normalization model evidence and handoff

Decision record: [Measure whether a small normalization model beats rules alone](../../.scratch/phase1-preprocessing/issues/13-measure-whether-a-small-normalization-model-beats-rules-alon.md).

**Scope resolution, confirmed by the user:** retain the Phase 1 spec destination; do not build a full normalizer implementation as part of this map. The full model-versus-rules measurement is deferred until a runnable rule-and-dictionary normalizer exists. This section records that scope boundary and the exploratory evidence, **not** completion of the originally proposed full experiment or a model adoption decision.

**Gate.** Rules and dictionary are the baseline. A separate normalization model is admitted only if it has under 1B parameters and the protocol below shows a benefit that justifies its share of the 15B budget. No model is admitted today. A model is *eligible* for comparison once its exact weights, source, revision, release date before 26 October 2026 and licence are verified, it runs offline, and all inference models together fit 15B.

**Pilot evidence (exploratory, train-only, no adoption).** The candidates were `nrl-ai/vn-spell-correction-small` (131,603,038 Hub-reported parameters) and `nrl-ai/vn-diacritic-vit5-base` (225,950,976 parameters). One nonblind reviewer judged 12 randomly selected questions from previously inspected samples per condition. Meaning was preserved in 12/12 outputs for the two-rule baseline, 8/12 for spell and 5/12 for diacritic; protected spans were preserved in 12/12, 10/12 and 9/12. A 60-question QA feasibility run gave PA −0.2667 raw, −0.2167 two-rule, −0.2500 spell and −0.1167 diacritic, but used an online remote model that exceeds the parameter budget and is not reproducibly pinned, so it is not evidence about offline inference and cannot isolate normalization. Mean local Mac CPU inference was 93 and 158 ms per question with process peak RSS of 881 and 1,131 MB; these are not target-hardware measurements.

The two candidate models and their pinned provenance, licences, local resource measurements, exploratory downstream QA and limitations are documented in [the pilot](../04_experiments/00_normalization_pilot.md), [QA results](../04_experiments/04_qa_batch_results.md), and [human review](../04_experiments/07_human_review_pilot.md). The one-reviewer pilot and post-hoc gate raise preservation concerns, but use an incomplete baseline and previously inspected samples; they do not establish held-out benefit, a numeric acceptance threshold or generalization. Reference normalized questions are specified in §3.15; they are distinct from the 42 existing categorical output annotations, and the independent-review and uncertainty requirements in the resolved train-sample evaluation decision remain applicable.

After implementation, freeze the full baseline and candidate revisions; select train-only development-based thresholds and a fresh business-held-out sample before inspecting it; collect source-grounded normalization and protected-span labels, including independent review and unresolved alternatives; then compare unchanged, rules and eligible models on identical cases. Report useful corrections, meaning/entity/code/number corruption, coverage and uncertainty, time/memory and summed inference-model parameter budget. Measure downstream quality when a runnable later-phase pipeline exists; no later-phase implementation is assumed. Measure resources on the target environment when available. Keep test answers out of development and inference offline.

### 3.14 Model-assisted structural interpretation: status and handoff

Decision record: [Measure whether model-assisted structural interpretation improves the pipeline](../../.scratch/phase1-preprocessing/issues/20-measure-model-assisted-structural-interpretation.md).

**Status: deferred, results pending.** The user chose on 2026-11-08 to defer the full experiment beyond this spec effort. No structural comparison, model eligibility assessment, end-to-end impact or resource benchmark has been performed. There is no source-preserving rule-only baseline, no reviewed structural labels and no selected suitable model. Model-assisted structural interpretation stays optional and is not the default without adequate measured evidence.

**Handoff, once a suitable implementation exists.** Develop and freeze comparable source-on-demand, rule-only and model-assisted conditions and budgets. Use train and self-generated fixtures, a fresh business-held-out sample where feasible, source-grounded labels with independent review, and thresholds locked on development data before held-out assessment. Compare source and value preservation, region and header candidates, row roles, sheet relationships, wrong exclusions and merges, provenance and resource use on the same cases, recording unresolved labels, scope, coverage and failures. Before use, verify model suitability and exact weights, source, revision, release date and licence, the 15B total and offline execution. Prefer reuse of an appropriate main inference model, but do not select one merely to run the experiment. Add answer quality including abstentions and total runtime once a runnable answering pipeline exists.

### 3.15 Reference normalized questions

Decided with the driver on 2026-11-09. This adds a development-time deliverable: a set of [reference normalized questions](../../CONTEXT.md) produced by an AI agent from train questions and reviewed by a human. It changes no inference behavior and does not assert that any record has been generated or reviewed.

#### Purpose and generator

- The references serve as development data for question normalization (§3.6–3.7), as normalization labels for the comparison in §3.13 once reviewed under §3.12, and as supervised fine-tuning data for a separate project normalization model.
- The generator is a development-only Python LangChain pipeline using OpenRouter's free router or an explicitly selected `:free` model. This supersedes the earlier OMP-agent choice. It is a research tool outside the submitted solution: it is not packaged in the image or called by `predict.sh`, so it does not count toward the 15B inference budget, and this process makes no offline claim. Offline execution remains mandatory for inference only. Free providers can retain submitted prompts and outputs; check their data policies before sending competition data.
- A model fine-tuned on the references is an inference model if it is packaged and used at inference; it must then meet §2, the official model rules and the §3.13 normalization-model gate in full.
- The generator is hosted and not reproducible. For each run, record the pipeline, the model identifier reported by the provider, the date, available settings, the exact instructions given and the raw responses, as the [Docker guide](../00_reviews/Official_competition_rules.md) §8 requires for non-reproducible generated data. Records used for training are packaged under `/code/training_code/` with their generation logs and `data_manifest.json` entries.

#### Inputs and exposure

- Input is the train questions only. The agent may consult the train rulebook and the same business's train sources and README as evidence, consistent with §3.12; `answers.jsonl` is not a source of normalization labels by itself.
- By project decision (2026-11-09), the generator processes every train question, including the six businesses in the [holdout manifest](../04_experiments/08_phase_1_evaluation_holdout.md). Those businesses are therefore development data and the manifest is **retired**: a fresh-set evaluation claim (§3.12) requires a different unseen set, or an explicit statement that none exists. Generated references for them are not independent evaluation labels.
- Never generate references from public-test or private-test questions. Business identifiers select data for this deliverable only and never select runtime logic.
- The development generator may process every train question or a selected set of businesses; either selection follows the order in the train question file. Completed records must survive interruption and resume without regenerating them. Ordered fallback is limited to the configured free model selectors, and the actual model used is recorded per proposal.

#### Normalization content

A reference preserves the question's meaning and applies only Unicode normalization and supported teencode or Telex/VNI readings, consistent with §3.6–3.7. It does not alter a name, code or number unless source evidence supports the reading (§3.8), and it does not resolve relative time, apply business rules or add information absent from the question; those belong to later phases.

#### Record format

One UTF-8 JSONL record per question. Records contain competition-derived text: keep them in a git-ignored location and never commit them.

| Field | Content |
|---|---|
| `id`, `business_id` | Train question identifiers |
| `raw_text` | The exact question text from `questions.jsonl` |
| `proposed_text` | The primary normalized text, or `null` when no single reading is supportable |
| `alternatives` | Other acceptable normalized texts; may be empty |
| `unresolved` | Uncertain spans as `{start, end, reason}`, with 0-based, end-exclusive code-point offsets into `raw_text`; non-empty when `proposed_text` is `null` |
| `generation` | Agent, model identifier, run identifier, date, and references to the stored instructions and raw response |
| `review` | `status`, `reviewer`, `reviewed_at`, `notes` |
| `independent_review` | `null`, or `reviewer`, `outcome` (`agree`, `disagree`) and `adjudication` |

#### Status and review

- Every agent output starts with `review.status` `unreviewed`. Only a human reviewer changes it, to `accepted` (proposal kept), `revised` (reviewer edited it), `rejected` or `unresolved`. Agent or model review never changes the status and does not count as review.
- The human who accepts or revises a record is its labeler in the sense of §3.0, so independent review requires a different person. Records used as evaluation labels need §3.12's independent review of at least 20% of labels, including ambiguous and randomly selected cases, with disagreements and adjudication recorded. If no second person is available, report independent review as not performed.
- Fine-tuning data contains only `accepted` and `revised` records. Keep `unreviewed`, `rejected` and `unresolved` records separately with their status for later review. Report counts by status and business.

## 4. Implementation guidance

This is a behavioral contract, not executable code; the driver approved omitting the template's sample-code section because no implementation exists yet. Implement the logical operations and their evidence-bearing results in §3.9 behind the storage defaults in §3.10. Use the bounded work and failure behavior in §3.11 throughout. No model, numeric budget, final acceptance threshold or later-phase interface implementation is selected by this document.

## 5. Risks and edge cases

Irregular or multiple tables, hidden material, formulas without cached values, mixed numeric and date formats, ambiguous names, duplicate rows and schema drift must remain inspectable. Wrong exclusions or joins can corrupt answers even when a derived view runs successfully. Resource limits can yield incomplete coverage, and a completed scoped operation does not prove semantic correctness or exhaustive recall. The detailed mitigations and validation protocols are in §3.

| Risk | Consequence | Mitigation |
|---|---|---|
| A repair or expansion rewrites a name or code | Entity lookup fails or the question changes meaning | Promote only through `refine_question` with completed coverage (§3.0) |
| A consumer treats an empty search as absence | Wrong `unanswerable` scores −1 | Coverage reports scope; only a later phase decides (§3.0, §3.9) |
| An exclusion, merge or join is applied without validation | Silently wrong totals | Preferred gate and `validation_required` (§3.0) |
| Reusing an already inspected business as held-out | Overstated quality | All three used samples are listed and excluded (§3.0) |
| The XLSX metadata pass exceeds its budget | Missing hidden, merged or format evidence | Report `partial`; value reads remain available (§3.0) |
| Wall-clock cutoffs differ between runs | PA difference between runs | Deterministic limits first; measure cutoff effects (§3.11) |
| Generated references or fine-tuning data are reused as independent evaluation labels | Overstated normalization quality | All train businesses are development data (§3.15); evaluate on a separately selected unseen set or disclose that none exists |

## 6. Acceptance checklist

- [ ] Implement the source-first and question contracts, explicit selection, provenance, uncertainty, scoped coverage, failure and continuation behavior in §3.1–3.9.
- [ ] Verify cache dependencies, publication recovery, eviction, source fallback and resource-limit behavior in §3.10–3.11.
- [ ] Execute the train-only and synthetic evaluation protocol and report sample, labels, baselines, errors, coverage and agreed thresholds in §3.12; loading files alone is insufficient.
- [ ] Measure model alternatives only under their stated gates; report the pilot and outstanding work in §3.13–3.14 and do not claim model adoption.
- [ ] Produce reference normalized questions under §3.15: generation provenance recorded, human review status per record, and a fine-tuning set of reviewed records only; report counts by status and business.
- [ ] Measure the full offline run and cutoff reproducibility on appropriate hardware, including model loading, preparation, outputs and logs; numeric budgets and target-hardware results are pending.
- [ ] Load every train and public-test file through the catalog and report failures and unsupported sources by scope. This is an operational check: no labels, rules or thresholds come from public-test data.
- [ ] Verify log records, fixed defaults in `predict.sh`, model declarations and `data_manifest.json` entries against §2 and §3.0.
- [x] Obtain human review of this draft before closing the assembly ticket (driver, 2026-11-08).

### 6.1 Required tests

| Area | Tests | Spec |
|---|---|---|
| Source access | Blank, duplicate, banner, footer and outside-candidate cells readable; hidden and formula metadata reported or disclosed; 1-based positions agree across readers | §3.0–3.2, §3.9 |
| Failures | Corrupt or unsupported file isolated by scope; independent sources still usable; failure never reported as empty; SQLite source with WAL read as a complete snapshot without writes to `/data`, mixed storage types preserved or failure reported | §3.1, §3.9 |
| Number and date | Locale ambiguity, `55k`, `1tr2`, percent text versus format, 1900 and 1904 serials, invalid, partial and yearless dates, code collisions, no silent zero | §3.3 |
| Structure | Multiple tables per sheet, multi-row and duplicate headers, group totals, schema drift, absent column versus empty cell | §3.2 |
| Relationships | Composite keys, duplicates, unmatched rows, normalization collisions, multiplication warning, no conversion applied | §3.5 |
| Question order | The §3.0 order; number expressions versus VNI digits; raw span mapping; no promotion by `prepare_question` | §3.0, §3.6–3.7 |
| Promotion | Blocked under `partial`, `failed` or `not_started` coverage and on a significant conflict; allowed only with a qualified rule | §3.0 |
| Entity links | Leading zeros, identical values in different places, truncation reporting, completed search with no candidates | §3.8–3.9 |
| Preferred gate | Default none; `validation_ref` null without a gate; `validation_required` for exclusion views and joins | §3.0 |
| Cursors and cache | Invalid and evicted cursors, dependency invalidation, publication interrupted, corruption, storage exhaustion, stable LRU order, single hash per run | §3.0, §3.10 |
| Limits | Budget stops at a safe boundary with accurate coverage; later questions still progress; deadline reserve honored | §3.11 |
| Boundary | No as-of prefilter, cancellation, revenue or conversion logic in Phase 1; rulebook returned unparsed; no branching on identifiers | §2, §3.0–3.1 |

> [!INFO] **Agent Attribution**
> Compiled by **Codex (GPT-6)** on 2026-11-08 from the linked decisions and official challenge documents.
> Reviewed and revised by **Claude Code (Claude Opus 5.5)** on 2026-11-08, adding §3.0, §3.14 and §6.1 from the driver's decisions.

> Reviewed and updated by **Codex (GPT-6)** on 2026-11-08: DuckDB-first storage and review corrections, confirmed by the driver.

> Updated by **Claude Code (Claude Opus 5.5)** on 2026-11-09: added §3.15 reference normalized questions from the driver's decisions.
> Updated by **OpenAI Codex (openai-codex/gpt-6.1-terra)**: replaced the OMP generator requirement with the driver's development-only OpenRouter free-model pipeline decision.
