---
id: "02_pilot_holdout_results"
title: "Provisional normalization pilot held-out results"
category: "experiments"
status: "incomplete"
last_updated: "2026-11-08"
author: "Codex"
model: "GPT-6"
role: "Experimenter"
tags: [normalization, train-only, held-out, pilot]
---

# Provisional normalization pilot held-out results

## Scope

The [locked pilot protocol](01_pilot_holdout_protocol.md) was written before these runs. Six train businesses, selected for source-layout diversity, each contributed ten random questions. The sample was not used to construct the exploratory rules or choose the two candidate models. This is held out **for this partial pilot configuration**, not the completed evaluation of the Phase 1 normalizer: the baseline has only two experimental expansions, the real questions have no independently reviewed normalization or protected-span labels, and there is no runnable downstream QA pipeline. If these results influence changes to a model, rule, prompt, threshold or guard, the sample becomes development data for that change; a different held-out set is needed for a final assessment.

The two offline runs used identical sampled questions, rules inputs and synthetic targets, verified by `python3 -m scripts.experiments.compare_pilot_models /tmp/zalo-heldout-spell.json /tmp/zalo-heldout-diacritic.json`. Local artifacts contain train data and must not be committed. Model provenance, pinned weight hashes and licensing claims are recorded in [the pilot report](00_normalization_pilot.md).

## Results

| Predeclared measure | Unchanged | Two-rule baseline | Spell model | Diacritic model |
|---|---:|---:|---:|---:|
| Natural questions with ordered digit-sequence change (n=60) | 0 | 0 | 2 | 0 |
| Synthetic accent-stripped questions matching original exactly (n=49) | 0 | 0 | 14 | 23 |
| Natural questions with model change accepted by accent-only gate (n=60) | — | — | 7 | 9 |
| Mean natural-question inference on local Mac CPU | — | — | 95 ms | 176 ms |
| Process peak RSS, runtime included | — | — | 931 MB | 1,310 MB |

The synthetic comparison is paired: both models exactly reconstructed 14 of the same inputs; the diacritic model alone reconstructed 9, the spell model alone 0, and neither reconstructed 26. This describes the selected artificial cases only and does not measure natural-question understanding or downstream accuracy.

The gate produced zero ordered digit-sequence changes for both models on these 60 inputs. This follows from the gate's base-character equality condition on the model output, but does not show numbers are used correctly or all entity/code spans are preserved. Other entries are counts, not accuracy on the natural questions. The 49 synthetic targets are the originals of the sampled questions containing at least one Vietnamese diacritic, after stripping accents from those inputs. The originals may contain existing typos, entity names or ambiguities. Exact reconstruction on this artificial task is not human-verified normalization quality, an estimate of natural-error prevalence, or final-answer accuracy. The six businesses were deliberately chosen; no claim about private-test performance follows.

| Held-out train business | Synthetic exact: spell | Synthetic exact: diacritic | Synthetic cases | Natural digit changes: spell / diacritic |
|---|---:|---:|---:|---:|
| biz_105 | 3 | 5 | 10 | 1 / 0 |
| biz_107 | 2 | 3 | 6 | 0 / 0 |
| biz_110 | 3 | 6 | 9 | 0 / 0 |
| biz_115 | 4 | 5 | 6 | 1 / 0 |
| biz_127 | 0 | 2 | 9 | 0 / 0 |
| biz_130 | 2 | 2 | 9 | 0 / 0 |

Each business has 10 natural questions. Small per-business denominators and dependent examples make detailed rate comparisons unreliable. The candidate parameter budgets reported by the Hub are 131,603,038 and 225,950,976 respectively; these count against the 15B limit along with all other inference models. The runs were separate, and model load times, CPU timing and peak process RSS do not establish RTX 5090 or full-system runtime/VRAM.

## Post-hoc source-surface analysis

After the locked pilot run, the development source-surface scanner was applied to these 60 questions. This analysis was not one of the predeclared outcomes. Across the six businesses it scanned all 20 discovered CSV/XLSX/SQLite files, reported no read errors and found 11 normalized question/source-cell surface pairs in 7 questions. Matches require two or more tokens, at least eight characters and an entire normalized source-cell match; they can include non-entity cells, miss shorter names and do not provide a recall denominator. Detailed input text, source positions and outputs remain in `/tmp/zalo-heldout-source-surface.json`.

