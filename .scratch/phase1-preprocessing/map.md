# Wayfinder map: Phase 1 data analysis and preprocessing

## Destination

A written **Phase 1 spec** (a numbered doc under `docs/`) for data analysis and preprocessing, with contracts, integration, boundaries and evaluation requirements settled so an agent can build it on `tuan/preprocessing`; specific detection and matching algorithms are chosen in implementation tickets within those contracts. Phase 1 covers two connected branches: preparing each business's data for discovery and querying, and preparing each question for interpretation and entity linking. Specify their contracts and boundaries with later phases, preserving source information and uncertainty; do not assume a universal business schema or perfect preprocessing.

## Notes

- Domain: DataMate (Zalo AI Challenge 2026). Read `AGENTS.md` and its required documents in the specified order, then `CONTEXT.md` and relevant decisions (official docs win over team docs).
- Skills for every session: `grilling` + `domain-modeling` (keep `CONTEXT.md` current); `research` for research tickets.
- Solo effort: driven by Phan Anh Tuấn on branch `tuan/preprocessing`. Tracker: local markdown (this folder); all work stays on this branch, no extra branches.
- Standing decisions from charting (2026-11-08):
  - Generic methods only: no hard-coded per-file or per-business fixes and no branching on `business_id`. Optional source-grounded model assistance for structure is specified in [How are header rows, banners, footers and multi-sheet workbooks handled](issues/06-how-are-header-rows-banners-footers-and-multi-sheet-workbook.md). The startup and on-demand preparation boundary is in [What is the business-data preparation contract](issues/15-what-is-the-business-data-preparation-contract.md).
  - Business-data preparation is structural; business rules (cancellations, returns, revenue formula, unit conversion semantics) stay in Phase 2.
  - Column-role hints start with generic rules (header keywords + value patterns); unresolved or conflicting interpretations must remain visible. Their contract is an open decision.
  - **Full question normalization**: teencode/abbreviation dictionary, Telex-typo repair, NFC, entity linking. Output is a record: raw text, normalized text, diacritic-free text, entity links with scores, parsed numbers/amounts. Raw text is never discarded.
  - Teencode dictionary sources: open-source Vietnamese dictionaries from the internet (licence must permit use) + train questions + safe self-generated variants; unrelated (non-business) teencode removed. Public-test questions are not used.
  - Normalization is rules + dictionary first; a small model (<1B) only if a measurement ticket shows it pays for its share of the 15B budget.
  - Analysis delivers a **profiling script in the repo + a numbered report under `docs/`** (aggregate stats only; never commit `data/`).
  - Success includes loading train and public-test files and a train-only question sample checking whether needed source information remains accessible and usable. Measures, interpretation accuracy and acceptance thresholds remain open decisions; loading alone does not demonstrate correctness.

## Decisions so far

<!-- one line per closed ticket -->

- [Profile the raw data files across train and public test](issues/01-profile-the-raw-data-files-across-train-and-public-test.md): inventoried all 208 files and 502 raw tables; documented sheet, header, value-format and README patterns with detection limits.

- [Profile the question text in train and public test](issues/02-profile-the-question-text-in-train-and-public-test.md): measured fixed language probes across both splits and compared entity surfaces on a small train-only sample, with limitations documented.

- [Survey public Vietnamese teencode and abbreviation dictionaries](issues/03-survey-public-vietnamese-teencode-and-abbreviation-dictionar.md): surveyed candidate lists; a train-derived retail glossary is proposed, while ViSoLex provenance remains unresolved and no source is approved for vendoring.
- [Survey small Vietnamese diacritic-restoration and spelling models](issues/04-survey-small-vietnamese-diacritic-restoration-and-spelling-m.md): identified candidate small models and reported benchmarks; eligibility, protected-span safety, runtime and downstream benefit still require verification.
- [Is mining public-test questions for the teencode dictionary allowed](issues/05-is-mining-public-test-questions-for-the-teencode-dictionary.md): dropped as a source; dictionary uses open-source internet lists, train questions and self-generated variants only.

