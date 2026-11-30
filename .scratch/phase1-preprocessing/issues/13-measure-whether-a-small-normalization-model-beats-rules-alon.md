# Measure whether a small normalization model beats rules alone

Type: task
Status: resolved
Blocked by: 04, 09, 10, 12
Map: [map.md](../map.md)

## Question

Once the rule-and-dictionary normalizer is specified, would adding a small model from the model survey improve normalization enough on train questions to justify its share of the 15B budget? Compare unchanged questions, rules alone, and eligible model candidates on train-only data with a held-out evaluation split; report normalization and downstream answer quality, entity/code/number corruption, latency, memory, and total parameter budget. Verify each tested candidate's exact weight revision, release date, provenance and licence before adoption. Define and run the measurement, then record results and limitations. AFK.

## Blocking discovery (2026-11-08)

- The decisions in [What goes into the teencode dictionary and how are ambiguous tokens handled](09-what-goes-into-the-teencode-dictionary-and-how-are-ambiguous.md) and [How are Telex typing artifacts detected and repaired](10-how-are-telex-typing-artifacts-detected-and-repaired.md) leave the train evaluation's sampling, labels, metrics and thresholds to [How is the train-sample check for preprocessing quality built](12-how-is-the-train-sample-check-for-preprocessing-quality-buil.md), which is now resolved. Its evaluation design does not by itself supply the implementations or labeled data below.
- The repository currently contains profiling scripts but no runnable rule-and-dictionary normalizer or curated, validated dictionary; the two resolved tickets specify policies, not an executable baseline. Train `answers.jsonl` has answer labels, not reference normalizations or protected-span labels.
- There is no downstream question-answering pipeline in the repository to measure answer quality. The map places Phase 2 business rules and Phase 3 reasoning outside this effort. An implementation or explicitly agreed evaluation proxy is needed before a downstream comparison can be interpreted.
- Once the evaluation decision closes, recheck these additional prerequisites before claiming this ticket; closing that decision alone is not sufficient. This discovery records no model-quality result or adoption decision.


## In-progress experiment (2026-11-08)

An exploratory train-only pilot and reproducible probe are recorded in [Exploratory small-model normalization pilot](../../../docs/04_experiments/00_normalization_pilot.md). The candidate produced product-name changes and an introduced number on the development sample. This is not a model adoption decision or a completed ticket: the baseline is incomplete, human-reviewed labels and a fresh held-out set are absent, and downstream QA and target-hardware measurement remain outstanding. The task remains claimed while this work continues.


### Additional development work

The pilot report now includes a post-hoc accent-only whole-output gate and its limitations. A separate unlabelled six-business sample template was prepared outside the repository; it is not a completed held-out evaluation. Baseline development, protocol lock, labels and independent review remain pending.


### Candidate-only development baseline

A traceable candidate-only prototype and an aggregate train-development scan were added to the pilot report. It preserves candidates without promotion, and does not implement the complete decided baseline. No reserved-question labels or quality results have been generated.


### Span mapping development

The candidate prototype now supplies conservative raw-to-NFC span mappings. The report records checks and train-development coverage; it remains a partial baseline and does not establish model benefit or entity safety.


### Limited typing candidate experiment

The development prototype now generates Telex/VNI candidates from a small explicit syllable vocabulary, with collisions retained and no automatic promotion. Self-generated checks and unlabelled development counts are in the pilot report. This does not complete the general typing baseline or the required model evaluation.


### Pilot metric follow-up

The report now contains per-business reproducible numeric-surface metrics and a clearly post-hoc three-mention preservation check. They are development proxies, not independently reviewed held-out quality or downstream answer metrics.


### Source evidence for selected pilot mentions

A read-only source scan found two manually selected, model-altered product surfaces as exact source-cell values; a third surface matched only part of a cell. This evidence is post-hoc, not an independently reviewed or representative entity evaluation. Details and coverage are in the pilot report.


### Paired second-model pilot

The same development sample and artificial inputs were run with a pinned 225.95M-parameter diacritic model. The report records checksums, paired proxy metrics and local resource use. The second model has not been adopted; labeled held-out normalization, full baseline, independent review and downstream answer evaluation remain pending.


