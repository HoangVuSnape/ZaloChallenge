---
id: "vi_normalization_models"
title: "Survey: small Vietnamese diacritic-restoration and spelling/teencode models"
category: "research"
status: "draft"
last_updated: "2026-11-08"
author: "Claude Code"
model: "Claude Opus 5.5"
role: "Researcher"
source_ref: "GitHub issue #6 (part of #2)"
tags:
  - research
  - normalization
  - diacritics
  - spelling
  - teencode
---

# Survey: small Vietnamese diacritic-restoration and spelling/teencode models

## Objective

Find public models under ~1B parameters that restore Vietnamese diacritics or fix
spelling/teencode, and record what the competition rules require for each: source,
revision, release date, licence, parameter count, reported accuracy and runtime cost.
Answers issue #6.

## Context and constraints

- Around 26% of questions have no diacritics; many contain teencode or typos.
- **Release cutoff.** The official rules
  ([`Official_competition_rules.md`](../00_reviews/Official_competition_rules.md) §2) say weights must be
  public **before 26 October 2026**. (An earlier draft of this survey wrongly used
  1 October 2026; rows judged against that date have been corrected.)
- The licence must "permit such use". `AGENTS.md` asks for a permissive licence.
  Non-commercial (NC) licences are marked ✗ below.
- Total parameters across all inference models ≤ 15B. Every candidate here is
  0.1–0.6B, so 1–4% of the budget.
- Reference hardware: 2 × RTX 5090, 6 h for the whole private test.

## How the data was collected

- Metadata (commit SHA, commit dates, licence tag, `safetensors.total` parameter count,
  file sizes) came from the Hugging Face Hub API (`/api/models/{id}`,
  `/api/models/{id}/commits/main`, `/api/models/{id}/tree/main`) on 2026-11-08.
- Accuracy figures are copied from each model card or paper. **None were reproduced here.**
  Most come from the authors' own benchmarks, and few use a shared test set.
- "Params" is the exact `safetensors.total` where the Hub reports it. Otherwise it is
  estimated from fp32 file size ÷ 4 bytes, marked "≈".
- "Release" is the date of the first commit. "Rev" is the latest commit on `main`, which
  is the revision to pin.

## Review note (2026-11-08)

Candidate labels in the table are preliminary: a repository first-commit date and a licence tag alone do not establish that the exact model weights were publicly available before the cutoff or that all relevant rights permit use. Verify the pinned weight revision, provenance and licence before adoption. Reported quality and runtime are not reproduced measurements.

## Summary table

Legend: ✓ OK · ⚠ check before use · ✗ excluded under current rules.

