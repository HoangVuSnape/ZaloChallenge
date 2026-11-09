---
id: "research_teencode_dictionaries"
title: "Survey of public Vietnamese teencode / abbreviation dictionaries"
category: "research"
status: "draft"
last_updated: "2026-11-08"
author: "Claude Code"
model: "Claude Opus 5.5"
role: "Researcher"
source_ref: "GitHub issue #5 (part of #2)"
tags:
  - research
  - teencode
  - normalization
  - licensing
---

# Survey of public Vietnamese teencode / abbreviation dictionaries

## Objective

Find public word lists that map Vietnamese chat abbreviations (`sp`, `kh`, `ko`, `dc`, `bnhiu`, `sl`, `dthu` ...) to standard words, check whether their licences let us ship them in the inference image, and recommend what to adopt and how to filter it. This note gives aggregate information only. It does not vendor any list.

## Method

- GitHub repository and code search (`gh search repos` / `gh search code`) for *teencode*, *viết tắt*, *Vietnamese abbreviation/acronym/slang/lexical normalization/text normalization*; Hugging Face dataset API search for *teencode*, *lexnorm*, *vilexnorm*, *visolex*, *Vietnamese slang/abbreviation*.
- For every candidate: GitHub API `license.spdx_id`, the LICENSE/README text, the latest commit SHA and date, and the raw file (downloaded to a scratch directory, not committed) to count entries and test coverage.
- Coverage probe: exact-key lookup of ~40 keys that matter for retail Q&A (`sp, sl, kh, ko, k, dc, đc, bn, bnhiu, dthu, dt, nv, kq, ck, tk, tr, đ, cod, hđ, ncc ...`) plus a grep for business words in the expansions (*sản phẩm, doanh thu, số lượng, khách hàng, đơn hàng, hóa đơn, lợi nhuận, nhân viên, giá, tồn kho, bao nhiêu, chuyển khoản*).
- Repos from other Zalo AI 2026 competitors that turned up in code search (several have a `teencode_dict.json` or `lexicon.py`) are out of scope: unlicensed, and copying another team's work is not appropriate.

## Candidates

Revisions are the latest commit on the default branch as of 2026-11-08.