### Paired source-surface development scan

A lexical scan over all six development businesses found 19 question/source-cell surface pairs; a gated spell output still changed a diacritic in a matching product surface. Method, counts, source coverage and false-positive limitations are recorded in the pilot report. This is not held-out entity accuracy or downstream QA.


### Source-aware gate development

A post-hoc source-aware gate was checked on the same known development surfaces. It preserves the surfaces given to it but has unknown source/entity recall and does not establish correctness or downstream benefit. Details remain in the pilot report; the ticket remains incomplete.


### Provisional paired held-out run

A locked partial-baseline pilot was run on the reserved six train businesses. [Protocol](../../../docs/04_experiments/01_pilot_holdout_protocol.md) and [results](../../../docs/04_experiments/02_pilot_holdout_results.md) report synthetic reconstruction, digit-surface changes, local runtime and limits. These are not the full agreed held-out evaluation: the baseline, labels, independent review and downstream QA are still missing. The ticket remains claimed and unresolved.


### Post-hoc source scan of pilot holdout

Both models changed a product surface matching a source cell in the reserved train-business pilot; the accent-only gate did not prevent the spell-model change. The [pilot holdout results](../../../docs/04_experiments/02_pilot_holdout_results.md) report the post-hoc scanner and source-aware gate with their limitations. This is one source-linked case, not a validated corruption rate.


### Blinded review preparation

A local, model-output-blinded file now contains unreviewed source-surface and numeric-looking span proposals and a fixed 12-question review sample. The proposals are not labels; independent review, coverage checking and normalization labels are still required. See the pilot holdout results for limitations.


### Partial first-pass annotation

A nonblind manual first pass classified 12 source-surface proposals: six product names, five dates and one header-like phrase. Exact surface preservation was computed for the six names and documented in the pilot holdout report. Numeric and missing spans, normalization labels and independent review remain incomplete; these are not benchmark accuracy rates.


### Numeric surface first pass

The 62 proposed digit spans have been grouped mechanically by surface form and the two model-introduced digit changes examined. This is not semantic number/code annotation or independent review. See the pilot holdout report.


### Initial natural-question proposals

A nonblind first pass proposes normalizations for 10 real sampled train questions. They have not been independently reviewed and acceptable alternatives are not enumerated; no natural-question quality score is claimed. See the holdout report for scope.


### Expanded first-pass normalization proposals

The nonblind first pass now covers all 60 pilot-holdout questions: 48 provisional full texts and 12 unresolved partial candidates. None has independent review, alternatives are not exhaustive, and no model-quality accuracy is inferred. Any model or rule changes guided by this sample require a fresh held-out evaluation.


### QA evaluation preparation

The user allowed exploratory OpenRouter use for evaluation while preserving offline contest inference. A local train scorer and regression checks were added; no downstream QA result has been generated. OpenRouter access is pending a user-supplied key, requested without sharing it in chat.


### Exploratory API QA smoke test

With user authorization, a free OpenRouter model was connected to a bounded train-only experimental SQLite pipeline. A single paired-condition smoke test yielded one wrong answer and two SQL-error abstentions; identical raw/rules input produced different SQL, so this cannot measure normalization benefit. This is not the offline submission pipeline or a completed downstream evaluation. See the pilot results.


### Adaptive QA debugging

The free Lightning API model was tried with clearer schema hints; a query could execute but was marked wrong, and a three-condition check on a second train question gave two SQL-error abstentions and one wrong numeric answer. These are adaptive debug observations, not a held-out downstream result. The six pilot businesses are now development data for this QA pipeline; use fresh train businesses for a final evaluation.


### Blind model review of proposals

A separate OpenRouter model reviewed 12 sampled natural-question proposals without seeing normalizer outputs: 9 accept, 1 revise, 2 uncertain. One revise explanation incorrectly asserted a name was newly introduced despite identical raw and proposed text. This is fallible model review, not completed independent adjudication or a validated benchmark; see the holdout report.


### SQLite debug finding

A quoted unknown identifier was being silently treated as a string by SQLite. The experimental gate now fails closed with strict quoted identifiers; the previous misleading query is rejected and a regression test was added. A subsequent adaptive API retry still abstained after SQL errors; this is not a downstream benchmark.


