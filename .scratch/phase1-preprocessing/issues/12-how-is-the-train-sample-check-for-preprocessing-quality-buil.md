# How is the train-sample check for preprocessing quality built

Type: grilling
Status: resolved
Blocked by: 06, 07, 08, 09, 10, 11, 15, 16, 17
Map: [map.md](../map.md)

## Question

How should train-only evaluation check both branches and their interaction: source preservation and row/sheet provenance, structural and typed interpretations, uncertainty, question normalization, entity-link candidates, and whether evidence needed by sampled questions remains discoverable and usable? Decide sampling, labels, metrics, baselines and acceptance thresholds; distinguish loading from semantic correctness. HITL.

## Related decision

Include entity/code/number preservation, ambiguity handling and usefulness of dictionary expansion on train questions, as decided in [What goes into the teencode dictionary and how are ambiguous tokens handled](09-what-goes-into-the-teencode-dictionary-and-how-are-ambiguous.md). Sampling, labels, metrics and thresholds remain for this ticket.

Also assess useful Telex/VNI repairs, corruption of valid words, preservation of entities, codes and numbers, and ambiguity handling, as specified in [How are Telex typing artifacts detected and repaired](10-how-are-telex-typing-artifacts-detected-and-repaired.md).

Assess original-source access, correct evidence-coverage reporting, partial failures, provenance and explicit interpretation selection as specified in [What is the business-data preparation contract](15-what-is-the-business-data-preparation-contract.md), incorporating the eventual lookup-table and consumer-interface decisions.


Also design the structural comparison and measures agreed in [How are header rows, banners, footers and multi-sheet workbooks handled](06-how-are-header-rows-banners-footers-and-multi-sheet-workbook.md): rule-only, model-assisted and source-on-demand baselines; held-out train businesses and self-generated cases where feasible; incorrect exclusions and merges, provenance, downstream quality and cost. The separate [model-assisted structural interpretation experiment](20-measure-model-assisted-structural-interpretation.md) performs measurements when the needed components are available.

Evaluate the number/date interpretation requirements in [How are Vietnamese numbers and dates parsed](07-how-are-vietnamese-numbers-and-dates-parsed.md), including missed candidates, wrong preferred readings, source/coverage preservation and cost on train or self-generated examples; cover mixed locale, percent scaling, both Excel date systems, invalid or incomplete dates, times and code/name collisions.

Evaluate column-role candidate omissions, incorrect preferred candidates, provenance and cost on train or self-generated cases, including ambiguous headers, conflicting README, numeric-looking codes and unfamiliar columns, as specified in [What is the column-role vocabulary and its assignment rules](08-what-is-the-column-role-vocabulary-and-its-assignment-rules.md).

## Related decision

Evaluate entity-link candidate recall and ranking, incorrect preference, source provenance, coverage and truncation, runtime and memory, and downstream impact where feasible, including the edge cases in [How does entity linking map question phrases to exact data values](11-how-does-entity-linking-map-question-phrases-to-exact-data-v.md). Decide the sampling, metrics and thresholds here.

## Related decision update — 2026-11-08

Include relationship and optional join evaluation, including missed and incorrectly preferred candidates, composite keys, duplicates, unmatched rows, normalization collisions, provenance, multiplicity and partial coverage, as decided in [How are lookup and unit-conversion tables represented](16-how-are-lookup-and-unit-conversion-tables-represented.md).


## Answer

Decided with the driver and confirmed as a whole on 2026-11-08. This specifies evaluation, not an implemented pipeline or measured quality.

### Design and boundaries

- Use two complementary layers: contract checks for source access, preservation, provenance, coverage, truncation and failure reporting; and labeled quality evaluation of structural and typed interpretations, question normalization, entity links, relationships and access to evidence. Successful loading or completed coverage alone does not establish semantic correctness.
- Evaluate both branches and their interaction. For a sampled question, assess whether a consumer can discover and access sufficient source evidence under declared scope and budget; Phase 1 need not apply business rules, resolve relative time or produce the final answer. Measure end-to-end answer quality, abstention and runtime only when a runnable later-phase pipeline exists.

