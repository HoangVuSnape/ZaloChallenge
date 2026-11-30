---
id: "04_qa_batch_results"
title: "Train-only paired QA feasibility results"
category: "experiments"
status: "incomplete"
last_updated: "2026-11-08"
author: "Codex"
model: "GPT-6"
role: "Experimenter"
tags: [qa, normalization, train-only, experiment]
---

# Train-only paired QA feasibility results

## Scope and source coverage

The [pre-call protocol](03_qa_batch_protocol.md) sampled ten train questions from each of six deliberately selected businesses. All 24 business/condition batches received a model response. The diacritic condition for one business returned text that failed JSON parsing; all ten affected questions count as **abstentions** in the main score. An earlier version of this report incorrectly treated that batch as an unobserved provider failure and excluded those ten questions from all conditions. The 50-question subset is retained below only as a secondary analysis. Source units were bounded to 100,000 rows per unit; no batch was skipped for reported source truncation or loader failures. This coverage flag does not prove structural interpretation or business rules were correct.

The QA prototype and two-rule baseline are incomplete, the remote model is not reproducibly pinned and exceeds the contest parameter budget, and earlier aggregate profiling included these businesses. This is a feasibility measurement, not a final held-out benchmark. The local comparator approximates the published scoring rules and is not the official scorer. No reference answers were sent to the API. Outputs, source prompts and SQL remain outside the repository under `/tmp/zalo-qa-batch-run`.

## Paired results

| Question condition | Correct | Wrong | Abstain | PA over same 60 |
|---|---:|---:|---:|---:|
| Raw | 6 | 22 | 32 | -0.2667 |
| Two-rule baseline | 4 | 17 | 39 | -0.2167 |
| Spell model after rules | 6 | 21 | 33 | -0.2500 |
| Diacritic model after rules | 6 | 13 | 41 | -0.1167 |

A missing or invalid model plan and SQL error is an abstention in the prototype, consistent with missing output scoring. The pipeline is weak, outputs depend on batching and provider behavior, and these numbers cannot isolate the effect of normalization. They do not justify selecting a model.

Paired question-level changes relative to the two-rule condition provide more detail than the averages: spell had 6 higher, 10 lower and 44 equal point contributions (mean delta -0.033); diacritic had 12 higher, 7 lower and 41 equal (mean delta +0.100). Raw had 3 higher, 7 lower and 50 equal (mean delta -0.050). These are not controlled causal effects: independently generated QA plans, batch composition and provider variability can change outcomes even for identical wording. They are too small and the QA pipeline too weak to justify selection.

Per-business counts are correct/wrong/abstain for ten questions each:

| Train business | Raw | Rules | Spell | Diacritic |
|---|---|---|---|---|
| biz_102 | 1/9/0 | 0/2/8 | 2/0/8 | 5/4/1 |
| biz_108 | 0/0/10 | 0/0/10 | 0/0/10 | 0/0/10 |
| biz_112 | 0/0/10 | 0/0/10 | 0/0/10 | 0/0/10 |
| biz_114 | 4/5/1 | 4/5/1 | 4/5/1 | 0/0/10 |
| biz_119 | 1/8/1 | 0/10/0 | 0/6/4 | 1/9/0 |
| biz_125 | 0/0/10 | 0/0/10 | 0/10/0 | 0/0/10 |

Per-business observations are too small to generalize. For historical comparison, excluding biz_125 from all conditions gives PA -0.32, -0.26, -0.10 and -0.14 respectively over 50 questions. That is a selected subset, not the main score.

The local scorer was subsequently tightened to reject a table whose first column is not an entity name, as required by the submission format. Re-scoring all 60 saved outputs under that check did not change any of the four aggregate results. A regression test covers the swapped-column failure; the scorer remains an approximation, not the organizer implementation.

## Langfuse replay and verification

The approved 60-item dataset was initially published in a different local Langfuse project; the following links and counts describe that original project. Four corrected **historical replay** experiments show the actual submitted question variant alongside the answer and SQL: [raw](http://localhost:3100/project/cmw09td5r0004pg3ny2l7na09/experiments/results?baseline=36f7f2e6bae3292c), [rules](http://localhost:3100/project/cmw09td5r0004pg3ny2l7na09/experiments/results?baseline=a35c5020fe6049e8), [spell](http://localhost:3100/project/cmw09td5r0004pg3ny2l7na09/experiments/results?baseline=1ed0941a27b6d924), and [diacritic](http://localhost:3100/project/cmw09td5r0004pg3ny2l7na09/experiments/results?baseline=b1e59af68e8e13a2). CLI reads verified 60 submitted questions and 60 scored items in each, with score means matching the table above. The earlier 50-item-scored replays remain in Langfuse as history and must not be used as the main score.

These traces replay saved answers, SQL and execution output; they are not original OpenRouter call traces. They do not establish original provider latency, token use, model-call hierarchy or actual runtime observability. The model name and replay status are metadata; inference artifacts and evaluation limitations remain as above. This replay is for review and comparison, not a new model run.

## Normalization probes and resources

On the same original 60 input questions, the ordered digit-sequence proxy detected one change for the unguarded spell output and zero for the diacritic output. On 41 artificially accent-stripped inputs, exact reconstruction of the original occurred in 0/41 unchanged or two-rule outputs, 8/41 spell outputs and 13/41 diacritic outputs. These are syntactic proxies and artificial targets, not reviewed entity/number corruption or natural-question accuracy. Mean local Mac CPU inference was 93 ms/question for spell and 158 ms/question for diacritic; process peak RSS was 881 MB and 1,131 MB respectively. They are not RTX 5090 or full-system measurements. Model revisions, hashes, licenses and combined budget are documented in [the pilot](00_normalization_pilot.md).

A local Langfuse dataset `datamate-train-normalization-qa-pilot-20261111` was created with user approval; all 60 sampled inputs and reference answer objects were verified against train. Dataset creation does not establish quality or independent review. Remaining requirements include a fully specified rule/dictionary implementation, independently reviewed labels, credible downstream QA, and target hardware measurements. No model is adopted from these numbers.

> [!INFO] **Agent Attribution**
> Prepared by **Codex (GPT-6)** on 2026-11-08 from train-only exploratory runs.


### Corrected Langfuse project

After the credentials were corrected, the same approved train dataset and four historical replays were recreated in project `ZaloChallenge - Data Mate`: [raw](http://localhost:3100/project/cmw7styzw002hmm3efrl4c6xk/experiments/results?baseline=70f85a821171d304), [rules](http://localhost:3100/project/cmw7styzw002hmm3efrl4c6xk/experiments/results?baseline=6d44e64feed7bd9b), [spell](http://localhost:3100/project/cmw7styzw002hmm3efrl4c6xk/experiments/results?baseline=f5ab427306ad94f1), and [diacritic](http://localhost:3100/project/cmw7styzw002hmm3efrl4c6xk/experiments/results?baseline=088191aef57ffbb4). Each replay reported 60 items and six paired businesses. They reuse the historical outputs, not new model calls.

The recreated project was subsequently verified by joining the 240 `pa_contribution` scores to the four experiment-item trace IDs: each run has 60 unique scored traces, and the correct/wrong/abstain counts and PA match the main 60-question table. Filtering these observation-level scores directly by experiment ID returned no rows in the current API; the trace join was necessary. This is replay verification, not a new QA experiment.