### Excel-date debugging

A development QA failure involved an Excel serial treated as Unix time. Explicit 1900/1904 workbook metadata and conversion helpers were added to the experimental harness; on the same adaptively inspected train question, the large API model then produced a locally matching numeric result. This single debug observation is not a held-out QA score or normalization comparison.


### Paired QA feasibility run and Langfuse replay

A train-only 60-question, four-condition batch QA feasibility run was performed under the [pre-call protocol](../../../docs/04_experiments/03_qa_batch_protocol.md). One provider batch failed, leaving 50 paired cases; [results](../../../docs/04_experiments/04_qa_batch_results.md) report scores, errors, per-business scope, normalization proxies and limits. Four historical replay experiments and the user-approved 60-item dataset were verified in local Langfuse; they are not original model-call traces. The incomplete rules baseline, independent labels, credible QA and target-hardware measurements remain outstanding; no model is adopted.


### Correction to paired QA denominator

The purported provider failure was actually a non-empty malformed model response. Its ten unanswered questions count as abstentions, so the corrected main comparison uses all 60 questions; corrected replay runs and scores are linked from the QA results report. The earlier 50-question results remain only as historical subset results.


### Reusable experiment pipeline

A staged train-only pipeline now records input, weight, code and environment hashes; supports normalization and QA stages with validated resume; and summarizes paired results. The normalization stage and tamper detection were exercised; the stricter current full QA workflow has not yet been run end-to-end. See the reusable pipeline doc. The underlying baseline and independent evaluation remain incomplete.


### Reusable pipeline end-to-end check

A new real end-to-end smoke test normalized two train questions but received HTTP 429 on its first QA batch. The pipeline correctly left the batch unscored. Resume now supports explicit retry of unobserved failures while retaining prior attempts; mocked-provider tests cover no-network resume and one archived retry. A complete real-API run of the current version remains unverified.


### Reusable Langfuse replay

Dataset publication now supports an approved variable-size train sample. Replay accepts dataset/sample/condition/run parameters, validates dataset inputs, train references, paired IDs and submitted variants, and rejects an already-used run name. Validation against the existing 60-item dataset succeeded; duplicate-name rejection and 17 local tests passed. The final normalization evaluation requirements remain open.


### Reviewed normalization scoring preparation

A reusable scorer now compares conditions against independently reviewed accepted normalization strings, reports overall and per-business counts, and excludes unresolved or self-reviewed labels. It has only synthetic tests; existing natural-question proposals remain unreviewed and no normalization accuracy is claimed.


### Context-gated rules prototype

A separate experimental baseline now exercises candidate promotion only with explicit complete source-scan status, a context trigger and no supplied protected-span conflict. It is synthetic-tested but not integrated with source retrieval or validated; it does not replace the published two-rule measurement or complete the baseline.


### Source-protected development baseline

A lexical source scan was connected experimentally to the context-gated rules on an already-inspected 60-question train development sample. It reported 31 questions with a whole-cell surface match and 17 rule promotions across 16 questions, with no reported file errors. These are unlabelled counts with limited source/alias recall; the prototype is not the earlier measured two-rule baseline or a final validated baseline.

### Human review queue and source-scoped development probe

The user approved the two categorical review dimensions and a 42-trace Langfuse queue. The queue was verified with all 42 pending; it uses earlier historical replay conditions, is not blinded, and independent review has not yet occurred. A separate source-scoped rules-plus-local-model probe on the previously inspected 60 train questions measured changes, digit-sequence proxies, lexical source-match retention, CPU timing and process RSS. It has no independently reviewed labels or downstream QA, and cannot be compared as though it used the earlier two-rule baseline. Details and reproduction commands: [development probe](../../../docs/04_experiments/06_source_rule_development.md). No model adoption or ticket resolution is implied.

### Corrected Langfuse project and provenance check