### Splits, sampling and labels

- Divide train by business, using six of the 30 businesses as held-out evaluation businesses, selected deliberately for diverse business and source structures. Within each, sample ten questions randomly using a fixed seed: 60 questions initially. Record business selection criteria, seed, manifests, question selection and probabilities where applicable. Report results per business; do not treat deliberately selected businesses as a random population sample. This is a feasibility starting point, not proof of generalization or sufficient evidence about rare errors. Record any necessary adjustment before seeing results.
- Use the remaining businesses for development. Supplement the random question sample with deliberately selected difficult train cases and independently reported self-generated fixtures, covering the edge cases required in this ticket and its related decisions. Do not extrapolate prevalence from targeted cases or synthetic fixtures. Use train and self-generated data only for rules, prompts, thresholds and quality evaluation.
- Keep held-out business labels out of rule, prompt and threshold development. If held-out findings guide changes, record that the set has become development data and reserve a different unseen set for final assessment; if none remains, explicitly report the limitation. Never fit on public/private test answers or collect them.
- Derive labels from train questions, the train rulebook and relevant source evidence. Record source positions, valid interpretations, alternatives, transformations, uncertainty and reasons; `answers.jsonl` helps check final answers but is not a source of structural, provenance or entity-link labels by itself. Mark unresolved labels and exclude them from applicable denominators while reporting their counts.
- For question-level evidence, label one or more identified sufficient evidence sets, including source regions, values and relationships when known. A question passes when a consumer can discover and access at least one sufficient set within declared scope and budget. Score only when sufficiently certain; record whether the enumerated sets may be incomplete and review alternative valid evidence found by the system.
- Independently review at least 20% of labels, including ambiguous cases and some randomly selected cases; record disagreements, adjudication and unresolved cases. Add synthetic fixtures with known structure for rare cases, including Excel 1904 dates, code collisions and join multiplication; report them separately.

### Measures and comparisons

- Report counts, denominators, unresolved labels and results by sample group and business, with suitable uncertainty intervals and caution for small counts. Do not collapse distinct measures into one score.
- Check original access, values, row/sheet references, duplicate multiplicity, exclusions and merges, explicit interpretation selection, provenance, coverage, partial failure and truncation reporting. Check relationships and optional joins for missing or wrongly preferred candidates, composite keys, unmatched and duplicate rows, collisions and multiplication.
- Measure valid-candidate recall, wrong preferred interpretations and appropriate preservation of ambiguity for structural regions, headers, row roles, number/date readings, column roles and relationships. Cover mixed locales, percent scaling, Excel date systems, incomplete or invalid dates, times and code/name collisions. Distinguish mistakes from unread or failed scope and resource limits.
- Measure entity/code/number preservation, useful dictionary expansions and Telex/VNI repairs versus corruption of valid words, names and codes, and ambiguity handling. For entity linking measure candidate recall at declared k, rank, wrong preference, source provenance, index and search coverage and truncation. Measure question-level evidence accessibility against the labeled sufficient sets.
- Compare source-on-demand, rule-only and optional model-assisted structural approaches when available; for question normalization and linking also compare unchanged questions and exact/NFC retrieval. Use the same labeled cases and disclose comparable scope, budgets and settings. Report preparation and retrieval time and memory where feasible, plus downstream answer impact when a runnable pipeline exists. Model assistance is not a default without measured benefit and must obey offline, model-budget and runtime constraints.

### Acceptance and handoff

- Treat any verified contract violation in the check as a blocker for the affected scope until corrected or explicitly recorded; a clean sample does not prove absence of defects. Quality metrics and model-benefit thresholds have no defensible numeric value yet. Select them using development data and baseline evidence, then lock them before held-out assessment; report small samples and uncertainty.
- The Phase 1 spec may be completed with this evaluation design before implementations, numeric quality gates or measured results exist. It must state these are pending, not claim quality has been achieved. The separate structural experiment performs measurements when its prerequisites exist; resource-budget selection and later-phase answer evaluation remain separate.
