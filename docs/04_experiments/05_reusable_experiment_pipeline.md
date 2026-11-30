---
id: "05_reusable_experiment_pipeline"
title: "Reusable train-only normalization and QA experiment"
category: "experiments"
status: "prototype"
last_updated: "2026-11-08"
author: "Codex"
model: "GPT-6"
role: "Experimenter"
tags: [evaluation, normalization, reproducibility]
---

# Reusable train-only normalization and QA experiment

`scripts/experiments/run_normalization_qa.py` orchestrates the current **experimental**, train-only comparison. It is not a production preprocessor, a validated benchmark or a submission pipeline. It runs the unchanged, two-rule, spell-model and diacritic-model conditions; the QA stage sends train questions and source previews to a fixed free OpenRouter model. Never run this pipeline against public/private test data, and never rely on it for offline challenge inference.

## Inputs and outputs

- A train sample JSON made by `prepare_normalization_labels.py`, with chosen business folders, sampling seed and unique question IDs. Final evaluation needs independently held-out businesses and verified labels; the existing samples have the limitations in the result reports.
- The two model directories and Python environments used in the earlier pilot. The orchestrator checks the model `model.safetensors` SHA-256 against the documented pinned revisions and refuses a mismatch.
- An output directory outside the repo. `manifest.json` stores the sample hash, train file hashes, source script hashes, selected model revisions, local dependency versions and fixed QA endpoint. The directory also holds per-question normalization outputs, API prompts/responses and query outputs, which contain competition train data and must not be committed.
- The QA stage needs `OPENROUTER_API_KEY` in the project `.env` or environment. The key is not included in the manifest or command-line arguments. Provider behavior can change despite fixed model name and temperature.

Example, after preparing the environments and downloading the exact model revisions described in [the pilot](00_normalization_pilot.md):

```bash
.venv/bin/python -m scripts.experiments.run_normalization_qa \
  --sample /tmp/train-sample.json \
  --spell-dir /tmp/zalo-normalization-model \
  --diacritic-dir /tmp/zalo-diacritic-model \
  --normalizer-python /tmp/zalo-normalization-eval/bin/python \
  --qa-python "$PWD/.venv/bin/python" \
  --run-dir /tmp/datamate-eval-run --stage all
```

Use `--stage prepare` to write and inspect a manifest without inference or API calls, `--stage normalize` for local normalization, and `--stage qa` for the online QA experiment. Use `--resume` to continue an existing run only if the input data, model weights, code and recorded package versions still match the manifest; saved normalization outputs are also checked against their recorded hashes. Existing batches are retained only if their runner hash and input questions match; the tool does not silently retry or overwrite them. A provider/model-response error remains visible. A new run directory is required when the fingerprint changes.

The summary reports each condition and paired per-question improvements, regressions and mean PA delta versus rules. It includes only businesses for which all four conditions have an observed model response; malformed model text counts as a pipeline abstention, while a transport failure remains unscored and makes the paired run incomplete. The local scorer approximates official matching and is not the organizers' implementation. Paired outputs do not establish that a model should be adopted: the QA pipeline is weak, the baseline is incomplete, and independent normalization/entity labels and target hardware measurements remain outstanding.

## Current provider status

A diagnostic request on 2026-11-08 returned HTTP 429 with `free-models-per-day`; the account key remained active. This is a free-tier quota condition, not a scored QA answer. Do not repeatedly retry until the quota resets or the user explicitly changes the service arrangement.

## Context-gated rules prototype

`contextual_rule_baseline.py` is a separate development prototype, not the two-rule baseline used in the published QA experiment. It keeps the raw question and candidate record, accepts explicitly supplied source-protected NFC spans and a source-coverage state, and promotes a small set of rule candidates only when a specific context trigger is present, declared source coverage is complete, and no supplied protected span or numeric/code candidate overlaps. Partial, failed or absent coverage leaves the primary text unchanged. Complete coverage means only that the caller says a scan completed; it does not prove all names and aliases were recognized. Its rules remain unvalidated hypotheses, and Telex/VNI, dictionary coverage and ambiguity handling are incomplete. `source_protection_scan.py` can now supply candidate spans by scanning supported train files for whole-cell normalized token matches of one to ten tokens. Complete coverage means that this narrowly defined scan finished without reported file errors, not that all entity names or aliases were found. Source cell types and semantics are not classified; headers or ordinary values can be false positives. On an already-inspected 60-question development sample from six businesses, it scanned 24 supported files without reported errors, found at least one lexical match in 31 questions and promoted 17 candidate changes across 16 questions. The combined local scan and rules took 4.41 s on this Mac in one run; these are unlabelled development counts, not recall, precision, quality or target-hardware timings. Prior QA scores used a different two-rule baseline and are not comparable to this prototype. Synthetic tests verify gating and overlap behavior; do not substitute this prototype into a final benchmark or production pipeline without development validation and a fresh locked evaluation.

