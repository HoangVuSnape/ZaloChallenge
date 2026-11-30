# Survey small Vietnamese diacritic-restoration and spelling models

Type: research
Status: resolved
Map: [map.md](../map.md)

## Question

Which public models under ~1B parameters restore Vietnamese diacritics or correct spelling/teencode, released before 26 Oct 2026 under a permissive licence? For each: name, source, revision, release date, licence, parameter count, reported accuracy, runtime cost on GPU/CPU. AFK.

## Answer

Research (2026-11-08). Full write-up: [`docs/research/vi_normalization_models.md`](../../../docs/research/vi_normalization_models.md). Release cutoff is **before 26 Oct 2026** (Official_competition_rules.md §2).

- `nrl-ai/vn-spell-correction-base` (ViT5, 226M, Apache-2.0): typos + diacritics in one pass; 80.2% word accuracy on real errors; weak on abbreviations (66%) and raw Telex (19%). A 132M variant scores 79%.
- `nrl-ai/vn-diacritic-vit5-base` (226M, Apache-2.0): diacritics only, 94.2% on conversational text; ONNX int8 exists.
- `peterhung/vietnamese-accent-marker-xlm-roberta` (~560M, Apache-2.0): token tagging, cannot rewrite names or numbers; card claims 97%.
- `hao0256/vit5-vietnamese-diacritics` (226M, MIT, 2026-10-08) is also eligible.
- No permissive, well-evaluated small teencode model exists, so the dictionary stays primary. All candidates are 1–4% of the 15B budget. Generative models need guards against rewriting entities and numbers. Accuracy figures are from model cards, not measured here.

## Review note

Review 2026-11-08: Model-card scores are unverified and not comparable across benchmarks. Token classification does not guarantee semantic correctness or preservation of names, codes and numbers; validate output alignment and protected spans. Release date, exact revision, weight provenance and licence must be checked before adoption. Runtime figures are estimates, not measurements. Ticket 13 must compare against leaving the question unchanged and measure downstream value, corruption, runtime and total parameter budget.
