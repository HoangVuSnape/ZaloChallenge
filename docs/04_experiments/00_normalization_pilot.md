---
id: "00_normalization_pilot"
title: "Exploratory small-model normalization pilot"
category: "experiments"
status: "incomplete"
last_updated: "2026-11-08"
author: "Codex"
model: "GPT-6"
role: "Experimenter"
tags: [normalization, train-only, pilot]
---

# Exploratory small-model normalization pilot

## Scope

This is **not** the completed comparison requested by the wayfinder ticket. It tests feasibility and reports observed failure modes. No public/private questions or answers were used. The real-question sample has no independently reviewed normalization or protected-span labels, and the two-rule baseline is not the specified normalizer. The six selected businesses were chosen for diverse source layouts (CSV, multiple XLSX files and SQLite); ten questions were sampled per business using Python's `random.Random(20261108)` in the fixed order in the script. Their text was inspected during setup, so this set must be treated as development data, not a final blind held-out evaluation. The human-confirmed evaluation design requires a fresh held-out set after development and independent review of at least 20% of labels.

## Candidate and method

The candidate is [`nrl-ai/vn-spell-correction-small`](https://huggingface.co/nrl-ai/vn-spell-correction-small) revision `32c09da013861cab106aca255949f6871a501965`, Apache-2.0 according to its model card; the Hub reports 131,603,038 stored parameters. The model file's [Hub tree metadata](https://huggingface.co/api/models/nrl-ai/vn-spell-correction-small/tree/32c09da013861cab106aca255949f6871a501965?expand=true) identifies commit `279a928db78e31913dcb2e7a9836e30acbede7ae`, dated 2026-05-01, before the 2026-10-26 cutoff, and SHA-256 `3c45b9c7763840ea2053a5a21eb018fbd5ee6861d875cba7d72b1f857d5ff697`; the downloaded file matched. The card describes fine-tuning MIT-licensed [BARTpho](https://huggingface.co/vinai/bartpho-syllable-base) using a [CC-BY-SA-4.0 training dataset](https://huggingface.co/datasets/nrl-ai/vn-spell-correction-train) derived from Wikipedia and news. This records publishers' claims, not an independent legal audit; no adoption is authorized by this pilot. The runtime count of distinct model parameters is 131,563,008, differing from Hub storage accounting; reserve at least the higher reported count in the 15B inference budget, plus every other inference model. The rest of the system's model budget is not chosen.

Comparison: raw question; NFC plus two experimental replacements (`bao nhiu`, `dthu`); model applied to the latter. This baseline has no complete Telex/VNI handling, contextual ambiguity handling or entity protection; it cannot establish a win against the intended rules and dictionary. Greedy decoding, CPU, four threads, one warm-up, and `max_new_tokens=128`. Evaluation outputs were kept under `/tmp` and contain question text; do not commit them. Run `scripts/experiments/normalization_probe.py` with the pinned local model and a separate environment containing PyTorch, Transformers 4.57.3, sentencepiece and safetensors. The run used offline loading.

## Observations

On 60 real sampled questions, the rules changed 13 and the model output differed from raw in 34. A simple digit-sequence comparison found one model output introduced a number absent from the input; neither raw nor rules changed a digit sequence. Manual inspection found that the model also changed identifiable product names. These counts are failure indicators, not complete entity/code/number corruption rates: no span labels were created and this comparison misses altered semantics and many forms of corruption.

As a separate synthetic stress test, diacritics were removed from all 46 sampled questions that contained them, and each original was used as the exact reconstruction target. Unchanged and rules-only outputs matched 0/46; model output matched 6/46, with digit-sequence changes 0/46. These originals can themselves contain typos, abbreviations and ambiguous names; exact reconstruction is an artificial target, not human-verified normalization, and is not a measure of downstream answer accuracy. The set and synthetic test overlap, and are not representative of naturally occurring noise.

On this 16 GB Apple Silicon machine, model load was 0.45 s; mean question latency was 106 ms on the 60 real questions, and process peak RSS was 964 MB. Includes Python and libraries, not incremental model memory; no VRAM measurement. These measurements are not RTX 5090 results, exclude download and shared later-phase models, and do not establish six-hour feasibility.

## Paired second-model pilot

The same experiment was run with [`nrl-ai/vn-diacritic-vit5-base`](https://huggingface.co/nrl-ai/vn-diacritic-vit5-base), revision `30ea5a9e4a0b9436e18915fd4dbb5876eaee7325`. Its model card declares Apache-2.0, names MIT-licensed `VietAI/vit5-base` as the base, and describes Wikipedia CC-BY-SA-4.0 and news CC-BY-4.0 training sources. The pinned [model-file metadata](https://huggingface.co/api/models/nrl-ai/vn-diacritic-vit5-base/tree/30ea5a9e4a0b9436e18915fd4dbb5876eaee7325?expand=true) reports its weight commit on 2026-05-01 and SHA-256 `0dc3361b608903048dfd00fd8dcb3d6174a6cfd4025394504c722ca2487bf52d`, which matched the downloaded file. These are publisher claims, not independent legal validation. The model has 225,950,976 parameters, about 1.51% of 15B; all other inference models must also fit. If both pilot models were used, their Hub-reported counts total 357,554,014, about 2.38% of 15B, before other models. No model has been adopted.

`python3 -m scripts.experiments.compare_pilot_models /tmp/zalo-normalization-probe.json /tmp/zalo-diacritic-probe.json` verifies matching IDs and input texts before comparison. Both runs use CPU, four threads, greedy decoding, one warm-up and the same two-rule input baseline. They are separate process runs and timings include normal run-to-run effects, not a controlled hardware benchmark.

| Exploratory measure | Spell model | Diacritic model |
|---|---:|---:|
| Synthetic: exact reconstruction of original, 46 examples | 6 | 13 |
| Real: questions with digit-sequence change, 60 examples | 1 | 0 |
| Real: outputs accepted by whole-output accent-only gate, 60 examples | 7 | 17 |
| Three post-hoc selected product surfaces retained exactly | 1 | 3 |
| Mean real-question inference, local Mac CPU | 106 ms | 198 ms |
| Peak process RSS, including runtime and libraries | 964 MB | 1,308 MB |

The 46 artificial targets are original train questions with accents stripped, not independently adjudicated normalizations; the three product surfaces were selected after seeing the first model's errors. None of these measures establishes real normalization quality, rates of entity/code corruption, end-to-end answer quality or statistical superiority. Full-text changes and exact presence are imperfect proxies; the stronger result on this synthetic reconstruction is a reason to investigate, not proof that the model should be added. The gate also remains able to change accents in an entity name. Load times were 0.45 s and 0.14 s respectively; caching and process variation make them unsuitable for target-hardware estimates.

## Follow-up numeric and named-surface probes

Reproduce aggregate and per-business numeric-surface results from the local pilot output with `python3 -m scripts.experiments.normalization_pilot_metrics /tmp/zalo-normalization-probe.json`. Across 60 questions, a regular expression found 84 input digit sequences. Raw, two-rule and gated outputs each had 84, with no question changing the multiset; the unguarded model had 85, adding one sequence in one question. The corresponding descriptive Wilson 95% intervals for the per-question multiset-change count are 0–6.02% (0/60) and 0.29–8.86% (1/60), respectively. These assume independent Bernoulli observations; questions are grouped by business and businesses were deliberately chosen, so the intervals do not justify population or private-test inference. An unchanged multiset can still hide reordering or semantic errors. Per-business output is available from the script.

Separately, three identifiable product-name surfaces in pilot questions were selected manually **after inspecting the model output**, including observed failures. Exact input surfaces survived in 3/3 raw and rule outputs, 1/3 unguarded outputs and 3/3 gated outputs. These three are not a random sample and their selection and labels have not received independent review. A subsequent read-only source scan found all three surfaces within at least one source cell, two as an entire cell and one as a substring; the two whole-cell surfaces were the two changed by the unguarded model. The scan covered 1, 10 and 1 CSV/XLSX/SQLite files in the respective businesses, with no reported read errors, limiting retained matches to 20 per mention. This is lexical source evidence, not proof of entity identity or an entity-link correctness score; the substring case especially requires semantic review. `scripts/experiments/verify_mention_sources.py` reproduces the scan from the local annotation file and writes details outside the repo. XLSX/CSV positions are one-based; SQLite row numbers are scan ordinals, not stable row identifiers. The local annotation file is `/tmp/zalo-pilot-selected-spans.json` and contains train text; keep it outside the repository. These probes do not provide complete number, code or entity corruption rates.

## Source-surface scan of the development pilot

A read-only scan of all CSV, XLSX and SQLite files in the six pilot businesses matched contiguous question phrases of 2–10 tokens (at least eight characters) against whole source-cell values after NFC, lowercase and punctuation-to-token normalization. `scripts/experiments/pilot_source_surface_scan.py` records one source location per pair and verifies the model runs use paired questions. It scans all discovered supported files, reported no file read errors, and found 19 distinct question/surface pairs across 16 of 60 questions. This is not an exhaustive source catalog: short names, substrings of cells, aliases and diacritic differences are missed. A cell may be a header or unrelated value; at least one detected phrase was a column-like expression, so these are not 19 validated entity labels. SQLite row positions are scan ordinals, not stable keys. Detailed question text and locations are in `/tmp/zalo-pilot-surface-scan-v2.json`, outside the repo.

Using the same token normalization to search model outputs, the 19 detected pairs remained present in 19/19 raw and rules outputs, 15/19 spell-model outputs, 17/19 gated spell-model outputs, 17/19 diacritic-model outputs and 19/19 gated diacritic outputs. One gated spell-model output changed a diacritic inside a product surface that also matches a whole source cell. This is concrete evidence that the whole-output accent-only gate cannot protect entity identity. The sample was selected for development, pairs can overlap or repeat by question, surface absence is not by itself proof of semantic error, and these are not population corruption rates or a held-out outcome.

## Source-aware gate on the development pilot

An additional post-hoc experiment in `scripts/experiments/source_aware_guard_probe.py` uses the source-surface scan above as a set of possible protected phrases for each question. It accepts a model output only when all detected phrases remain present under the scan's token normalization and the ordered regex digit sequences are unchanged. Otherwise it falls back to the rules output, or to raw if the rules output also fails. This uses source matches extracted from each input question and business files, not reference answers, but its design was chosen after inspecting pilot failures.

Of 60 pilot questions, 16 had at least one of the 19 automatically detected source-surface pairs. The gate retained 19/19 known pairs for each model and accepted 27 spell-model and 44 diacritic-model changes relative to the two-rule baseline. Retaining the surfaces used to define the gate is a mechanism check, not independent evidence of entity recall, preservation on undetected names or answer quality. It searches for a phrase anywhere in the output rather than checking a source-linked aligned span; names with fewer than two tokens, punctuation changes, non-exact matches, incomplete scans, ambiguous headers, and unseen entities can fail. Digits are only a syntax proxy and unchanged values can still be misused semantically. The two-rule baseline is incomplete; no end-to-end source-discovery latency, target GPU resource usage or benefit threshold was measured. The method is a prototype and is not an adopted safety rule.

## Exploratory whole-output gate

After inspecting the pilot errors, a supplementary gate was applied to the saved outputs. It accepts the model output only when removing Vietnamese diacritics from the entire output and the rules baseline leaves exactly the same characters, case, whitespace and punctuation; otherwise it returns the rules baseline. Reproduce with `python3 scripts/experiments/normalization_guard_probe.py /tmp/zalo-normalization-probe.json`. This is a development experiment chosen after seeing errors, not a pre-registered held-out result.

On the same 60 real questions, it accepted model changes on 7 and the simple digit-sequence check found 0/60 changes versus raw, compared with 1/60 for the unguarded model. On the same 46 synthetic inputs, it accepted 28 changes and matched the original exactly on 6/46, the same count as the unguarded model; each match is an artificial reconstruction target with the limitations above. No quality or protection rate follows from these counts. The gate necessarily rejects all output with changed base letters, digits or punctuation, so it cannot repair Telex or many spelling errors; more subtly, it can still change the accents of an entity name, and it cannot detect a wrong accent interpretation of an ordinary word. Whole-output rejection also discards safe edits when a different span is corrupted. It provides no semantic or entity-preservation guarantee, and the rules baseline itself is not protected by this check.

## Candidate-only rule prototype

`scripts/experiments/rule_candidates.py` records a small provisional set of abbreviation and literal typing candidates, possible number/code spans, the raw question and an NFC primary string. It deliberately does not promote any candidate into the primary string when source-grounded entity coverage is unavailable. Every entry is unvalidated and ambiguous entries retain multiple meanings. Offsets refer to code points in NFC; each candidate also includes a raw code-point span when the normalization boundaries map uniquely and the normalized raw slice agrees, otherwise `null`. This is a narrow prototype: its Telex/VNI coverage is limited to a small syllable vocabulary, and it lacks general syllable validity, robust source-backed protection, contextual validation and number parsing specified in the decisions. It is not the full rules baseline and must not be deployed as one.

A scan of all 2,447 train questions outside the six reserved businesses found at least one candidate on 936 questions and at least one possible number/code span on 1,959. These are overlapping surface counts, not recall, precision or correctness; some matches may be names or codes and unseen errors are missed. The pilot's six businesses are included in this development scan. The reserved sample text was not scanned. In the same 2,447 questions, all 4,407 candidate and possible-number/code spans had a unique mapped raw span; this is a coverage count, not proof that the detected spans or their meanings are correct. A separate synthetic decomposed-accent check verified a composed character maps back to its full original sequence, and an unavailable boundary returns `null`. The `primary` is NFC only, so the candidate representation itself has not yet been evaluated as input to a consumer and gives no evidence of improvement.

## Limited Telex/VNI candidate generator

The experimental [`typing_candidates.py`](../../scripts/experiments/typing_candidates.py) encodes a small explicit vocabulary of Vietnamese syllables into common Telex and VNI forms with tone keys at the end or immediately after the relevant vowel. It reverses those generated forms into candidates, retains collisions, and never promotes a candidate. This is a finite vocabulary probe, not general syllable validation, exhaustive key placement or a validated rule set. VNI forms containing digits can also be product codes or numbers and remain protected candidates. Five self-generated cases, including Telex and VNI, passed targeted checks; this checks known transformations, not real-world accuracy.

On the same 2,447 development questions, 91 had at least one generated typing candidate. This count is unlabelled and may include valid words or names. The development vocabulary and example rules were chosen during exploration, so this result is not held-out evidence.

## Preparation for a fresh sample

A separate unlabelled train sample template was generated locally with `scripts/experiments/prepare_normalization_labels.py`, seed `20261109`, ten questions per business, for `biz_105`, `biz_107`, `biz_110`, `biz_115`, `biz_127`, `biz_130`. These were chosen from business README descriptions to cover multi-sheet handwritten records, a single-sheet file, a CSV invoice file, multiple exported workbooks and linked CSV files. Source-layout diversity is not proof of language diversity or representativeness. The template is at `/tmp/zalo-normalization-reserved-template.json`, is unlabelled and has not been independently reviewed. It is preparation, not a completed blind evaluation; freeze the baseline, protocol and thresholds before reading or annotating its questions. The file contains question text and stays outside the repository.

## Prototype regression checks

Run `.venv/bin/python -m unittest discover -s scripts/experiments/tests -v` for four small behavioral checks: decomposed Unicode span mapping, unresolved abbreviation preservation, representative Telex/VNI candidates and fallback when a detected source surface or digit changes. These checks passed locally; they do not establish recall, semantic correctness, complete entity safety or readiness for inference.

## Remaining work and decision status

Do not adopt or reject the model from this pilot. Build the actual rules and dictionary baseline, source-grounded protected-span and normalization labels, and independent label review. Lock measures and thresholds using development data, reserve a new six-business held-out sample, then compare unchanged, rules and guarded model candidates on identical questions, with per-business counts and uncertainty. Measure latency and memory on target hardware. No downstream answer quality was measured because the later-phase QA pipeline does not exist; it cannot be inferred from the synthetic reconstruction score. The required independent-review and downstream evidence remain outstanding.

> [!INFO] **Agent Attribution**
> Prepared by **Codex (GPT-6)** on 2026-11-08 from an exploratory local run.
