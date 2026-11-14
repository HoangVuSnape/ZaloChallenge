# How does entity linking map question phrases to exact data values

Type: grilling
Status: resolved
Blocked by: 01, 02, 08, 15
Map: [map.md](../map.md)

## Question

How should phrases in a question be linked to candidate exact source values across independently structured business tables? Decide candidate sources and indexing, matching, scores, provenance, ambiguous links and the downstream contract; preserve the raw question and original values. HITL.

## Related decision

Account for the preserved original spans and uncertain expansion candidates from [What goes into the teencode dictionary and how are ambiguous tokens handled](09-what-goes-into-the-teencode-dictionary-and-how-are-ambiguous.md); entity protection cannot assume all names are already recognized.

Also consume the original spans, Telex/VNI repair alternatives and transformation provenance described in [How are Telex typing artifacts detected and repaired](10-how-are-telex-typing-artifacts-detected-and-repaired.md).

Consume source values independently of guessed column roles and report retrieval coverage, as required by [What is the business-data preparation contract](15-what-is-the-business-data-preparation-contract.md). Candidate selection, indexing, matching and scores remain decisions for this ticket.

Account for number and date candidates that may overlap with names or codes, retaining original question spans, source values and alternatives, as decided in [How are Vietnamese numbers and dates parsed](07-how-are-vietnamese-numbers-and-dates-parsed.md).

## Comments

### Round 1 — 2026-11-08

Agreed with the driver:

- Allow candidate retrieval from all accessible source values, including outside detected tables and columns without role hints; prioritize scopes with relevant evidence and expand within resource limits. Report examined, unexamined and failed scopes. Completion within scope does not prove all semantic matches were found.
- An entity link is a hypothesis connecting an original question span to a specific source value, with source location and question variants used for retrieval. Preserve occurrence locations or scopes; identical values across tables do not alone establish a shared business entity or join.
- Entity linking proposes and ranks candidates for later reasoning. Preserve plausible alternatives and evidence; neither the top result nor a single result establishes certainty. Later consumers may seek further evidence or abstain.

### Round 2 — 2026-11-08

Agreed with the driver:

- Generate retrieval candidates using complementary exact/NFC, case, punctuation/spacing, diacritic-free and supported teencode or Telex/VNI variants, potentially followed by bounded character/token similarity. Preserve source values and the matching method. Retrieval normalization is not the official answer-matching rule. Evaluate approximate matching and any thresholds on train or self-generated data; do not choose them without evidence.
- Search names and codes as source values, preserving original codes including leading zeros. Group identical values only for presentation, preserving occurrences. Propose name/code relationships only with scoped source or README evidence and competing possibilities; identical names or codes alone do not establish entity identity or a join.
- Search original question spans and relevant interpretation variants while retaining overlapping entity, number, date and code candidates. Link variants to the original span and transformation provenance; uncertain transformation chains do not become certain.

### Round 3 — 2026-11-08

Agreed with the driver:

- A ranking score may order candidates alongside explainable evidence, including match method, question variant and scoped table or column-role context, with conflicts visible. A ranking score is not automatically a correctness probability or a basis for a confident selection without appropriate evaluation.
- Bounded candidate lists disclose truncation, selection criteria and searched scope, and allow consumers to request more work within resource limits. Concrete budgets require measurement.
- Distinguish unstarted or incomplete searches, completed searches with no candidates within the declared scope, and failures. None alone proves missing data or `unanswerable`; even a complete scan may miss semantic matches.

### Round 4 — 2026-11-08

Agreed with the driver:

- Permit business- or source-scoped indexes to be built and reused incrementally or on demand. Search keys point back to original values and locations; expose failed and incomplete indexing. Do not require a copy of every cell or a complete startup index. Reuse only when source and relevant configuration remain compatible; the storage/cache ticket owns concrete policy.
- Evaluate on train and self-generated data: candidate recall and rank, incorrect preference, duplicate names, similar codes, missing diacritics, typing errors, uncertain variants, incomplete coverage, provenance, runtime and memory. Assess downstream answer impact where feasible. The evaluation ticket owns sampling, labeling, metrics and acceptance thresholds; the 60-question exploratory sample cannot set them.
- Source-grounded rules and retrieval are the foundation. A local model may propose or rank candidates only if evaluation shows its benefit justifies cost; it must not present invented values as source values. All inference models count toward the 15B parameter and overall runtime limits. This ticket does not select a model.

## Answer

Decided with the driver and confirmed as a whole on 2026-11-08.

- Retrieve candidate values from accessible source content independently of guessed table boundaries or column roles, prioritizing relevant evidence and expanding within resource limits. Report examined, unexamined, incomplete and failed scopes. A complete search within a scope does not establish semantic recall.
- An entity link is a hypothesis from an original question span to a specific original source value, with source locations, question variants, transformations and retrieval evidence. Preserve occurrences or their scopes. Group identical values for presentation only; identical names or codes do not establish identity, relationships or joins. Propose name/code relationships only with scoped source or README evidence and retain competing interpretations.
- Search names and codes, preserving original codes including leading zeros. Combine exact/NFC, case, punctuation/spacing, diacritic-free and supported teencode or Telex/VNI variants, with bounded character or token similarity where evaluated. Record the method; retrieval normalization is not the official answer matching rule. Search original spans and relevant variants; preserve overlapping entity, number, date and code interpretations and uncertainty in transformation chains.
- Return candidates and their supporting and conflicting evidence for later reasoning. A ranking score is not automatically a probability of correctness or sufficient grounds for selecting a link; role hints and README evidence remain scoped. Preserve plausible alternatives. When results are capped, report truncation, selection criteria and search scope, and permit additional work within limits. Distinguish unstarted, incomplete, completed-with-no-candidates and failed searches; none alone establishes `unanswerable`. Later consumers may inspect further evidence or abstain.
- Permit incremental, on-demand indexes by business or source scope, with keys pointing back to original values and locations. Report incomplete or failed indexing; neither complete startup indexing nor a physical copy of every cell is required. Reuse only for compatible inputs and relevant configuration; the storage/cache ticket owns the concrete policy.
- Source-grounded retrieval and rules are the foundation. Local model assistance may propose or rank candidates only when evaluation demonstrates benefit worth its cost; invented values must not be presented as source values. All inference models count toward the combined 15B parameter and runtime budgets; no model is chosen here.
- Evaluate using train and self-generated data: candidate recall and rank, incorrect preference, duplicates, similar codes, missing diacritics, typing errors, uncertain transformations, incomplete coverage, provenance, runtime and memory, and downstream answer impact where feasible. The quality ticket decides sampling, labels, metrics and acceptance thresholds. The existing 60-question convenience sample is exploratory and does not measure recall or justify thresholds.

Official [Evaluation](../../../docs/00_reviews/Official_competition_rules.md) specifies answer matching, including retained diacritics, while the [business-data preparation decision](15-what-is-the-business-data-preparation-contract.md) requires access to original values and retrieval coverage. These are constraints; the retrieval methods above are design choices awaiting evaluation, not measured performance claims. The [consumer interface](17-what-is-the-concrete-phase-1-consumer-interface.md) owns concrete operations and data shapes.
