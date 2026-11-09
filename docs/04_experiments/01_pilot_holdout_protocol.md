---
id: "01_pilot_holdout_protocol"
title: "Locked protocol for provisional normalization pilot holdout"
category: "experiments"
status: "locked"
last_updated: "2026-11-08"
author: "Codex"
model: "GPT-6"
role: "Experimenter"
tags: [normalization, train-only, held-out, pilot]
---

# Locked protocol for provisional normalization pilot holdout

This protocol was written before running either candidate on the reserved sample. It evaluates a **partial experimental baseline**, not the fully specified Phase 1 normalizer. It does not meet the agreed independent-label review or downstream QA requirements. No model may be adopted from this experiment alone. If its results influence changes, this sample becomes development data for those changes; retain fresh businesses for any final assessment.

- Sample: the previously reserved six train businesses, ten uniformly sampled questions per business using seed 20261109; source-layout selection is deliberate, not random business sampling. Local unlabelled manifest SHA-256 `2045919a8b2ed0c964cd24f046b291dafe94e93ffd573f44ebaf52baccd5471e`. Questions and IDs remain outside the repository.
- Conditions: unchanged; NFC plus the two literal experimental expansions; each of the two previously pinned models applied to the rules result, with and without the existing whole-output accent-only gate. Pinned source hashes: inference script `3da51df3e34e33db488d9ecf543fc9fa3329f99100981e84d9083e158754e20c`; gate `fefb48d51d55464ab9d9ae304407c6f3458491790779a0d55303a7628d69d512`. Models and checksums are documented in `00_normalization_pilot.md`.
- Inference: CPU, four threads, greedy decoding, one warm-up, max 128 new tokens. Models run sequentially in separate processes; compare exact paired inputs before reporting. Resource measures are process peak RSS and timing, not GPU memory or production latency.
- Predefined descriptive outcomes: model-output changes, ordered digit-sequence changes versus raw, whole-output gate acceptance, and exact reconstruction on synthetic diacritic-stripped versions compared with their original train questions. Report counts and denominators overall and per business where meaningful. The synthetic target is not a verified normalization label; digit-sequence comparison is not complete number/code protection. Do not equate either measure to answer accuracy or entity correctness.
- Gate for adoption: this pilot has no power to authorize adoption regardless of its scores. Completion still requires the agreed rules/dictionary baseline, train-only development-selected thresholds locked ahead of a suitable held-out evaluation, source-based protected-span/normalization labels with independent review, relevant measured performance and an available downstream QA pipeline. Any unavailable outcome is explicitly unmeasured.
- Retain local input, paired output and manifests under `/tmp`; never commit competition data.

> [!INFO] **Agent Attribution**
> Prepared by **Codex (GPT-6)** on 2026-11-08 before the paired pilot holdout run.