- [What goes into the teencode dictionary and how are ambiguous tokens handled](issues/09-what-goes-into-the-teencode-dictionary-and-how-are-ambiguous.md): curated, provenance-tracked candidates; preserve raw text and uncertainty, with context-gated expansion and train-only evaluation.
- [How are Telex typing artifacts detected and repaired](issues/10-how-are-telex-typing-artifacts-detected-and-repaired.md): generate traceable Telex/VNI candidates on NFC text; promote only with supporting context and no significant protected-span conflict, subject to train evaluation.
- [What is the business-data preparation contract](issues/15-what-is-the-business-data-preparation-contract.md): source-first catalog and traceable, uncertainty-aware optional interpretations with bounded on-demand preparation.
- [How are header rows, banners, footers and multi-sheet workbooks handled](issues/06-how-are-header-rows-banners-footers-and-multi-sheet-workbook.md): source-preserving structural candidates, evidence-based views and optional model assistance, subject to train-only evaluation.
- [How are Vietnamese numbers and dates parsed](issues/07-how-are-vietnamese-numbers-and-dates-parsed.md): source-linked, uncertainty-aware number/date candidates with explicit locale, percent and Excel-date evidence.
- [What is the column-role vocabulary and its assignment rules](issues/08-what-is-the-column-role-vocabulary-and-its-assignment-rules.md): extensible, source-scoped role candidates preserve supporting and conflicting evidence without imposing a schema or business rules.

- [How does entity linking map question phrases to exact data values](issues/11-how-does-entity-linking-map-question-phrases-to-exact-data-v.md): source-grounded, coverage-aware candidate links preserve ambiguity and provenance; ranking and approximate retrieval require evaluation.

- [How are lookup and unit-conversion tables represented](issues/16-how-are-lookup-and-unit-conversion-tables-represented.md): source-grounded relationship candidates and optional traceable joins preserve multiplicity and uncertainty; conversion semantics remain in Phase 2.
- [What is the concrete Phase 1 consumer interface](issues/17-what-is-the-concrete-phase-1-consumer-interface.md): source-first logical operations expose explicit interpretations, provenance, bounded retrieval, coverage and failures to consumers.
- [How are Phase 1 data and caches stored and invalidated](issues/18-how-are-phase-1-data-and-caches-stored-and-invalidated.md): run-scoped DuckDB-first storage with optional Parquet, dependency-aware invalidation, bounded storage and recoverable publication; SQLite remains an input format.

- [How is the train-sample check for preprocessing quality built](issues/12-how-is-the-train-sample-check-for-preprocessing-quality-buil.md): defined train-only contract and labeled quality evaluation, held-out business sampling, baselines and evidence-based thresholds.
- [How are Phase 1 resource budgets selected and verified](issues/19-how-are-phase-1-resource-budgets-selected-and-verified.md): defined bounded preparation, graceful degradation and measurement of the shared run budget; numeric limits await implementation and evidence.
- [Assemble the Phase 1 spec document](issues/14-assemble-the-phase-1-spec-document.md): [Phase 1 spec](../../docs/02_data_normalization/01_phase_1_preprocessing_spec.md) approved after independent review; implementation, numeric gates and measurements remain pending.

## Not yet specified

- None. All child tickets are resolved or ruled out of scope; the map hands off to implementation of the [Phase 1 spec](../../docs/02_data_normalization/01_phase_1_preprocessing_spec.md).

## Out of scope

- [Measure whether model-assisted structural interpretation improves the pipeline](issues/20-measure-model-assisted-structural-interpretation.md): full measurement is deferred beyond this spec effort by user choice; the ticket records prerequisites and handoff, not a comparison or model adoption.

- [Measure whether a small normalization model beats rules alone](issues/13-measure-whether-a-small-normalization-model-beats-rules-alon.md): full implementation-based measurement is deferred beyond this spec effort by user choice; the ticket records exploratory pilot evidence and handoff criteria, not a model adoption.

- Applying business rules from the rulebook (cancellation/return filtering, revenue formula): Phase 2.
- Resolving relative time expressions and lunar calendar windows: Phase 2.
- Text-to-SQL generation, Phase 3 model choice, answer formatting, abstain calibration: Phases 3–4.
- Choosing the Phase 3 model or implementing its question-time reasoning; Phase 1 must expose enough evidence for later consumers.
- Exact prompts or tool calls for question-time reasoning in later phases; the Phase 1 consumer interface itself remains in scope.
