---
id: "07_human_review_pilot"
title: "Human review of normalization pilot outputs"
category: "experiments"
status: "exploratory"
last_updated: "2026-11-08"
author: "Codex"
model: "GPT-6"
role: "Experimenter"
tags: [normalization, human-review, train-only]
---

# Human review of normalization pilot outputs

> [!INFO] **Agent Attribution**
> The human annotations were supplied by the project user; Codex (GPT-6) checked and summarized them.

The user completed the 42-item queue `datamate-normalization-review-pilot-20261108` in the `ZaloChallenge - Data Mate` Langfuse project. CLI verification retrieved 42 completed trace items and 84 categorical annotations, exactly one of each approved dimension per trace, with one recorded author. The sample contains 12 randomly selected questions (two from each of six deliberately chosen train businesses) and two targeted ambiguous questions; each appears under three conditions. These conditions are the historical two-rule QA baseline and its two model outputs, not the later source-scoped development rules. Trace condition labels were visible, so the review was not blinded. The sample had been inspected during development and is not a fresh independent holdout.

## Random group: 12 questions per condition

| Condition | Meaning preserved | Meaning corrupted | Protected spans preserved | Protected spans corrupted |
|---|---:|---:|---:|---:|
| Two-rule baseline | 12/12 | 0/12 | 12/12 | 0/12 |
| Rules + spell model | 8/12 | 4/12 | 10/12 | 2/12 |
| Rules + diacritic model | 5/12 | 7/12 | 9/12 | 3/12 |

## Targeted ambiguous group: 2 questions per condition

| Condition | Meaning preserved | Meaning corrupted | Protected spans preserved | Protected spans corrupted |
|---|---:|---:|---:|---:|
| Two-rule baseline | 2/2 | 0/2 | 2/2 | 0/2 |
| Rules + spell model | 1/2 | 1/2 | 2/2 | 0/2 |
| Rules + diacritic model | 0/2 | 2/2 | 1/2 | 1/2 |

No `uncertain` or `not_applicable` values were recorded. The protected-span denominator here is the count of annotated *question outputs*, not the number of entities/codes/numbers or a measured extraction recall. The single reviewer did not mark any output not applicable; therefore do not infer every question actually contains a protected span. A consistency check found no `corrupted` label where the raw question and normalized output were identical after NFC normalization. This does not establish correctness of the remaining labels.

These labels provide a human signal of potential harm on a very small, non-blind sample. They do not measure whether useful missing accents or dictionary expansions were fixed, independently adjudicate a gold normalization, or establish population error rates. No second independent review or adjudication has been recorded. The user's prior request for guidance included an illustrative unchanged example; the agent explained the meanings of the labels, but the actual labels were submitted by the user. Preserve potential reviewer influence as a limitation. The targeted two are deliberately not pooled into a random-sample rate.

The human review supports caution about both model candidates on this pilot, particularly diacritic restoration, but cannot answer whether either model improves the complete agreed rules baseline on a held-out set or improves downstream answer quality. The old QA comparison has a weak API-based feasibility pipeline and a different evaluation basis; source-scoped rules have no downstream result. Full rule/dictionary baseline, independently reviewed train labels including useful corrections, final held-out evaluation, credible downstream measurement when available, and target hardware resource checks remain open. No model is adopted and ticket 13 is not closed.

Question-level trace IDs and data are local to Langfuse and `/tmp/zalo-new-project-review.json`; score export `/tmp/zalo-human-queue-scores.json` contains reviewer metadata and must not be committed. Aggregate counts were joined by trace ID with the approved sampling draft; annotations were checked for one score per dimension per trace. The relevant [Langfuse project](http://localhost:3100/project/cmw7styzw002hmm3efrl4c6xk) contains the review queue and historical experiment replays.

## Post-hoc check of the accent-only gate

The existing whole-output accent gate was applied retrospectively to the same reviewed outputs. It accepts a model output only if its characters match the rules output after removing Vietnamese diacritics; otherwise it falls back to the rules output. Because the gate returns exactly one of the two already-reviewed strings, this analysis reuses the user's score for that selected string. It does not create a new human review or test entity correctness beyond the original two labels.

| Random group, 12 questions | Fall back to rules | Accepted model changes | Selected output marked meaning corrupted | Selected output marked protected spans corrupted |
|---|---:|---:|---:|---:|
| Spell gate | 5 | 1 | 0 | 0 |
| Diacritic gate | 6 | 3 | 1 | 0 |

On each of the two targeted questions, both gates fell back to rules and the selected rules output had both labels preserved. The gate still accepted a meaning-corrupting accent-only change in the random group, illustrating that adding or changing accents can change a word's meaning. The protected-span category is question-level, not an entity recall or per-span rate; the very small sample, single non-blind reviewer, absence of useful-correction labels, and development-set contamination all apply. The gate also rejects potentially useful non-accent corrections. This post-hoc observation is a hypothesis for a prospective fresh evaluation, not a new model selection decision, validated safeguard or evidence of downstream gain.

The user-marked problematic changes include changes of business action (selling versus buying), omissions of a word that changes the question, and altered units. These are qualitative observations of the reviewed sample, not estimates of frequency.

Recalculate the post-hoc table from the local score export and approved queue draft:

```bash
.venv/bin/python -m scripts.experiments.analyze_review_gate \
  --draft /tmp/zalo-new-project-review.json --scores /tmp/zalo-human-queue-scores.json \
  --spell /tmp/zalo-qa-eval-spell.json --diacritic /tmp/zalo-qa-eval-diacritic.json
```

The analyzer requires one annotation per dimension and trace and verifies matching rule inputs. Raw data, trace IDs, and scores remain outside the repository. Because the gate was considered after reviewing outcomes and the rule baseline is incomplete, a prospective comparison must lock the method and sampling before independent labels are collected.