Raw and two-rule outputs retained 11/11 of these surface pairs; the unguarded spell and diacritic outputs each retained 10/11. The accent-only gate retained 10/11 for spell and 11/11 for diacritic. Manual inspection of the missing pair found the same product surface, matching an entire source cell, had its final word changed by both models. The accent-only gate did not reject the spell-model change. This is one concrete source-linked failure, not an independently reviewed entity corruption rate.

The exploratory source-aware gate, defined during development before this analysis, retained the 11 detected pairs for both models and accepted model changes on 24/60 questions for spell and 42/60 for diacritic. This measures preservation of phrases used by the gate itself; it says nothing about undetected entities or semantic correctness and is not an adoption criterion. The scanner and gate can be rerun using `python -m scripts.experiments.pilot_source_surface_scan` and `python -m scripts.experiments.source_aware_guard_probe`; exact commands and train-level outputs should stay local.

## Blinded span-review preparation

`python3 -m scripts.experiments.prepare_span_review` can combine the local train sample template and local source scan into a review file without model outputs. For this sample it generated 12 source-surface proposals and 62 numeric-looking proposals across 60 questions; all are marked unreviewed, not ground truth. It also selects 12 of the 60 questions using fixed seed 20261110 as an initial independent-review sample. This selects questions, not necessarily 20% of the eventual labels; the actual label-level review fraction, ambiguity coverage, reviewer identity, disagreements and adjudication must be checked separately. It does not produce normalization labels or a complete list of protected spans. Source matching may miss names or match non-entities, and numeric-looking strings may be codes or dates. Raw code-point offsets were checked against the input text. The local proposal file `/tmp/zalo-heldout-span-review.json` contains train questions and must not be committed.

## Partial first-pass entity annotation

After seeing pilot results, Codex inspected the 12 source-surface span proposals and their source-cell values. Six were identified as product-name surfaces, five as date mentions and one as a column-like phrase. For names with a closing parenthesis omitted by token-boundary matching, the raw span was extended to include it when present. This is a partial nonblind first pass, not an independent review or exhaustive annotation; numeric proposals and missing entity mentions remain unreviewed. Details with raw source positions and code-point spans are held locally in `/tmp/zalo-heldout-first-pass.json`, not committed.

Of the six first-pass product-name surfaces, exact NFC/case-insensitive substring presence in raw and two-rule questions was 6/6; it was 5/6 for each unguarded model, 5/6 for gated spell and 6/6 for gated diacritic. These are deliberately narrow, post-hoc counts, not entity-link accuracy or a corruption rate for all entities. The labels were selected from exact whole-cell matches, without independent review, and the annotator had already seen model failures. A separate reviewer must check labels, missed spans and disagreements before using them as a benchmark.

## Blind model review of provisional normalization proposals

With user permission to use OpenRouter on train, a separate `nvidia/nemotron-3.5-lightning:free` call reviewed the 12 previously selected questions. It saw the raw questions, provisional normalization or partial candidate, and whether the annotator had marked it unresolved; it did not see either normalization model's outputs or answer references. The model returned nine accept, one revise and two uncertain. All three non-accept cases were already marked unresolved. Manual inspection found the revise reason incorrectly claimed a product name had been introduced even though the candidate was unchanged from raw. Therefore this review itself is fallible and is not human adjudication, evidence that the labels are correct, or compliance with a final label-review gate. Twelve sampled questions also do not automatically constitute 20% of all eventual protected-span and normalization labels. The exact train prompt and response remain at `/tmp/zalo-normalization-model-review.json`; the script is `scripts/experiments/openrouter_blind_label_review.py`. The provider-hosted model can change, so its result is not guaranteed reproducible.

## Numeric-surface first pass

The 62 digit-like proposals were mechanically categorized by their text and adjacent characters: 38 slash-separated, four dot/comma-formatted, 18 standalone and two adjacent to letters. These are surface categories, not validated semantic labels: slash can mean different things, and the two adjacent-to-letter sequences occur in product expressions. The 62 positions do not establish complete coverage of numeric expressions written in words. The spell model's two natural-question digit-sequence changes both introduced a digit; inspection showed one addition adjacent to a word and one inserted into a percentage question. Both remain single-run observations, not estimates of numeric corruption. The local file `/tmp/zalo-heldout-first-pass-v2.json` holds the unreviewed first-pass material; source data stays outside the repository. Independent annotation and review are still required.

## Initial natural-question normalization proposals