| # | Source | Licence (primary source) | Size / format | Revision | Domain coverage | Usable? |
|---|---|---|---|---|---|---|
| 1 | [HaDung2002/visolex](https://github.com/HaDung2002/visolex) `dict/dictionary.json` (ViSoLex) | **MIT** (repo `LICENSE`, "Copyright (c) 2024 HaDung2002"; README "licensed under the MIT License") | 3,091 keys, 1.7 MB JSON; each key has `normalized: [candidates]` plus a GPT-4o definition/example blob. 295 keys have more than one candidate; 1,654 keys are 3 characters or shorter | `53c62c728e` (2026-03-30) | Best of the lot. Has `kh/ko/k/dc/đc→không/được`, `bnhiu→bao nhiêu`, `sl→số lượng`, `kq→kết quả`, `nv→nhân viên…`, `sp→[sư phạm, sản phẩm]`, `ck→[chồng, chuyển khoản…]`, `tk→[tiết kiệm, tài khoản…]`, `tr→[trời, triệu…]`. No `dthu`, no `ncc`. Source text is social-media comments, so most entries are slang or profanity | **Yes, with caveat** (see Risks: built from ViLexNorm data) |
| 2 | [v-nhandt21/Vinorm](https://github.com/v-nhandt21/Vinorm) (= `NoahDrisort/vinorm`, same commit) `Mapping/Teencode.txt`, `Mapping/Acronyms.txt` | MIT text in `LICENSE`, but the copyright line is the PyPA sample-project boilerplate ("Copyright (c) 2019 The Python Packaging Authority"); GitHub reports `NOASSERTION`. Also on PyPI as `vinorm` | `Teencode.txt` 483 lines, `Acronyms.txt` 3,621 lines, `Acronyms_shorten.txt` 3,137 lines; `key#value` text | `577c9cd9bf` (2025-01-01) | Teencode file is phonetic slang (`bạk→bạch`, `já→giá`); only `ko/k` hit. Acronyms are TTS/news acronyms (`atgt, ubnd, cskh`) and are **harmful** for us: `sp→sư phạm`, `kh→khoa học`, `ck→chung kết`, `đk→đương kim`, `th→truyền hình` | Licence probably OK (MIT text), but low value. Do not use the acronym file |
| 3 | [quangkhanhvihat/teencode_vietnamese](https://github.com/quangkhanhvihat/teencode_vietnamese) `teencode.txt` | **None** (no LICENSE, API `NONE`) | 394 lines, `abbr<TAB>expansion`, has duplicate keys | `bd8e6ed432` (2021-09-06) | Chat slang (`ctrai, bme, mqh, cgai`); `kh/ko/k/dc/đc/bn/ng/ck`, `bnhiu`. No retail terms | **No** (unlicensed). This exact file (byte-identical, 5,656 B) is copied into many sentiment repos, e.g. `htuann2712/ABSA-VLSP2018`, also unlicensed; its true origin is unknown |
| 4 | [ngxtnhi/ViLexNorm](https://github.com/ngxtnhi/ViLexNorm) (EACL 2024); mirrors on HF: [`SEACrowd/vilexnorm`](https://huggingface.co/datasets/SEACrowd/vilexnorm) (loader script), [`visolex/ViLexNorm`](https://huggingface.co/datasets/visolex/ViLexNorm) (no licence tag) | **CC BY-NC-SA 4.0**, "publicly available exclusively for research purposes" (README) | 10,467 sentence pairs, CSV `original,normalized` | `1070c6b9b0` (2024-03-20) | Sentence pairs, not a dictionary; social media | **No** (NonCommercial + ShareAlike; prize competition) |
| 5 | [AnhHoang0529/ViSoLex-Resources](https://github.com/AnhHoang0529/ViSoLex-Resources) (`LexNorm_dict_*.json`, `sorted_dict.json`) | None in repo; derived from ViLexNorm (CC BY-NC-SA) | ~67–92 KB JSON dicts + large CSVs | `25fa52ff5a` (2024-10-01) | Social media | **No** |
| 6 | [AnhHoang0529/Small-LexNormViHSD](https://github.com/AnhHoang0529/Small-LexNormViHSD) | None; README: "accessible for research purposes" | 2,181 sentence pairs, JSON | `621b43c6e6` (2024-09-02) | Hate-speech comments | **No** |
| 7 | [kim-nguyenkhn/vietnamese-acronyms](https://github.com/kim-nguyenkhn/vietnamese-acronyms) | None | ~20 entries in README Markdown, credited to howtovietnamese.com | `38e0a45934` (2023-02-27) | Chat slang | **No** |
| 8 | [CJaclyn/vietnamesewords](https://github.com/CJaclyn/vietnamesewords) `wordsData.js` | None | ~60 entries, JS objects with English gloss | `d9fd513646` (2023-08-19) | Chat slang (`iu, e, a, ng`) | **No** |
| 9 | [CodeLinkIO/Vietnamese-text-normalization](https://github.com/CodeLinkIO/Vietnamese-text-normalization) `vi_cleaner/abbreviation_vi.py`, `acronym_vi.py` | **MIT** | 8 abbreviations (`v/v, đ/c, ko, bik…`) + letter-spelling rules for acronyms (TTS) | `4f7b9ea525` (2022-07-28) | TTS; nothing for retail | Licensed but negligible |
| 10 | [mona-software/mona-vn-normalize](https://github.com/mona-software/mona-vn-normalize) `abbrev.py` | **MIT** | ~10 regexes (`TP.HCM, TNHH, UBND, Q.1, P.`) | 2026-10-05 | Addresses and organizations | Licensed but negligible |
| 11 | [undertheseanlp/text_normalization](https://github.com/undertheseanlp/text_normalization) `rules.json` | GPL-3.0 | 551 B, i/y spelling rules | 2018-12-22 | Not teencode | No (wrong scope; GPL) |
| 12 | [behitek/vietnam-sensitive-words](https://github.com/behitek/vietnam-sensitive-words) | None | ~72 KB / 318 KB JSON bad-word lists | 2021-01-13 | Profanity only | No |
| 13 | HF [`52100176-NguyenTrongDat/Data_teencode`](https://huggingface.co/datasets/52100176-NguyenTrongDat/Data_teencode) | No licence in card | 100K–1M generated rows, CSV | 2024-12-30 | Synthetic sentences | No |
| 14 | [justinvassantachart/VietnameseTeencodeNMT](https://github.com/justinvassantachart/VietnameseTeencodeNMT) `trans_data.csv` | None | 599 sentence triples (teencode, Vietnamese, English) | 2026-03-04 | Leetspeak and slang sentences | No |

No Hugging Face dataset with a permissive licence and a teencode or abbreviation *dictionary* was found. The HF hits are ViLexNorm mirrors (NC-SA) or unlicensed synthetic data.

## Review note (2026-11-08)

The recommendations below are hypotheses, not an approval to vendor a source or a finalized dictionary design. The ViSoLex file’s upstream provenance and applicable rights remain unresolved despite the repository’s MIT label; verify them before use. The survey is not exhaustive, and the proposed glossary size and entries have not been validated on a held-out evaluation.

## Findings

1. **Only one sizeable, permissively licensed dictionary exists: ViSoLex `dictionary.json` (MIT).** Everything else with real teencode coverage is unlicensed (the widely copied 394-line `teencode.txt`) or NonCommercial (ViLexNorm and derivatives).
2. **No public list targets retail or accounting.** All of them come from social-media comments or TTS. Of our probe keys, ViSoLex covers `kh, ko, k, dc, đc, bnhiu, sl, kq, nv` well, but has no `dthu` or `ncc`, and puts the wrong sense first for `sp` (`sư phạm` before `sản phẩm`), `ck` (`chồng` before `chuyển khoản`), `tk`, `tr` (`trời` before `triệu`) and `đ` (profanity before `đồng`).
3. **General acronym lists are actively harmful.** Vinorm's `Acronyms.txt` maps `sp→sư phạm`, `kh→khoa học`, `ck→chung kết`. Blind expansion with it would corrupt business questions.
4. **Retail-only tokens clash with chat meanings:** `k` = *không* in chat but *nghìn* after a number (`50k`), `tr` = *triệu* after a number, `cod` = *có* in ViSoLex but *thanh toán khi nhận hàng* in retail, `ck` = *chuyển khoản* in sales chats.

## Recommendation

Use a **small hand-curated domain dictionary as the primary source**, with ViSoLex as a reviewed seed for generic chat tokens:

1. **Seed:** take ViSoLex `dict/dictionary.json` at commit `53c62c728e`, keep only `key → normalized` (drop the GPT-4o `response` blobs), and record source URL, commit, MIT licence text and copyright line in the image's model/data manifest next to the model records.
2. **Filter the seed:**
   - keep single-candidate entries whose expansion is a function word or question word (`không, được, bao nhiêu, mấy, gì, vậy, rồi, nhiều, luôn …`) or a business noun (`số lượng, kết quả, nhân viên, khách hàng, sản phẩm …`);
   - drop every entry whose expansion or any candidate is profanity, a kinship or pronoun term (`t, m, a, e, ck→chồng, vk`), a person or place name, or an education or media term (`sư phạm, giáo dục, đại học, truyền hình`);
   - for the 295 multi-candidate keys, do **not** pick the first candidate. Either drop the key or re-rank it by hand with a retail prior (`sp→sản phẩm`, `ck→chuyển khoản`, `tk→tài khoản`, `tr→triệu` only after a number, `đ→đồng` only after a number);
   - drop keys of length 1 except `k` (not followed by a digit context) and keep number-suffix units (`k, tr, đ, củ, lít`) in a separate numeric parser rather than in the word map;
   - remove anything that collides with a column name, product name or category in the business data at run time (check against the schema before expanding).
3. **Domain overlay (written by us, licence-free):** `dthu→doanh thu`, `ln/lnhuan→lợi nhuận` (only in a metric context; `ln` is *luôn* in chat), `sp→sản phẩm`, `sl→số lượng`, `đh/dh→đơn hàng` (overrides `đại học`), `hđ/hd→hóa đơn` (overrides `hành động/hội đồng`), `kh→khách hàng` when followed by a noun-phrase slot vs `không` otherwise, `ncc→nhà cung cấp`, `cn→chi nhánh`, `tồn→tồn kho`, `cod→COD`. Generate the candidate list from the train questions (`data/train/train/`, allowed) rather than from public-test questions, which AGENTS.md forbids.
4. **Do not adopt** Vinorm acronyms, the unlicensed `teencode.txt` family, or anything derived from ViLexNorm.
5. **Prefer letting the LLM resolve ambiguous keys.** Expand only unambiguous tokens in preprocessing, and pass the original question plus the glossary hint to the model for the rest, so a wrong expansion cannot silently change the question.

## Edge cases and risks

- **ViSoLex provenance.** The dictionary keys were mined from ViLexNorm-style social media data (CC BY-NC-SA 4.0), and the definitions were generated with GPT-4o. The repo itself is MIT, and a short word-to-word mapping is close to factual data, but a cautious reading says the seed may inherit NC-SA terms. If the team or organizers judge that risky, skip the seed and ship only the hand-written domain overlay. It is small (~50–150 entries) and covers what matters.
- **Case and diacritics:** keys are lowercase with diacritics (`đc` and `dc` are separate keys). Normalize questions with NFC and lowercase before lookup, and match whole tokens only.
- **Number context:** `k`, `tr`, `đ` must be parsed by the numeric/currency parser before word-level expansion.
- **Rulebook first:** if `/data/rulebook.md` defines a term differently, the rulebook wins over any dictionary.

## Acceptance criteria

- [ ] Manifest entry for any shipped list: URL, commit SHA, licence, copyright line.
- [ ] Filter script is deterministic and lives in the repo. The filtered list is built at image-build time, with no network at inference.
- [ ] On train questions: expansion changes no question whose gold answer was already correct without it (regression check), and measurable gain on questions containing abbreviations.

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Claude Code (Claude Opus 5.5)** vào ngày 2026-11-08 cho issue #5.
