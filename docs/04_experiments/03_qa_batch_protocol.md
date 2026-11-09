---
id: "03_qa_batch_protocol"
title: "Train-only batch QA comparison protocol"
category: "experiments"
status: "planned"
last_updated: "2026-11-08"
author: "Codex"
model: "GPT-6"
role: "Experimenter"
tags: [qa, normalization, train-only, experiment]
---

# Train-only batch QA comparison protocol

This protocol records an exploratory downstream comparison before its model calls. Six train businesses (`biz_102`, `biz_108`, `biz_112`, `biz_114`, `biz_119`, `biz_125`) were deliberately selected for source-layout diversity, outside the twelve businesses used for earlier pilot questions. Ten questions per business were randomly sampled with seed `20261111`; local unlabelled sample SHA-256 is `a1d42b00acd439bc86e7414b3a18d163eb776341d744e8c52284edb8c32ac240`. Earlier aggregate train profiling included these businesses, so this is not a fully untouched business holdout for every development decision. No public/private answers are used.

Compare the unchanged question, the same experimental two-rule input, and each of the two previously pinned normalization model outputs; all variants use the same question IDs and source scope. The QA system is the user-authorized `nvidia/nemotron-3-ultra-550b-a55b:free` OpenRouter endpoint, with temperature zero and bounded generation; it is an evaluation-only external model and exceeds the contest's 15B parameter budget. Its provider may vary and it cannot be used in the final offline image. Send only train questions, train rulebook, business README and bounded raw source metadata/previews; do not send reference answers. Process a group of questions per business/condition to limit API calls. Execute returned SQL only through the experimental restricted SQLite query gate; record failures separately. If source loading reports truncation or failure, do not claim full evidence coverage. Use the local train comparator for typed correctness, wrong and abstain and compute PA per condition, with counts and denominators. Preserve raw prompts, responses, SQL and train-level outputs only outside the repository.

The pre-call SHA-256 hashes of the batch runner (preserved at `scripts/experiments/archive/openrouter_batch_qa_v1.py`), materializer, restricted query gate and local scorer are respectively `9b33e94d071163b248f1a6c0dee0287a95ee383c4da7065a144c502fd9e032bb`, `8fd240d0ed1de724b143ca997ccb687a5e019b9e33146eb4ff18b2e13661548c`, `4c69ff6861f596c45f2d75c48b97318f0623e6e9d7ed7665b3aa2c886de6e441` and `566708546931492bd76a257d199e685f2884dbc5250fc6e3d4e28738267c7aa0`. A provider rate-limit failure stops the run and is not treated as evidence of QA performance.

> [!NOTE]
> The hashes above identify the scripts before the local data directory was reorganized (`data/train/train/` became `data/raw/train/`). `scripts/experiments/archive/openrouter_batch_qa_v1.py` is preserved unchanged and still matches its hash, so it points at the old path. `materialize_train_sources.py` differed from its hashed version only in the data path when it was updated; use git history before the "data layout" commit to reproduce the hashed versions.

This is a **feasibility comparison** of an incomplete QA prototype and a two-rule baseline, not the agreed final normalization evaluation. The QA model was developed against other train questions, the provider is remote and may be nondeterministic, source interpretation remains uncertain, and no independently reviewed normalization/entity labels or target RTX 5090 timings are available. Do not adopt a model or treat the evaluation-only QA model's cost/parameters as an inference budget recommendation. Report coverage, provider failures, unanswered questions, source limitations and any deviations. If results guide development, this sample becomes development data for the changed system. A higher-quality final assessment still needs a validated baseline and independently reviewed train labels.

> [!INFO] **Agent Attribution**
> Prepared by **Codex (GPT-6)** on 2026-11-08 before this comparison's model calls.