The user corrected the Langfuse credentials after identifying the previous project as incorrect. The approved 60-item dataset, four historical QA replays and the same approved 42-trace human-review selection were recreated in `ZaloChallenge - Data Mate`. The new queue was verified with 42 pending; the previous project's artifacts remain separate. The source-rule model probe now checks train identity and pinned weight hashes and records model-file/environment provenance. Both candidates reproduced their prior outputs for all 60 cases. These checks do not resolve the missing independent labels, validated baseline or target-hardware measurement.

### Source-rule QA preparation

A train-only adapter now prepares paired source-scoped rule and pinned-model outputs for the existing QA batch runner, with matching and input/output hashes; 60 prepared cases were verified without an API call. It is a development bridge, not the full resumable orchestrator or a downstream score. See the source-rule development report.

### User annotation of pilot queue

The user completed 42 review items in the corrected Langfuse project; 84 scores were checked and summarized separately for 12 random and two targeted questions per condition in [the human review report](../../../docs/04_experiments/07_human_review_pilot.md). This is one non-blind reviewer on already-inspected pilot cases and the earlier two-rule baseline; it does not establish independently adjudicated gold, useful correction accuracy or full held-out benefit. Ticket remains unresolved.

### Post-hoc safety gate on annotated pilot

A whole-output accent-only fallback was evaluated retrospectively by reusing annotations of the exact selected model or rules output. On 12 random questions it selected one spell-model change and three diacritic-model changes, with one remaining meaning-corruption label for the latter; on both targeted cases it fell back to rules. This is a small, non-blind and post-hoc development analysis, not evidence of held-out safety or benefit. See the human review report.


## Answer

**Scope resolution, confirmed by the user:** retain the Phase 1 spec destination; do not build a full normalizer implementation as part of this map. The full measurement requested by this ticket is deferred until a runnable rule-and-dictionary normalizer exists. Closing this map ticket records that scope boundary and the exploratory evidence, **not** completion of the originally proposed full experiment or a model adoption decision.

The two candidate models and their pinned provenance, licences, local resource measurements, exploratory downstream QA and limitations are documented in [the pilot](../../../docs/04_experiments/00_normalization_pilot.md), [QA results](../../../docs/04_experiments/04_qa_batch_results.md), and [human review](../../../docs/04_experiments/07_human_review_pilot.md). The one-reviewer pilot and post-hoc gate raise preservation concerns, but use an incomplete baseline and previously inspected samples; they do not establish held-out benefit, a numeric acceptance threshold or generalization. The user plans to write reference normalized questions later; those future references are distinct from the 42 existing categorical output annotations, and the independent-review and uncertainty requirements in the resolved train-sample evaluation decision remain applicable.

After implementation, freeze the full baseline and candidate revisions; select train-only development-based thresholds and a fresh business-held-out sample before inspecting it; collect source-grounded normalization and protected-span labels, including independent review and unresolved alternatives; then compare unchanged, rules and eligible models on identical cases. Report useful corrections, meaning/entity/code/number corruption, coverage and uncertainty, time/memory and summed inference-model parameter budget. Measure downstream quality when a runnable later-phase pipeline exists; no later-phase implementation is assumed. Measure resources on the target environment when available. Keep test answers out of development and inference offline.

## Update 2026-11-14: no normalization model at inference

Decision recorded in [07 §10](../../../docs/research/07_paper_research.md) (D3): the submitted image uses **no separate normalization model**. Question preparation stays rules + dictionaries + accent-folded matching in entity linking (0B parameters); the single main LLM reads the noisy question directly.

Reasons:
- Exploratory evidence already points against a small seq2seq: two candidates corrupted meaning in 4–7 of 12 reviewed questions, while rules + dictionaries + entity linking preserved 12/12 ([01 §1 item 6](../../../docs/research/01_model_decision.md)); the one-reviewer pilot above also raised preservation concerns.
- The 15B limit counts every inference model (Rule 2). The budget goes to one main LLM (Qwen3-14B or Qwen3-8B, ticket answer-path 17).
- The full experiment this ticket proposes cannot run before the 16/11 image deadline, and an unmeasured model must not become default (spec user story 20).

If normalization is wanted later, it is a second call to the same main LLM (no extra parameters), measured with `compare_runs` on the locked smoke20 set (team branch, `scripts/experiments/answer_path/README.md`).
