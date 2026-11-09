---
id: "09_phase_1_reference_generation"
title: "Phase 1 development reference generation"
category: "experiments"
status: "development"
last_updated: "2026-11-09"
author: "OpenAI Codex"
model: "openai-codex/gpt-6.1-terra"
role: "Implementation engineer"
tags: [phase-1, normalization, provenance, train-only]
---

# Phase 1 development reference generation

`scripts/experiments/phase1_reference_questions.py` creates unreviewed proposals, not labels approved for training or evaluation. It reads the pinned train question file and the six-business [holdout manifest](08_phase_1_evaluation_holdout.md); requests for any reserved business fail before model invocation. It does not read public/private test questions or train answers. The OMP SDK runs only during development, never at inference.

## Setup and execution

Install `@oh-my-pi/pi-coding-agent@18.18.3` into a separate SDK root with Bun. The package declares Bun >= 1.4.4. Authenticate the selected OMP model separately. For example:

```bash
mkdir -p /tmp/datamate-omp-sdk
bun add --cwd /tmp/datamate-omp-sdk @oh-my-pi/pi-coding-agent@18.18.3
.venv/bin/python -m scripts.experiments.phase1_reference_questions \
  --sdk-root /tmp/datamate-omp-sdk --model openai-codex/gpt-5.6-luna \
  --thinking low --businesses biz_101 --limit 3
```

The generator saves each run under git-ignored `data/phase1_reference_questions/`: instructions, per-question prompts, captured provider request, raw OMP events and stderr, configuration and JSONL records. The SDK session uses a complete system-prompt replacement, isolated settings, no ambient tools, and no model fallback; an absent request capture prevents publishing that record. The captured provider payload is the OMP transport hook's payload, not an independently captured network packet. Record-level structural checks do not establish semantic correctness; human review is mandatory. The generator does not consult business source evidence, so it instructs the model to preserve potentially protected names, codes and numbers.

## Observed development runs

Two isolated GPT-5.6 Luna (`low`) runs produced three unreviewed records each, for `biz_101` and `biz_102`. Their source text, offsets, captured instructions and model selector were checked; these runs predate the explicit completion marker. Later runs produced one unreviewed record each for `biz_103` and `biz_108` with completion markers. These are initial samples, not the complete development corpus. Local smoke runs used Bun 1.3.12, below the SDK's declared minimum; rerun with a supported Bun version for a supported environment.

## Earlier diagnostic run

The first exploratory CLI run at `20261109T140158Z-0e7db9c63d794826b2629742b01d00ab` used GPT-6 Luna and produced one proposal, but is **not a valid reference run**: OMP CLI adds generated instructions not captured by its `--system-prompt` file. Do not use that record for training or evaluation. Four subsequent CLI attempts failed with provider rate limits. The local OMP memory backend was `off`; no holdout exposure was observed, but the initial CLI setup did not guarantee isolation under other configurations.

> [!INFO] **Agent Attribution**
> Prepared by **OpenAI Codex (openai-codex/gpt-6.1-terra)** on 2026-11-09.
