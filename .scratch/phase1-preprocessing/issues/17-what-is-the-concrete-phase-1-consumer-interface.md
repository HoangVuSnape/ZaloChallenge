# What is the concrete Phase 1 consumer interface

Type: grilling
Status: resolved
Blocked by: 06, 07, 08, 11, 15, 16
Map: [map.md](../map.md)

## Question

What exact Phase 1 interface should entity linking and later phases consume? Specify operations and data shapes for the business data catalog, source and interpreted reads, incremental retrieval, source references, interpretation alternatives, evidence coverage and failures. Make source-versus-interpretation selection explicit; keep access to original values independent of guessed roles and avoid a universal business schema. Decide the interface without prescribing later-phase prompts or reasoning. HITL.

## Related decisions

Make the capabilities and guarantees in [What is the business-data preparation contract](15-what-is-the-business-data-preparation-contract.md) concrete, while incorporating the results of [How does entity linking map question phrases to exact data values](11-how-does-entity-linking-map-question-phrases-to-exact-data-v.md) and [How are lookup and unit-conversion tables represented](16-how-are-lookup-and-unit-conversion-tables-represented.md).


Represent source-grounded structural candidates and alternatives, their examined scope, excluded rows, sheet-to-column mappings and validation evidence as decided in [How are header rows, banners, footers and multi-sheet workbooks handled](06-how-are-header-rows-banners-footers-and-multi-sheet-workbook.md). Support bounded requests for further source regions without prescribing later-phase prompts or a model choice.

Make the source-linked number/date candidates, units, evidence, assumptions, statuses, alternatives, examined scope and on-demand access in [How are Vietnamese numbers and dates parsed](07-how-are-vietnamese-numbers-and-dates-parsed.md) available without treating incomplete parsing as complete data.

Represent optional column-role candidates, complementary and competing interpretations, role kind and entity/event context, scoped evidence, structural dependencies, processing coverage and failures as decided in [What is the column-role vocabulary and its assignment rules](08-what-is-the-column-role-vocabulary-and-its-assignment-rules.md); source access must not depend on those hints.

The entity-linking decision requires access to original spans and source occurrences, matching evidence and alternatives, ranking-score meaning, indexing and search coverage, truncation and failures, plus a bounded way to request more candidates. Specify concrete operations and shapes here.

## Answer

Decided with the driver and confirmed as a whole on 2026-11-08. This is an internal logical contract, suitable for an in-process Python API; it does not require a network service or choose a storage technology. Names and signatures below are conceptual, not a requirement for positional arguments or asynchronous execution. Phase 2 and later consumers are not assumed to exist yet.

### Operations and scope

- `get_catalog(business)` inventories discovered files, README accessibility, source units, candidate tables and available interpretations, with preparation states and unknowns. `read_readme(business)` accesses the original business README and reports limitations.
- `list_candidates(scope, kind)` lists known structural, value, column-role, relationship and view candidates; it does not imply exhaustive generation. `request_interpretations(scope, kinds, budget)` requests bounded additional work.
- `read_source(source_ref, region, page)` reads source content independently of guessed roles or table boundaries. `read_view(view_id, region, page)` explicitly selects a particular interpreted view. There is no implicit best-cleaned-table mode.
- `prepare_question(question)` returns the question representation. `search_entity_links(question_ref, scope, budget)` returns source-grounded link candidates; another bounded request can expand its scope or methods.
- `get_operation(operation_id)` inspects progress and `continue_operation(operation_id, cursor, budget)` continues the same defined work. Pagination retrieves more results from the same operation; a request for additional source scope or methods is a new operation. The implementation need not make every operation asynchronous.

Requests identify the business and relevant source scope; question preparation takes a separate question record. The business identifier locates input and never selects business-specific logic. Requests specify applicable limits, including result count and work budget. Results disclose truncation, selection criteria, limits reached and continuation information. A cursor is valid only with compatible inputs and configuration; an invalid cursor is reported, not silently restarted or treated as complete. Concrete budget values and cache policy belong to their own tickets.

