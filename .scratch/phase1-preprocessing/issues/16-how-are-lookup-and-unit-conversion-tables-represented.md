# How are lookup and unit-conversion tables represented

Type: grilling
Status: resolved
Blocked by: 06, 07, 08, 15
Map: [map.md](../map.md)

## Question

How should Phase 1 expose lookup and unit-conversion sources and propose relationships to other tables? Decide whether and when it may produce structural joins or materialized views, how it preserves original sources, multiplicity, provenance and uncertain or conflicting matches, and how unresolved relationships remain visible. Do not assume universal keys or apply unit-conversion business semantics, which remain in Phase 2 under the runtime rulebook. HITL.

## Related decision

Work within [What is the business-data preparation contract](15-what-is-the-business-data-preparation-contract.md), including source access, uncertainty, coverage and provenance.

Respect the source-linked numeric candidates, units and unresolved interpretations in [How are Vietnamese numbers and dates parsed](07-how-are-vietnamese-numbers-and-dates-parsed.md); parsing a factor does not itself apply product unit-conversion semantics.

Respect the scoped, optional hints in [What is the column-role vocabulary and its assignment rules](08-what-is-the-column-role-vocabulary-and-its-assignment-rules.md): similar roles alone do not establish keys, joins, sheet compatibility, units or conversion semantics.


## Answer

Decided with the driver and confirmed as a whole on 2026-11-08.

- Phase 1 exposes lookup and conversion source candidates, including table regions and README statements, without requiring a universal schema or a dedicated table. Preserve original source access and provenance. Column roles, matching labels or values alone do not establish a relationship.
- Propose relationship candidates between source regions or columns, including composite columns where appropriate. Expose source references, supporting and conflicting evidence, alternatives, structural assumptions, examined scope and incomplete or failed work. Report the columns, match transformations tested, applicable README evidence, matched and unmatched rows and values, nulls and duplicates where examined. Distinguish sample statistics from complete scoped statistics; high overlap does not establish uniqueness or semantic identity. A preferred candidate remains a hypothesis and requires supporting evidence and a rule evaluated on train or self-generated cases.
- Allow exact and transformed string matches as candidates, retaining original values and the transformations. Report collisions introduced by normalization; do not infer identity from them.
- A consumer may explicitly choose an optional structural join or view when evidence supports it and its rule has been evaluated on train or self-generated cases. Record join conditions, assumptions, source references and coverage. Generate on demand or cache compatibly within resource limits. A view does not establish business meaning or apply conversion semantics. If evidence is insufficient, expose candidates and source access without selecting a join.
- Preserve every matching row pair and source-row multiplicity, including identical duplicate rows; do not silently select the first match or deduplicate. Expose unmatched rows, null and duplicate keys, cardinality and incomplete coverage, and warn of multiplication when aggregating. Preserve references to both source rows; disclose attribution limitations.
- Expose source-linked candidate product, unit, factor and direction interpretations, including numeric alternatives and explicit source evidence where available. Preserve missing, ambiguous or conflicting direction and factor interpretations; do not infer a default factor, choose a direction or calculate converted quantities in Phase 1. Phase 2 applies question-dependent conversion and the split's runtime rulebook.
- Evaluate relationship candidates and joins using train and self-generated cases, including omissions, incorrect preferred relationships, composite keys, duplicates, unmatched rows, normalization collisions, provenance and partial coverage. The quality ticket owns sampling, metrics and thresholds. Optional local model assistance may propose source-grounded relationships; it is not the default without measured benefit and remains within offline, parameter and time limits.

### Evidence and limits

The [official data rules](../../../docs/00_reviews/Official_competition_rules.md) require the split-specific runtime rulebook; the train rulebook describes product- and business-specific conversion and a base-unit default. Train README examples describe both dedicated conversion workbooks and conversion information in README or workbook contexts. These are examples, not prevalence estimates or guarantees for unseen businesses. No join algorithm, accuracy threshold or implementation is established by this decision.

## Comments

### Discussion — 2026-11-08

The driver agreed in successive rounds to source-first candidate representation; evidence-scoped relationship proposals; optional evaluated structural joins preserving multiplicity and reporting unmatched rows; explicit match transformations and collisions; deferring conversion semantics to Phase 2; and train/self-generated evaluation with optional measured model assistance. The driver confirmed the combined decision.
