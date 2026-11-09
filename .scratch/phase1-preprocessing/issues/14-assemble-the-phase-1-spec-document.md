# Assemble the Phase 1 spec document

Type: task
Status: resolved
Blocked by: 06, 07, 08, 09, 10, 11, 12, 13, 15, 16, 17, 18, 19

Resource-budget handoff: incorporate [How are Phase 1 resource budgets selected and verified](19-how-are-phase-1-resource-budgets-selected-and-verified.md), including bounded work, partial coverage, measurement and cutoff reproducibility. Numeric budgets and target-hardware results remain pending.
Map: [map.md](../map.md)

## Question

Write the numbered Phase 1 spec under docs/ from the closed decisions: business-data and question-preparation contracts, their integration and boundaries with later phases, provenance and uncertainty, algorithms, tests and acceptance checks. Do not require a universal schema or imply flawless interpretation. Follow documentation guidelines; HITL review at the end.


Include optional source-grounded model assistance and its evidence gate from [How are header rows, banners, footers and multi-sheet workbooks handled](06-how-are-header-rows-banners-footers-and-multi-sheet-workbook.md). Do not block writing the spec on completion of the [separate model-assisted structural interpretation experiment](20-measure-model-assisted-structural-interpretation.md); record its results as pending until measured.

The [normalization model measurement](13-measure-whether-a-small-normalization-model-beats-rules-alon.md) was closed as a scope deferral by user choice: full measurement awaits the runnable baseline outside this spec effort. Include its pilot evidence and pending evaluation requirement without claiming measured held-out benefit, completed quality gates, or model adoption. The user plans to author reference normalized questions later; those are distinct from existing categorical pilot annotations and require the review process in the train-sample evaluation decision.

## Answer

Assembled and approved by the driver on 2026-11-08: [Phase 1 data and question preprocessing specification](../../../docs/02_data_normalization/01_phase_1_preprocessing_spec.md), status `approved`.

An independent review of the first draft produced 19 findings. The driver accepted its recommendations as a whole, then reviewed and confirmed the revised spec. The revision added:

- §3.0: end-to-end flow, question-preparation order with a separate source-checked `refine_question`, a default of no preferred interpretation with `validation_ref`, minimum contract values, readers, cursor and pinning rules, logging of Phase 1 model work, the rulebook boundary, used evaluation sets and the definition of independent review.
- §2: official model, hardware, entry-point and manifest requirements.
- §3.13: the under-1B normalization model gate and a summary of pilot evidence. §3.14: status and handoff of the deferred structural experiment.
- §5 risk table, and §6 public-test load check and required test matrix.

Decisions that refine earlier tickets: the evaluation holdout is drawn from the 18 train businesses outside the two used sets, rather than all 30 as ticket 12 states; operation `lifecycle` is added alongside the four coverage states of ticket 17; specific detection and matching algorithms are chosen in implementation tickets within the spec's contracts.

Still pending, and not claimed by the spec: any implementation, numeric quality gates and budgets, measured quality, target-hardware results, model adoption, and the deferred normalization and structural experiments. Phases 2–4 remain unspecified.

## Review follow-up — 2026-11-08

The driver confirmed DuckDB for internal database storage, including catalog, state and lookup indexes; SQLite remains a source format. Updated the spec and storage decision, and clarified SQLite source/WAL handling, real code outputs in logs, and exclusion of all previously used samples from the holdout. Performance, implementation and measurements remain pending.