A nonblind first pass covers all 60 sampled questions across six businesses: 48 have a provisional complete text and 12 are marked unresolved with only a partial candidate. Fourteen proposals or partial candidates differ from raw. The proposals and question text are stored only in `/tmp/zalo-normalization-first-pass-60.json`. These are not adjudicated gold: the annotator saw earlier model results, acceptable alternative normalizations were not enumerated, and semantic/entity interpretations still need source review. A strict comparison against a single proposed sentence would conflate punctuation or valid paraphrases with semantic errors, so it is not reported as normalization accuracy. Complete annotation, uncertainty and alternatives, entity/code/number spans and independent review remain necessary. The sample must be considered development data for any changes guided by this review.

## Downstream scoring preparation

`scripts/experiments/train_answer_score.py` provides a local comparator for the documented train answer formats, including normalized string aliases, ordered lists, unordered table rows, abstention and typed numeric/date/boolean values. It supports restricting scoring to the train sample. Eight unit tests across the scorer and normalization prototypes passed; a reference-against-itself wiring check produced 60/60 on the sampled IDs. That check verifies plumbing only and is not a QA model result. This comparator is not the organizer's scorer, so any underspecified edge case must be checked against the official implementation before relying on it. No model has yet generated or scored a downstream answer.

The experimental `scripts/experiments/train_source_catalog.py` builds a local train-only catalog from supported files, preserving file and sheet/table names, README text and raw row previews. It does not certify headers, source roles, business rules or answer sufficiency; errors are explicit. A smoke test on one train business discovered six files and 21 source units without reported read errors. This is preparatory evidence only: no QA answer or downstream score has been produced. Catalog output contains train data and stays outside the repo.

The experimental `scripts/experiments/restricted_sqlite.py` adds a small read-only authorizer for queries over already-loaded in-memory SQLite tables, with limited functions, a step budget and result truncation. Tests exercise aggregation, truncation and rejection of deletion, attachment, PRAGMA and extension loading. It is not a complete isolation boundary, has not been connected to the data catalog or a model, and does not establish QA accuracy. No external SQL has been run.

The experimental `materialize_train_sources.py` can copy bounded raw CSV/XLSX/SQLite units into separate in-memory SQLite tables using ordinal columns and row positions; it preserves possible headers as data and reports limits and file failures. A ten-row smoke test on one business produced 21 units, no reported file failure and the expected truncation. Twelve prototype/scorer/query tests passed. The materializer is not a validated Phase 1 loader: it buffers bounded rows, uses scan ordinals (not stable SQLite keys), can report partial coverage, does not implement header detection, relationships, dates or business rules, and is not connected to a QA model. No downstream answer quality is claimed.

## Exploratory OpenRouter downstream smoke test

With explicit user authorization, a fixed `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` API model was tested on train only, outside the offline contest inference path. `scripts/experiments/openrouter_qa_probe.py` sends the selected question, train rulebook, business README and raw table previews, but not `answers.jsonl`, to the provider; it executes proposed SQL against bounded in-memory train copies under an experimental SQLite authorizer. That authorizer is not a complete hostile-code sandbox. Raw unit/column handling and business-rule interpretation remain provisional. Responses and SQL are saved locally under `/tmp`; provider behavior and version can change, and raw provider reasoning was not captured as a contest inference log.

A connection smoke call succeeded; another free model returned HTTP 429. A first QA call returned empty content; a second emitted SQL using unavailable identifiers; after changing the development prompt, the same question abstained. A subsequent exploratory three-condition run on one different train question returned one numeric answer (locally scored wrong) and two abstentions caused by SQL execution errors. The raw and rules variants had identical question text yet produced different SQL/outcomes in separate calls. This single adaptive smoke test is not a held-out comparison, cannot isolate normalization impact, and does not estimate downstream PA or reproducibility. The train-only local scorer is not the organizer scorer. No external model is adopted for challenge inference.

## Additional adaptive QA development

A later exploratory run used `nvidia/nemotron-3.5-lightning:free` with more explicit ordinal-column hints. On one train question, it executed a query but the local scorer marked the numeric answer wrong. On another question chosen because raw, rules and model-normalized forms differed, the raw and rules conditions abstained after SQL errors and the normalized condition produced a numeric answer scored wrong. This is an adaptive debugging sample, not a paired quality experiment; SQL plans can be wrong even when they execute, and one-question results cannot identify the normalization effect. Since QA prompts were adapted after examining this sample, these six businesses must now be considered development data for the QA pipeline. Previously recorded frozen pilot results remain historical observations; reserve different unseen train businesses for any final QA assessment. No reference answer was sent to OpenRouter.

