---
id: "06_source_rule_development"
title: "Source-scoped rule and model development probe"
category: "experiments"
status: "prototype"
last_updated: "2026-11-08"
author: "Codex"
model: "GPT-6"
role: "Experimenter"
tags: [normalization, evaluation, reproducibility]
---

# Source-scoped rule and model development probe

> **Agent Attribution:** This development experiment and report were prepared by Codex (GPT-6).

The source-scoped rules prototype and both pinned local models were run on the same 60 train questions previously inspected for QA and profiling. Models received the new rule output, not the earlier two-rule output. This sample is development data, not an independent holdout. The earlier downstream QA numbers cannot be attributed to this different baseline. No human gold labels or downstream QA outcomes exist for this run.

| Condition | Outputs changed vs raw | Changed digit sequences | Missing lexical surfaces | Questions with missing surfaces | Mean model time | Peak process RSS |
|---|---:|---:|---:|---:|---:|---:|
| Source-scoped rules | 16/60 | 0/60 | 0/52 | 0/60 | — | — |
| Rules + spell model | 39/60 | 1/60 | 0/52 | 0/60 | 0.089 s | 853 MB |
| Rules + diacritic model | 49/60 | 0/60 | 10/52 | 9/60 | 0.160 s | 1,208 MB |

A lexical surface means a distinct NFC case-folded question substring matched to a complete cell in the scanned train sources for that question. The detector found 52 such question/surface pairs. Presence is checked as a substring anywhere in the output. These are not verified named entities: source headers or ordinary words may match, aliases and partial cells may be missed, and retaining a string elsewhere does not prove semantic preservation. Changed digit sequences are a mechanical signal, not an adjudicated corruption count. The nine diacritic cases and the spell digit change warrant human inspection, not automatic rejection or adoption. Full per-business summaries and question-level inputs/outputs remain outside the repo under `/tmp/zalo-source-baseline-*`.

CPU timings are warm, single-instance model inference on the local 16 GB Mac with four threads, greedy decoding, batch size one, separate runs and no preprocessing/QA; process RSS includes Python and dependencies. They do not measure target GPU latency, VRAM, or full challenge runtime. Model provenance, weight hashes, licences and Hub versus runtime parameter counts are documented in [the pilot](00_normalization_pilot.md).

## Reproduce

Use a train sample prepared and verified by the existing pilot workflow, local pinned models, and an output directory outside the repository. Source scan reads train files; intermediate files include train question text and should not be committed.

```bash
.venv/bin/python -m scripts.experiments.prepare_source_baseline --sample /tmp/zalo-qa-eval-sample.json --output /tmp/zalo-source-baseline-inputs.json
HF_HUB_OFFLINE=1 /tmp/zalo-normalization-eval/bin/python -m scripts.experiments.source_rule_model_probe --inputs /tmp/zalo-source-baseline-inputs.json --model-dir /tmp/zalo-normalization-model --candidate spell --output /tmp/zalo-source-baseline-spell.json
HF_HUB_OFFLINE=1 /tmp/zalo-normalization-eval/bin/python -m scripts.experiments.source_rule_model_probe --inputs /tmp/zalo-source-baseline-inputs.json --model-dir /tmp/zalo-diacritic-model --candidate diacritic --output /tmp/zalo-source-baseline-diacritic.json
.venv/bin/python -m scripts.experiments.compare_source_rule_probe --inputs /tmp/zalo-source-baseline-inputs.json --spell /tmp/zalo-source-baseline-spell.json --diacritic /tmp/zalo-source-baseline-diacritic.json
```

The probe uses local-only loading, validates question identity against train, verifies the pinned weight checksum, and records hashes of the other model files, the input and probe script, plus Python and package versions. Unlike the larger [experiment orchestrator](05_reusable_experiment_pipeline.md), it does not fingerprint source data or support resume. A later run with these checks reproduced the earlier model text on 60/60 questions for both candidates; the table retains timings from the original run. Output paths must not already exist. This separate prototype does not replace the validated-resume QA orchestrator.

## Human review queue

A user-approved Langfuse queue holds 42 pending historical replay traces, comprising 12 randomly selected and two targeted ambiguous train questions across the three **earlier** rules, spell and diacritic conditions. The two categorical dimensions are meaning preservation and protected names/codes/numbers/dates/units; uncertain and not-applicable options are available as appropriate. The traces are historical replays, not original API traces, and expose condition information, so the review is not blinded. The queue does not review the new source-scoped baseline in this report. The user subsequently completed all 42 items; the [human review report](07_human_review_pilot.md) summarizes those labels and their limitations. The targeted two are reported separately from the random 12.

The original queue (`cmw7sr6f90003mm3e4pzyzrg2`) was created in a different project. After the user corrected credentials, the same approved selection and dimensions were recreated in `ZaloChallenge - Data Mate`: queue ID `cmw7sx99t002pmm3eqvegzuwi`, with 42 items pending at creation. Re-publish/resume this project-specific draft with `python -m scripts.experiments.publish_langfuse_review --draft /tmp/zalo-new-project-review.json --approved`; the publisher checks existing configurations and items before adding missing traces. Obtain explicit approval again for a materially different queue or metric set.

## Preparing a downstream QA run

The reusable adapter produces the input format accepted by the existing QA batch runner without making a provider call:

```bash
.venv/bin/python -m scripts.experiments.adapt_source_rule_qa \
  --sample /tmp/zalo-qa-eval-sample.json \
  --inputs /tmp/zalo-source-baseline-inputs.json \
  --spell /tmp/zalo-source-baseline-spell-verified.json \
  --diacritic /tmp/zalo-source-baseline-diacritic-verified.json \
  --outdir /tmp/zalo-source-qa-prepared
```

The adapter checks sample-to-train identity and pairing, requires the pinned model weight hashes recorded by the newer probes, refuses to overwrite an existing output directory, and writes a manifest with input and output hashes. The prepared `spell.json` and `diacritic.json` carry the same source-scoped rule text for all conditions; pass those files as `--spell` and `--diacritic` to `scripts.experiments.openrouter_batch_qa`, with the same `--sample` and a new external `--outdir`. Use the resulting batches with the existing scoring/replay tools only after checking provenance and locking a suitable protocol. This is a separate development path: it is not integrated into the resumable orchestrator and does not add that orchestrator's complete manifest or resume protections. The 60 prepared cases were checked for paired IDs and raw/rule equality. No QA calls or downstream results were generated from these inputs; the free provider recently returned a daily quota error. The inspected sample and incomplete baseline are unsuitable for a final holdout conclusion.

A local integration smoke check used one train question and a mocked provider to pass all four adapted conditions through the actual QA batch runner; each generated request contained its intended paired question variant. It made no external calls and produced no QA quality evidence.
