# Measure whether model-assisted structural interpretation improves the pipeline

Type: task
Status: resolved
Blocked by: 06, 12
Map: [map.md](../map.md)

## Question

Using the evaluation design in [How is the train-sample check for preprocessing quality built](12-how-is-the-train-sample-check-for-preprocessing-quality-buil.md), compare rule-only, optional local-model-assisted and source-on-demand approaches for identifying table regions and headers, row roles and relationships between sheets. Use train and self-generated data, with held-out businesses where feasible. Record source and value preservation, structural errors, incorrect exclusions and merges, provenance and coverage, resource use, and the limits of model and sample availability. Once a runnable answering pipeline is available, additionally compare end-to-end answer quality including abstentions and total runtime. Check model weights, revision, release date, licence, combined parameter budget and offline execution before use. Prefer evaluating an already-used inference model if suitable; do not choose a model merely to complete this ticket. AFK when the required model and data are available.

Completion requires the applicable structural and end-to-end comparisons and an evidence-based recommendation; if a required model or pipeline is unavailable, document what remains pending rather than claiming a comparison was completed. This experiment is not a blocker for writing the Phase 1 spec; model assistance stays optional and is not the default without adequate evidence.

## Prerequisite check — 2026-11-08

Both blocking decisions are resolved, but their evaluation design and structural contract do not provide runnable comparison conditions or reviewed structural labels. The Phase 1 spec explicitly says its sample implementation is not yet available. `scripts/profile_raw_tables.py` provides aggregate, provisional header/footer heuristics, not a source-preserving structural pipeline or validated rule-only baseline; its counts are not structural accuracy. No selected main inference model or eligible structural-model configuration has been identified for this experiment. The train-only normalization QA experiment uses an online provider and different conditions; it is an exploratory harness, not the offline end-to-end structural comparison required here. Availability of other local model weights alone does not establish their suitability for structural interpretation.

Accordingly, no paired structural comparison, model eligibility assessment, end-to-end structural impact, or resource benchmark is claimed. A scope decision is needed before treating this task as a deferred handoff rather than completing the measurement: the map's destination is a spec and the user previously deferred the full normalization experiment on that basis. This ticket remains claimed and unresolved pending the driver's direction.

## Answer

**Scope resolution, confirmed by the user on 2026-11-08:** retain the Phase 1 spec destination and defer the full structural experiment beyond this map until suitable runnable conditions exist. Closing this ticket records the handoff, not a completed comparison, model adoption or evidence of benefit. Model-assisted structural interpretation remains optional and is not the default without adequate measured evidence.

The prerequisite check above identifies the missing baseline, reviewed labels and suitable selected model. The provisional aggregate [raw-table profile](../../../docs/02_data_normalization/00_raw_table_profile.md) is descriptive, not a structural accuracy benchmark. The experimental online normalization QA harness is not an offline structural comparison; no answer-quality or target-hardware claim follows from it.

After the relevant implementation is available, use the evaluation design in [How is the train-sample check for preprocessing quality built](12-how-is-the-train-sample-check-for-preprocessing-quality-buil.md): develop and freeze comparable source-on-demand, rule-only and model-assisted conditions and their budgets; use train and self-generated fixtures, a fresh business-held-out sample where feasible, source-grounded structural labels with independent review, and development-selected thresholds locked before held-out assessment. Record unresolved labels, scope, coverage and failures. Compare source/value preservation, region and header candidates, row roles and sheet relationships, incorrect exclusions and merges, provenance and resource use on the same cases. Preserve the contract and uncertainty requirements in [How are header rows, banners, footers and multi-sheet workbooks handled](06-how-are-header-rows-banners-footers-and-multi-sheet-workbook.md).

Before use, verify model suitability and exact weights, source, revision, release date and licence; account for all inference models against the 15B total and verify offline execution. Prefer reuse of an appropriate main inference model, but do not select one merely to complete the experiment. Once a runnable answering pipeline exists, additionally compare answer quality including abstentions and total runtime; measure target hardware when available. Report limitations and do not treat source coverage or structurally valid references as proof of semantic correctness.