### SQL-repair debugging

The experimental API harness now permits one retry after invalid JSON or SQL execution failure, recording both attempts locally. In one nonblind development smoke case, the first SQL failed and the retry executed; the resulting numeric answer was nevertheless marked wrong by the local scorer. This shows that execution repair alone does not validate table selection, business rules or the answer. The case is not a quality estimate; no reference answer was sent to the API, and a successful SQL query is not treated as evidence of correctness.

### Candidate-header views and SQLite identifier pitfall

The QA prototype can now expose an optional view using sanitized, unique first-row strings as candidate column names while preserving the first row and original ordinal table. These are guesses, not verified headers. A debug query exposed an SQLite behavior that materially affected a previous result: an unknown double-quoted identifier was interpreted as a string literal, letting a semantically invalid query execute. The experimental query gate now requires SQLite's strict double-quoted-identifier setting and fails closed if unavailable; a regression test and re-execution confirmed that particular invalid query is rejected. On a subsequent nonblind retry, the API model still failed to produce executable SQL within two attempts and the harness abstained. No conclusion about answer quality follows. This change further confirms earlier smoke outcomes are not a stable pipeline benchmark.

### Larger API-model smoke check

The free `nvidia/nemotron-3-ultra-550b-a55b:free` API endpoint was used only for exploratory QA, not as a contest inference candidate: its advertised total parameter count exceeds the 15B budget. On one previously inspected development question, raw, two-rule and model-normalized conditions all ended in abstention because the returned SQL results could not be serialized as valid numeric answers. A second inspected question also abstained. This is an adaptive, tiny smoke check of the experimental pipeline and provides no valid estimate of normalization benefit. An API model and provider may vary between calls despite temperature zero.

### Explicit Excel-date support in QA debugging

A previous development question's source date column contained numeric Excel serials, while the generated SQLite query treated them as Unix timestamps. The experimental materializer now reads each XLSX workbook's 1900/1904 date-system flag and supplies explicit `excel_date_1900` / `excel_date_1904` SQLite functions. The flag does not identify date columns. The helpers reject unsupported values and the 1900-system values through serial 60 (including the fictitious leap day), rather than guessing; the date portion of fractional serials is used. A smoke test verified the two epochs and source metadata. After this change, the large API model used `excel_date_1900` on that same previously inspected train question and its numeric result matched the local reference. This one adaptively selected case does not establish general correctness, held-out performance or normalization benefit; the local scorer is not the organizer scorer. Fourteen prototype tests passed.

### Three-condition check on the Excel-date debug case

After adding Excel-date support, the same adaptive development question was run separately through the large API QA model with raw, two-rule and diacritic-model text. The local scorer marked the raw and model-text outputs correct and the rules-text output wrong. The successful SQL plans used the explicit Excel-date helper; the wrong plan did not. The question and pipeline had already been examined and the pipeline changed in response, and the three plans were generated independently by a provider whose responses varied in earlier runs. This single debug case cannot attribute a difference to normalization, estimate PA, or justify model adoption. Reference answers stayed local.

### Unicode review-span correction

The span-review preparation now matches on NFC and maps back to raw code-point boundaries conservatively. A regression check covers decomposed Vietnamese accents; regenerating the existing 60-question proposal file changed none of its existing proposal spans. This repairs a missed-candidate risk in decomposed inputs but does not make proposals complete or independently reviewed.

## Interpretation and remaining work

The diacritic candidate reconstructed more of these artificial accent-stripped inputs and changed no observed digit sequences in the natural sample. This does not establish that either model improves the real task or deserves its inference budget. There are no independent entity/code/number corruption labels, normalization quality labels, final-answer outcomes, or target-machine timings here. A previously observed source-matched product corruption under the accent-only gate still shows that the guard can fail. Complete the actual rule/dictionary baseline, lock development-derived evaluation criteria, create and independently review the required train-only labels, evaluate a fresh held-out set if these findings guide changes, and measure downstream quality when a QA pipeline exists.

> [!INFO] **Agent Attribution**
> Prepared by **Codex (GPT-6)** on 2026-11-08 from local, train-only offline model runs.
