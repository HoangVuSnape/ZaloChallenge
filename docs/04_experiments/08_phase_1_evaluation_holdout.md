---
id: "08_phase_1_evaluation_holdout"
title: "Phase 1 evaluation holdout manifest"
category: "experiments"
status: "retired"
last_updated: "2026-11-09"
author: "OpenAI Codex"
model: "openai-codex/gpt-6.1-terra"
role: "Evaluation engineer"
tags: [phase-1, evaluation, train-only, holdout]
---

# Phase 1 evaluation holdout manifest

## Purpose and selection

> **Retired 2026-11-09.** The reference generator now processes every train question, including these six businesses; they are development data and this manifest no longer reserves anything. Keep it only as a record of the selection and protocol. A new fresh evaluation set must be selected before any fresh-set claim.

This manifest records the six train businesses reserved for Phase 1 evaluation before reference normalized questions are generated or reviewed. It supplies the selection pending in [the canonical spec](../02_data_normalization/01_phase_1_preprocessing_spec.md) §3.0; it does not claim that evaluation, labeling, independent review, or baseline freezing has happened. The IDs are for data partitioning, never inference logic.

Selection was deliberate, using train business README descriptions, file inventories and per-business question counts, not labels or individual question text. The resulting sample is not a probability sample of businesses and cannot support population-level inference about businesses or private test. Choose varied industries and layouts, balancing source diversity against avoiding known development exposure:

| Business | Train questions | Selection rationale | Question inclusion probability |
|---|---:|---|---:|
| `biz_104` | 119 | Two exported XLSX files; product names rather than product IDs link sources | 10/119 |
| `biz_113` | 40 | Building-materials handwritten, single-sheet ledger without order or customer IDs | 10/40 |
| `biz_116` | 118 | Building-materials export with different lists in one multi-sheet workbook | 10/118 |
| `biz_117` | 118 | Building-materials handwritten monthly sheets plus delivery, price and inventory workbooks | 10/118 |
| `biz_120` | 118 | Pharmacy export, multiple linked workbooks and monthly invoice sheets | 10/118 |
| `biz_129` | 118 | Food-service business with five linked CSV files | 10/118 |

The 16 businesses eligible under §3.0 are `biz_104`, `biz_106`, `biz_109`, `biz_111`, `biz_113`, `biz_116`, `biz_117`, `biz_118`, `biz_120`, `biz_121`, `biz_122`, `biz_123`, `biz_124`, `biz_126`, `biz_128`, `biz_129`. They exclude the pilot holdout (`biz_105`, `biz_107`, `biz_110`, `biz_115`, `biz_127`, `biz_130`), QA feasibility sample (`biz_102`, `biz_108`, `biz_112`, `biz_114`, `biz_119`, `biz_125`) and entity-surface sample (`biz_101`, `biz_102`, `biz_103`).

The earlier development pilot also inspected question text from `biz_101`, `biz_106`, `biz_111`, `biz_118`, `biz_123`, and `biz_124` ([pilot](00_normalization_pilot.md), `scripts/experiments/normalization_probe.py`); these are excluded as well. In particular, the sole train SQLite business `biz_123` was inspected. This holdout therefore does **not** provide fresh SQLite evaluation; test SQLite separately with synthetic fixtures and disclose the limitation. Business READMEs were consulted for selection, so source layouts are not blind.

## Question sampling protocol

After freezing the baselines, candidate revisions and development-derived thresholds, and only in the isolated evaluation workflow, sample exactly ten train questions per selected business without replacement. Use Python 3.12.13 `random.Random(20261109)`, one RNG instance, businesses in the exact order in the table, and each business's records in their original `questions.jsonl` line order. Call `rng.sample(records, 10)` once per business, sequentially. Each question within a selected business has inclusion probability 10/N as above; selection is not stratified by type, difficulty or label. Business selection was purposive, so no random business inclusion probability or overall population inclusion probability is claimed.

> [!NOTE]
> This manifest is retired. The hash of `scripts/experiments/prepare_normalization_labels.py` cited below is for the version before the local data reorganization (`data/train/train/` became `data/raw/train/`); only data paths changed in that script.

Input: `data/raw/train/questions.jsonl`, SHA-256 `b258ebd978a6d51b3b0b431b26926f958e56522beeb7da2984fea8333e21cec1`. Verify the hash before sampling; if it differs, stop and record a new dataset/version and protocol rather than silently resampling. Also check unique question IDs and the six counts above. The local existing `scripts/experiments/prepare_normalization_labels.py` implements this procedure with SHA-256 `d54d838e5620ca91a417ec38b3d7b088af7cc934583375d9be71ad4489d0fa7f`; verify its hash first. From the repository root, after freezing:
```bash
.venv/bin/python -m scripts.experiments.prepare_normalization_labels \
  --businesses biz_104 biz_113 biz_116 biz_117 biz_120 biz_129 \
  --seed 20261109 --per-business 10 \
  --output /tmp/phase1-evaluation-holdout.json
```

The tool writes an unlabelled template with IDs and question text outside the repository and refuses to overwrite it. Keep this local sample, subsequent labels, and any question-level outputs out of git and out of development access. Record the resulting local file's SHA-256 and evaluation provenance when created. Do not generate the template merely to verify the selection: it would expose question text before the protocol is frozen.

For a metadata-only check of this manifest, the deterministic draw was reproduced twice in memory before freezing; no sampled IDs or question text were displayed or saved. This was not reference generation, labeling or review. The formal evaluation template is not yet created.

## Isolation and limitations

Exclude **all questions** from these six businesses—not just the 60 sampled questions or their answers—from reference generation, review, fine-tuning, and rule, prompt or threshold development. Development data consists of the other 24 train businesses; do not use public/private test questions for reference generation or their answers for fitting. Holdout questions and labels are accessed separately only after freezing; use source-grounded labels, record unresolved cases, and independently review at least 20% of labels including ambiguous and randomly selected cases. Independent review requires a different person; if unavailable, report it as not performed.

The [raw-table and question profiles](../02_data_normalization/00_raw_table_profile.md) covered all train businesses in aggregate. The [candidate-only development scan](00_normalization_pilot.md#candidate-only-rule-prototype) also processed all 2,447 train questions outside its then-reserved pilot set, which includes every business in this manifest. These prior aggregate exposures and this manifest's README-based selection mean the businesses are not wholly untouched; no claim of absolute blindness or unqualified independence is justified. The scan reported aggregate counts, not reviewed labels; if its question-level outputs or any other held-out findings were used to guide development, treat the affected businesses as development data, not fresh evaluation data.

If any reserved question reaches reference generation or review before freezing, or if held-out labels or findings influence a rule, prompt, threshold, model or other development choice, record the exposure and retire the affected set for that assessment. Reserve a different unseen business-held-out set before the final assessment. If too few genuinely unseen businesses remain, explicitly report the limitation rather than relabeling an exposed set as fresh. Report per-business outcomes, small sample sizes, uncertainty, coverage and unresolved labels; no evaluation results are asserted here.

> [!INFO] **Agent Attribution**
> Prepared by **OpenAI Codex (openai-codex/gpt-6.1-terra)** on 2026-11-09 from the train inventory and the cited Phase 1 specification and experiments.