### Shared result and references

Each operation returns `items`, `coverage`, `issues`, and continuation information when applicable. Coverage identifies the operation and requested, examined, unexamined, incomplete and failed source scopes as applicable. Its processing state is `not_started`, `completed`, `partial` or `failed`; completion is limited to the declared scope and does not certify semantic correctness or recall. An empty completed search means no candidates were returned within that scope, not that the required information is absent. Indexing and retrieval coverage are reported separately when relevant.

`SourceRef` identifies a business-relative path, source-unit kind and identifier (such as a sheet or SQLite table), plus region, row and column positions or record identifier when available. Distinguish duplicate columns by position and preserve duplicate rows. References are stable for the same inputs and relevant configuration. Where unique attribution is unavailable, disclose the limitation rather than inventing a key. Derived items may refer to multiple source locations.

Source reads return original values, locations and available reader metadata, including hidden status, formula, cached value and cell format where accessible; disclose unsupported or unavailable information. Preserve access to blanks, banners, headers, footers, duplicates and content outside candidate tables. Retain access to the original file when the reader cannot represent part of it.

### Interpretations and views

Each interpretation has an identifier, kind, subject references, proposed content, interpretation status, supporting and conflicting evidence, assumptions, alternatives, coverage and structural dependencies where applicable. Processing status is separate from interpretation status: a completed operation may leave an interpretation unknown or ambiguous. Distinguish an unprocessed value, empty value, read failure and parse failure; a preferred candidate remains a hypothesis. Do not require an unsupported numerical confidence score.

Kind-specific content includes structural regions and header cells, row-role and exclusion evidence, sheet-to-column mappings and validation evidence; number/date values, types, units or granularity, transformations and alternatives; role kind and entity/event context; and relationship columns, matching transformations, collisions, scoped matched/unmatched counts, nulls and duplicates. Distinguish sampled from complete scoped statistics. Preserve missing and conflicting conversion factor or direction candidates without applying unit-conversion semantics.

An explicitly selected view exposes source references for contributing rows or values, covered and unexamined sources, mappings, transformations and exclusions with reasons and evidence. A combined view distinguishes absent columns from empty cells. An optional structural join preserves every matching pair and source-row multiplicity, reports unmatched rows, nulls, duplicate keys and cardinality where examined, and warns about multiplication. Access to candidates and original sources remains available even when no view is supported.

### Questions and entity links

The question record retains `raw_text`, normalized and diacritic-free variants, transformation chains and alternatives, plus source-linked numeric, amount and absolute-date candidates. Preserve overlapping span interpretations and the original span. Relative-time resolution and runtime business rules remain in later phases.

Each entity-link candidate includes the original question span, relevant question variants and transformations, the original source value, occurrence references or their scopes, retrieval method, supporting and conflicting evidence, alternatives and any ranking score with its method and meaning. Preserve original codes and leading zeros. Grouping identical values is only a presentation choice and does not establish identity. A score is not automatically a probability of correctness. Report search and index coverage, truncation, selection criteria, failures and bounded expansion options; a complete scoped search does not prove semantic recall or `unanswerable`.

### Failures and boundaries

Isolate item- and scope-level failures where independent work can continue. `issues` identify affected scope, error category, diagnostic detail and whether continuation is possible when known. Distinguish unsupported or unreadable sources, resource limits and invalid cursors. Failed, partial or unstarted work is not evidence that data is absent; later consumers decide whether evidence supports an answer or abstention.

The [storage and cache decision](18-how-are-phase-1-data-and-caches-stored-and-invalidated.md) owns physical storage and invalidation; the [resource-budget decision](19-how-are-phase-1-resource-budgets-selected-and-verified.md) owns measured limits; the [quality decision](12-how-is-the-train-sample-check-for-preprocessing-quality-buil.md) owns evaluation and thresholds. This contract does not prescribe later-phase prompts, model choice, business-rule application or answer generation.