| # | Model | Task | Params | Licence | First commit / pinned rev date | Rule status |
|---|---|---|---:|---|---|---|
| 1 | [nrl-ai/vn-spell-correction-base](https://huggingface.co/nrl-ai/vn-spell-correction-base) | typos + diacritics | 226M | Apache-2.0 | 2026-04-30 / 2026-08-16 | ✓ |
| 2 | [nrl-ai/vn-diacritic-vit5-base](https://huggingface.co/nrl-ai/vn-diacritic-vit5-base) | diacritics only | 226M | Apache-2.0 | 2026-04-29 / 2026-08-16 | ✓ |
| 3 | [Toshiiiii1/Vietnamese_diacritics_restoration_5th](https://huggingface.co/Toshiiiii1/Vietnamese_diacritics_restoration_5th) | diacritics | 226M | Apache-2.0 | 2024-05-16 / 2024-05-16 | ✓ (no model card) |
| 4 | [nrl-ai/vn-spell-correction-small](https://huggingface.co/nrl-ai/vn-spell-correction-small) | typos + diacritics | 132M | Apache-2.0 | 2026-04-30 / 2026-08-16 | ✓ |
| 5 | [nrl-ai/vn-diacritic-small](https://huggingface.co/nrl-ai/vn-diacritic-small) | diacritics | 132M | Apache-2.0 | 2026-04-30 / 2026-08-16 | ✓ |
| 6 | [nrl-ai/vn-diacritic-vit5-base-onnx-int8](https://huggingface.co/nrl-ai/vn-diacritic-vit5-base-onnx-int8) | diacritics (CPU) | 226M (int8) | Apache-2.0 | 2026-05-01 / 2026-08-16 | ✓ |
| 7 | [peterhung/vietnamese-accent-marker-xlm-roberta](https://huggingface.co/peterhung/vietnamese-accent-marker-xlm-roberta) | diacritics (token tagging) | ≈560M | Apache-2.0 | 2022-02-23 / 2024-06-24 | ✓ |
| 8 | [bmd1905/vietnamese-correction-v2](https://huggingface.co/bmd1905/vietnamese-correction-v2) | typos + diacritics | 396M | Apache-2.0 | 2024-04-16 / 2024-04-17 | ✓ |
| 9 | [bmd1905/vietnamese-correction](https://huggingface.co/bmd1905/vietnamese-correction) | typos + diacritics | 420M | Apache-2.0 | 2023-02-26 / 2024-04-17 | ✓ |
| 10 | [yammdd/vietnamese-diacritic-restoration-v2](https://huggingface.co/yammdd/vietnamese-diacritic-restoration-v2) | diacritics | ≈396M | MIT | 2025-12-22 / 2025-12-24 | ✓ (TF weights only) |
| 11 | [chamdentimem/ViT5_Vietnamese_Correction](https://huggingface.co/chamdentimem/ViT5_Vietnamese_Correction) | correction | 226M | MIT | 2024-05-28 / 2024-06-05 | ⚠ unknown training data |
| 12 | [visolex/visobert-normalizer-mix100](https://huggingface.co/visolex/visobert-normalizer-mix100) | teencode / lexical normalization | ≈98M | **none on card** | 2025-12-24 / 2025-12-24 | ⚠ unclear licence; `trust_remote_code` |
| 13 | [nmcuong/ByT5-Vi-Normalization](https://huggingface.co/nmcuong/ByT5-Vi-Normalization) | TTS-style normalization (numbers → words) | 300M | MIT | 2025-07-07 / 2025-10-03 | ⚠ wrong task (see notes) |
| 14 | [duckling2211/bartpho-teencode-vilexnorm](https://huggingface.co/duckling2211/bartpho-teencode-vilexnorm) | teencode | 396M | **CC-BY-NC-SA-4.0** | 2025-12-21 / 2026-10-02 | ✗ NC; revision predates cutoff |
| 15 | [protonx-models/protonx-legal-tc](https://huggingface.co/protonx-models/protonx-legal-tc) (+ distilled 127M, nano 44M) | OCR/legal correction | 226M | **ProtonX v1.3-NC** | 2025-11-05 / 2026-03-05 | ✗ non-commercial custom licence |
| 16 | [hao0256/vit5-vietnamese-diacritics](https://huggingface.co/hao0256/vit5-vietnamese-diacritics) | diacritics | 226M | MIT | 2026-10-08 | ✓ eligible (before 26 Oct 2026); not yet evaluated |
| 17 | [saeliddp/distilbert-viet-diacritic-restoration](https://huggingface.co/saeliddp/distilbert-viet-diacritic-restoration) | diacritics (char tagging) | ≈43M | **CC-BY-NC-4.0** | 2022-12-14 | ✗ NC |

Excluded without a full row:
- `trituenhantaoio/bert-base-vietnamese-diacritics-uncased`: no licence and no task description.
- `sonleuid1/TeenCode-Translator-BARTpho`: no licence in the metadata; the card text says "MIT" but the YAML does not.
- `iAmHieu2012/vit5-vietnamese-spelling-correction`: empty card.
- `qthuan2604/*`: their own card reports WER 0.33; nrl-ai measured 83.9–90.6% on business_55.
- `hgdkakhs/*`: no licence, released 2026-10-04.
- Various `*-correction-v2` re-uploads of bmd1905.

Base models: [VietAI/vit5-base](https://huggingface.co/VietAI/vit5-base) (MIT),
[vinai/bartpho-syllable(-base)](https://huggingface.co/vinai/bartpho-syllable) (MIT) and
[google/byt5-small](https://huggingface.co/google/byt5-small) (Apache-2.0) are all permissive.

## Pinned revisions (for the model registry)

| Model | Revision (full SHA) |
|---|---|
| nrl-ai/vn-spell-correction-base | `ba1e57fc3bacdfb22bfa20b19db7182a6d1b0b6b` |
| nrl-ai/vn-spell-correction-small | `32c09da013861cab106aca255949f6871a501965` |
| nrl-ai/vn-diacritic-vit5-base | `30ea5a9e4a0b9436e18915fd4dbb5876eaee7325` |
| nrl-ai/vn-diacritic-small | `379ae2d32b4fd3c232c2f579682954d1d035c9c0` |
| nrl-ai/vn-diacritic-vit5-base-onnx-int8 | `cee195a29890a2a66ade98564d9bc8308b8346dc` |
| Toshiiiii1/Vietnamese_diacritics_restoration_5th | `a9a104e8533338b01b8da65bbe617ba162228b44` |
| peterhung/vietnamese-accent-marker-xlm-roberta | `3c8f1900acd785594ba5ffbbf8079424a6a7503d` |
| bmd1905/vietnamese-correction-v2 | `a3d342348d39d87622aa58aabd07de38ade8c17b` |
| bmd1905/vietnamese-correction | `aef51738e885c0ba60e22adc890a88d4c87c256f` |
| yammdd/vietnamese-diacritic-restoration-v2 | `3469b8cd4ea1df334553f6ddfa530944b5b7f140` |
| chamdentimem/ViT5_Vietnamese_Correction | `d054a55a7596503476727b6757e726509b8933fb` |
| visolex/visobert-normalizer-mix100 | `86731c2aa82948bd3bcbb682759d62c9c2475886` |
| nmcuong/ByT5-Vi-Normalization | `2a1a34cd87906741f42e4f98f7014a432ab1f55a` |

## Reported accuracy, by model

### 1. nrl-ai/vn-spell-correction-base (ViT5-base, 226M), top candidate
Source: [model card](https://huggingface.co/nrl-ai/vn-spell-correction-base),
code: [nrl-ai/nom-vn](https://github.com/nrl-ai/nom-vn).
- Training data: 545K synthetic (noisy, clean) pairs built from Wikipedia and news.
- Synthetic 8-split grid ([`nrl-ai/vn-spell-correction-eval`](https://huggingface.co/datasets/nrl-ai/vn-spell-correction-eval), 2,098 pairs):
  mean word accuracy 98.32% (light noise) and 97.03% (heavy noise).
  Conversational split: 97.68% light, 95.54% heavy.
- **Real-error OOD eval (n=200, 7 slices):** 80.21% aggregate word accuracy, against
  Toshiiiii1 78.19%, bmd1905 52.04% and chamdentimem 53.18%. Weak slices:
  `forum_25` (abbreviations such as `ko bt`) 65.84%, and `telex_real_25` (raw Telex
  keystrokes such as `dduwojc`) **19.15%**. The card says the real-error figure,
  not the synthetic one, is the number to plan around.
- On the same synthetic grid, bmd1905/vietnamese-correction-v2 scores 86.69 / 72.62 and
  iAmHieu2012's ViT5 scores 80.72 / 56.55.
- Latency: 103–290 ms per sentence, as reported (hardware not stated for this card;
  the training card mentions an RTX 3090).

### 2. nrl-ai/vn-diacritic-vit5-base (ViT5-base, 226M)
Source: [model card](https://huggingface.co/nrl-ai/vn-diacritic-vit5-base).
- Word accuracy by register: formal 99.52%, business 96.14%, **conversational
  (Tatoeba, 300 sentences) 94.16%**, literary 89.97%.
- The same table gives Toshiiiii1 98.14 / 97.81 / 93.94 / 89.40 and
  gpt-4o-mini 95.37 on business.
- Mean time per sentence: 102–273 ms.
- The card says it **only adds marks** and does not change letters, so it will not
  fix typos or teencode.
- From the ONNX-int8 card, real-error OOD aggregate (n=150): 71.15% (fp32), 70.81% (int8).

### 3. Toshiiiii1/Vietnamese_diacritics_restoration_5th (T5, 226M)
- Its own card is empty (only `license: apache-2.0`), and the base model and training
  data are undocumented.
- All its numbers come from nrl-ai's independent comparisons (above). It has the best
  business-register score, 97.81%.
- **Flag:** treat its provenance as unverified, even though the licence is fine.

### 4–6. nrl-ai small and ONNX variants
- `vn-spell-correction-small` (BARTpho-syllable-base, 132M): synthetic grid 94.59 / 92.37,
  real-error OOD aggregate 78.99%, about 48–125 ms per sentence. That is roughly 2×
  faster for about 1 point less on real errors.
- `vn-diacritic-small` (132M) failed its own adoption gate: 94.44% on business,
  below the 96% gate.
- The ONNX int8 export of vn-diacritic-vit5-base is 307 MB, runs without PyTorch on
  `onnxruntime`, and loses at most 1.3 pp per slice.

### 7. peterhung/vietnamese-accent-marker-xlm-roberta (XLM-R large, ≈560M)
Source: [model card](https://huggingface.co/peterhung/vietnamese-accent-marker-xlm-roberta),
[blog post](https://peterhung.org/tech/insert-vietnamese-accent-transformer-model/).
- Uses token classification over 528 tags rather than free-form generation. This architecture may constrain edits, but does not establish that names, codes, numbers, token alignment or meanings are always preserved; verify on the actual model and protected spans.
- Reported accuracy: "97%" against 91% for the author's HMM. The benchmark is described
  only in the blog. Max 512 tokens.
- Weights are a 2.2 GB fp32 `pytorch_model.bin`.

### 8–9. bmd1905/vietnamese-correction(-v2) (BARTpho-syllable, 396–420M)
Source: [model card](https://huggingface.co/bmd1905/vietnamese-correction),
[GitHub](https://github.com/bmd1905/vietnamese-correction),
[dataset](https://huggingface.co/datasets/bmd1905/error-correction-vi) (built from the VNTC news corpus).
- No metric appears on either card.
- The card's own examples show it leaves errors in place, e.g. "Niên kinh té thé giới".
- Independent numbers: nrl-ai real-error OOD 52.04%, synthetic 86.69 / 72.62.
- The most-downloaded model in this category (2.4K/month), but it is clearly beaten.

### 10. yammdd/vietnamese-diacritic-restoration-v2 (BARTpho-syllable, ≈396M)
Source: [model card](https://huggingface.co/yammdd/vietnamese-diacritic-restoration-v2).
- Full fine-tune on about 10M pairs from the "ViDiacritics" Kaggle dataset.
- On 5,000 in-distribution test sentences: sentence exact match 82.86%, WER 5.35%,
  CER 4.33%, BLEU 95.29. Max 128 tokens.
- **TensorFlow `tf_model.h5` only**, so it needs `from_tf=True` conversion for PyTorch.
- Not independently benchmarked.

### 12. visolex/visobert-normalizer-mix100 (ViSoBERT, ≈98M), the only real teencode option
Source: [model card](https://huggingface.co/visolex/visobert-normalizer-mix100),
[ViSoLex paper arXiv:2501.07020](https://arxiv.org/abs/2501.07020),
[weak-supervision paper arXiv:2409.20467](https://arxiv.org/abs/2409.20467),
[`visonorm` on PyPI](https://pypi.org/project/visonorm/) (MIT for the code).
- Detects non-standard words (NSW) and normalizes them, including expansions such as
  `sv` → `sinh viên`, `ctrai` → `con trai` and `vs` → `với`. It also restores some diacritics.
- Each correction gets a per-token confidence score, which fits the abstain policy.
- Reported results (arXiv:2409.20467): normalization F1 82.72%. These are the authors'
  own numbers; I read only the abstract.
- **Flags:**
  - The model card has no `license` field.
  - The base model `uitnlp/visobert` also has no licence on Hugging Face.
  - It needs `trust_remote_code=True`, so the code must be vendored into the image.
  - It may be trained partly on ViLexNorm, which is CC-BY-NC-SA-4.0.
  - Ask the authors, or treat it as ✗, before relying on it.

### Teencode reference point: ViLexNorm (EACL 2024)
[arXiv:2401.16403](https://arxiv.org/abs/2401.16403) /
[ACL Anthology 2024.eacl-long.85](https://aclanthology.org/2024.eacl-long.85).
- About 10K human-annotated social-media sentence pairs.
- Best system: 57.74% ERR over leave-as-is. Even the best teencode normalizer fixes
  only about 58% of non-standard words.
- The corpus is **CC-BY-NC-SA-4.0, research only**. Models trained on it inherit
  that risk, which is why duckling2211's model is NC.

### 13. nmcuong/ByT5-Vi-Normalization (ByT5-small, 300M)
- This is TTS normalization: it **spells out numbers and dates as words**
  (`20.000 đồng/kg` → `hai mươi nghìn đồng một ki lô gam`).
- That is harmful for a table-QA pipeline. Listed only so nobody adopts it by mistake.
- Trained on 73K Gemini-generated pairs. About 1 s per sentence on an RTX 4090.

## Runtime cost estimate

- Questions are short, about 15–40 tokens. A 226M encoder-decoder with greedy
  decoding on one RTX 5090 in fp16 should take on the order of 10–30 ms per question.
  This is extrapolated, not measured.
- nrl-ai reports 100–290 ms per sentence; the hardware and batching for those timings are not established here.
- Worst case for 500 questions × 0.3 s: **about 2.5 minutes**, under 1% of the 6 h budget.
- VRAM: about 0.5 GB (fp16) for a 226M model, about 1.1 GB for XLM-R large.
- Parameters: 0.13–0.56B, 1–4% of the 15B cap. Running a diacritic model and a teencode
  normalizer together stays under 0.7B.
- CPU fallback: the ONNX int8 model runs on `onnxruntime`. No CPU timing is published.

## Edge cases and risks

1. **Rewrite risk.** Seq2seq correctors can rewrite proper nouns, SKUs and numbers,
   and can drop words. Business IDs, product names and amounts must survive exactly.
   Mitigations:
   - (a) Tagging models such as peterhung and ViSoNorm may constrain output, but their alignment and protected-span preservation must be checked.
   - (b) Align the seq2seq output with the input and keep only the added marks when the
     ASCII-folded tokens match, as the hao0256 demo does.
   - (c) Feed the LLM **both** the raw and the normalized question.
2. **Real colloquial text is much harder than the benchmarks.** Every card measures
   formal or synthetic noise. The best real-error numbers are about 80% (nrl-ai OOD),
   with about 65% on forum abbreviations and about 19% on raw Telex. Teencode is still
   largely unsolved by small models.
3. **The main LLM may already cope.** A 7–14B Vietnamese-capable LLM may read
   unaccented text well. The normalizer is worth adding only if it improves accuracy
   on `data/raw/train`, measured on the ~26% no-diacritic subset.
4. **Licence and cutoff.**
   - Pin the SHAs above.
   - Re-check that no pinned revision is dated on or after 26 Oct 2026.
   - Record name, source, revision, release date, licence and parameter count in the
     solution README.
5. Some models (hao0256, BARTpho tokenizers) need `PreTrainedTokenizerFast` or
   `sentencepiece`, and break under transformers ≥ 5. Pin the transformers version.

## Recommendation (for ticket #2 follow-up)

1. **First choice:** `nrl-ai/vn-spell-correction-base`.
   - Apache-2.0, 226M, released April 2026.
   - Best published real-error score, and it handles both missing diacritics and typos.
   - Use it with alignment-based guarding (risk 1b).
2. **Non-rewriting alternative:** `peterhung/vietnamese-accent-marker-xlm-roberta`
   (Apache-2.0, ≈560M). Use it when exact token preservation matters more than
   fixing typos.
3. **Teencode:** use a hand-built abbreviation dictionary (`ko`, `k`, `dc`/`đc`, `vs`,
   `j`, `sv`, `bn`…) built from train questions, plus the LLM itself.
   - ViSoNorm becomes an option only if its licence is clarified.
   - No permissive, well-evaluated small teencode model exists as of 2026-11-08.
4. **Next experiment:** run candidates 1, 2 and 7 on the no-diacritic train questions.
   Measure (a) exact-match against the hand-restored question and (b) end-to-end
   answer accuracy with and without normalization.

## Acceptance checklist

- [ ] Benchmark the top 3 on train questions (no public-test answers).
- [ ] Confirm or clarify the ViSoNorm and ViSoBERT licence with the UIT NLP authors.
- [ ] Add `hao0256/vit5-vietnamese-diacritics` to the benchmark (eligible under the 26 Oct cutoff).
- [ ] Add the chosen model's metadata to the model registry.

> [!INFO] **Agent Attribution**
> This document was researched and written by **Claude Code (Claude Opus 5.5)** on 2026-11-08, from Hugging Face Hub API metadata, model cards and the cited papers. The accuracy numbers have not been reproduced.