## Reviewed protected-span scoring

`scripts/experiments/score_protected_spans.py` computes a conservative literal NFC-alignment check for reviewed `entity`, `code`, `number`, `date` and `unit` spans across the same set of condition outputs. Input is local JSON: labels contain `split: "train"`, records with `id`, `raw_question` and `spans`; each span records raw code-point `start`/exclusive `end`, `kind`, `status`, `verdict`, `annotator` and `reviewer`. Variants map each question ID to condition/output strings. Only `status: "reviewed"`, `verdict: "accepted"` spans with a named reviewer different from the annotator enter the denominator; rejected, unresolved and unmappable spans are reported separately. The script checks that every question has the same condition set. Example syntax: `python -m scripts.experiments.score_protected_spans /tmp/reviewed-labels.json /tmp/variants.json`. These files contain train data and remain outside the repo.

This measures literal contiguous NFC alignment, not semantic intent or entity-link correctness. Repeated text can lead to ambiguous alignments; a named different reviewer is not proof of independent review. All natural-question span labels prepared so far remain unreviewed, so no real quality result has been computed from this script. Synthetic regression cases verify Unicode boundaries, edits and exclusion of unresolved proposals.

## Reviewed normalization-string scoring

`scripts/experiments/score_normalization_labels.py` reports strict exact NFC match against a reviewed set of accepted normalization strings, overall and per business. Label JSON must have `split: "train"` and records with `id`, `business_id`, `status`, `alternatives_complete`, `accepted_normalizations`, `annotator` and `reviewer`; variants map the identical set of IDs to condition/output strings. It excludes and counts unresolved records, incomplete alternatives and self-reviews; invalid outputs are reported separately. Matching is deliberately strict and does not infer semantic equivalence, so a valid paraphrase absent from the accepted list can be counted as a non-match. Named reviewers and a completeness flag do not prove review quality. No current natural-question label set satisfies this schema as independently reviewed, so no actual accuracy has been calculated.

## Langfuse review and replay

After the dataset goal, train source, schema and a draft have been approved, `langfuse_publish_train_dataset.py --sample ... --dataset ... --approved` can publish a nonempty train sample using the Langfuse CLI. The flag records operator intent; it does not replace actually obtaining approval. The Langfuse public/secret keys and local URL are read from `.env` and never passed as command-line arguments. Publishing a dataset is separate from running the normalization/QA stages.

To inspect whether an existing dataset and stored outputs align before creating replay traces, run:

```bash
/tmp/zalo-langfuse-env/bin/python -m scripts.experiments.langfuse_replay_qa \
  --dataset DATASET_NAME --sample /tmp/train-sample.json \
  --spell /tmp/datamate-eval-run/spell.json \
  --diacritic /tmp/datamate-eval-run/diacritic.json \
  --results /tmp/datamate-eval-run/batches \
  --condition raw --run-label NEW_UNIQUE_LABEL --validate-only
```

The validation compares dataset IDs, train question text, as-of dates and reference answer objects, as well as the four batches' IDs and submitted question variants. Remove `--validate-only` to create one historical replay run after confirming the inputs; repeat with `rules`, `spell` and `diacritic`, using a label not already used for that condition. A CLI check rejects an existing run name instead of silently merging it. Items from businesses with missing or unobserved conditions receive no paired PA score. Replay output includes the submitted question variant, answer, SQL, query result and error status. Replay traces are not original model-call traces; they cannot recover provider timing, token usage or intermediate reasoning. SDK used for the initial replay: `langfuse==5.2.0`; initial CLI/API schema reported 4.71.0, and the local server reported 4.72.0.

## Verification and historical results

The local normalizer was rerun through the orchestrator on the 60-question exploratory sample and reproduced 60/60 outputs for each model. Resume rejected an intentionally modified normalization artifact, then succeeded after it was restored. An earlier version of resume was exercised against saved batches and reproduced the corrected 60-question score summary without making new API calls; the current version adds stricter provenance checks. A synthetic, mocked-provider test exercises creation of four condition batches, a resume with no network calls and an explicit retry of one archived transport failure; a real end-to-end smoke run reached HTTP 429 before producing paired results. The stricter current full API workflow has not yet been verified end-to-end. The original batch runner used for the reported experiment is preserved as `scripts/experiments/archive/openrouter_batch_qa_v1.py` with its original hash. Run the small regression suite with `.venv/bin/python -m unittest discover -s scripts/experiments/tests -q`. Corrected exploratory scores and Langfuse replays are in [the results](04_qa_batch_results.md).

> [!INFO] **Agent Attribution**
> Prepared by **Codex (GPT-6)** on 2026-11-08 for the train-only experiment.
