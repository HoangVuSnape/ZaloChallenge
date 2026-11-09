---
id: "00_raw_table_profile"
title: "Raw table profile: train and public test"
category: "data_normalization"
status: "analysis"
last_updated: "2026-11-08"
author: "Codex"
model: "GPT-6"
role: "Data analyst"
tags: [profiling, preprocessing]
---

# Raw table profile

## Objective and scope

Describe structural properties of the released train and public-test raw tables to inform Phase 1 decisions. These are aggregate observations, not rules or evidence of successful cleaning. No questions or answers were used. The scan reads files locally and does not modify them. Private-test characteristics may differ.

## Inventory

| Measure | Train | Public test |
|---|---:|---:|
| Businesses | 30 | 14 |
| XLSX / CSV / SQLite files | 107 / 20 / 1 | 69 / 10 / 1 |
| Raw tables: sheets + CSVs + SQLite tables | 339 | 163 |
| Iterated rows, including headers and blanks within sheet dimensions | 3,997,599 | 1,327,970 |
| Files per business, min–max | 1–13 | 1–23 |
| XLSX with one / multiple sheets | 90 / 17 | 60 / 9 |
| SQLite tables | 17 | 17 |

The 26 multi-sheet workbooks contain 2–20 sheets. Under the provisional first-row/banner heuristic below, 18 have identical header sets across sheets, two have overlapping but nonidentical sets, and six have at least one sheet with no header overlap with the first. These are workbook counts, not proof that sheets can or cannot be merged. Header order, duplicates and types are not compared.

Both SQLite files have 17 tables; table widths range from 4 to 25 columns. Train declares 122 TEXT and 35 INTEGER columns; public test declares 131 TEXT and 34 INTEGER columns. Neither database declares primary or foreign keys. Column names and values may still indicate relationships.

## Headers, footers and vocabulary

A second, fast pass chose the first nonempty row as header, except when it had at most two nonempty cells and the next row had at least three. On XLSX sheets this identified row 1 for all 302 train sheets, and row 1 / row 2 for 107 / 29 public sheets. This is a **candidate count**, not a validated detection rate: sparse legitimate headers, blank rows, multi-line headers and banners can defeat the heuristic. It also explains why sheet counts differ from the seven title-bearing workbooks noted in the repository README: sheets and files are different units.

A separate scan flagged 26 train and 20 public tables whose final five rows contained a total-related keyword. These are candidates only: a legitimate final transaction may contain the same word, and totals outside the last five rows are missed. Do not drop these rows on this evidence alone.

Observed header vocabulary includes `mã đơn hàng`, `mã hóa đơn`, `ngày đặt hàng`, `thời gian`, `tên sản phẩm`, `tên hàng hóa`, `số lượng`, `sl`, `đơn vị tính`, `đvt`, `dvt`, `đơn giá`, `thành tiền`, `tổng tiền`, `trạng thái`, `khách hàng`, and English forms such as `amount`. Similar labels can refer to different business concepts; header matching alone is not a role guarantee.

## Cell representations

| Observed pattern | Train cells | Public cells |
|---|---:|---:|
| Text matching comma grouping, e.g. `1,250,000` | 3,280,681 | 829,292 |
| Text matching comma grouping with dot decimal, e.g. `65,000.0000` | 800,613 | 181,268 |
| Text matching ISO date | 350,285 | 335,123 |
| Text matching slash date with four-digit year | 1,365,203 | 521,867 |
| Slash date with both first components ≤ 12 | 554,317 | 211,339 |
| Slash date consistent only with day-first order | 810,886 | 310,528 |
| Slash date consistent only with month-first order | 0 | 0 |
| XLSX values decoded as date/time by openpyxl | 674,328 | 410,761 |

Patterns are syntax matches, not validated semantic values; a numeric-looking code can match. Dates were not calendar-validated. A day-first-only example does not prove that every ambiguous date in the same column is day-first. No matches were found for the narrowly defined dotted-group/comma-decimal, dotted-group-only, or comma-decimal percent patterns; this does not prove those formats never occur, since currency suffixes, spaces, alternative formats and numeric XLSX formatting are outside those patterns. Numeric values between 20,000 and 60,000 without date formatting numbered 281,125 / 225,524; they are **possible**, not confirmed, Excel serials and can be ordinary amounts.

All 30 CSV files decoded as UTF-8 or UTF-8 with BOM and were detected as comma-delimited. The profiler tries UTF-8 with BOM handling first; this does not distinguish the two encodings. Sniffer and decoding results are not guarantees for unseen files.

## README coverage

All 44 businesses have a README mentioning a data-file extension; 27/30 train and 12/14 public READMEs mention the Vietnamese words for column or field. Line counts are 6–20 for 2/2 businesses, 21–50 for 12/5, and 51+ for 16/7. Length and keyword presence are coarse proxies, not an assessment of accuracy or completeness.

## Reproduction and limitations

Run from the repository root using its existing environment:

```bash
.venv/bin/python scripts/profile_raw_tables.py > /tmp/datamate-raw-profile.json
```

The script counts all rows and cells, flags file-level read errors on stderr, and emits aggregate JSON. Its header and footer methods are explicitly provisional. The cell counts and footer candidates above came from a full scan; the first-row and schema counts came from the separate fast pass using the same current header heuristic. SQLite counts were checked independently using read-only `PRAGMA` queries. A full pass can take several minutes. Error counts were zero on the recorded full scan. Detection of number formats and dates is deliberately narrow, and schema comparisons do not establish semantic compatibility. No production parsing, merge or deletion decisions should be inferred without the subsequent decision tickets.

## Question-language profile

Reproduce with `.venv/bin/python scripts/profile_questions.py > /tmp/question-profile.json`. This scans question text only, not answers. All probes were fixed before examining their counts; public-test results are descriptive aggregates and are not a source for a dictionary or model. Counts are questions containing a match unless explicitly labelled occurrences. Categories overlap. Unicode is NFC-normalized first; “no diacritics” includes treating `đ` as a marked letter.

| Fixed surface probe | Train (3,000 questions) | Public test (1,000 questions) |
|---|---:|---:|
| No Vietnamese diacritics | 774 (25.8%) | 262 (26.2%) |
| At least one fixed abbreviation probe | 611 (20.4%) | 70 (7.0%) |
| Slash-separated numeric date candidate | 1,879 | 609 |
| `tháng` / `thang` | 2,023 | 342 |
| `tuần` / `tuan` | 142 | 63 |
| `quý` / `quy` | 81 | 28 |
| `năm` / `nam` | 433 | 109 |
| Selected relative-day expressions | 326 | 103 |
| Repeated-letter Telex candidate | 176 | 11 |
| Telex repeated-letter plus final tone-key candidate | 128 | 4 |
| Numeric `k`, `tr` or `triệu` amount probe | 0 / 0 / 0 | 4 / 2 / 3 |
| Numeric percent expression | 13 | 2 |

Fixed-token occurrences (train / public): `bao nhiu` 185 / 0, `bn` 211 / 11, `dc` 113 / 12, `đc` 116 / 33, `sp` 13 / 9, `ko` 12 / 7, `k` 5 / 0, `nv` 0 / 2; `dt`, `tr`, `kh`, and `sl` 0 / 0. These are literal token counts, not confirmed meanings: `đc`, for example, can have more than one interpretation. The amount probes do not include every Vietnamese number expression. Slash patterns include month/year as well as dates. Telex probes can match ordinary words, names or codes and miss artifacts without the selected patterns; they are not a corrected-error count.

### Exploratory entity surface comparison

`.venv/bin/python scripts/profile_question_entities.py > /tmp/entity-profile.json` compares the first 20 train questions for each of the first three business folders in sorted order to text cells in that same business. For a candidate, a contiguous question phrase of 2–10 tokens and at least eight characters must equal an entire cell after case, Unicode and punctuation normalization. Of 60 questions, 9 had at least one exact surface candidate; another 3 had a candidate only after removing Vietnamese diacritics; 48 had no candidate under these restrictions. Counts are mutually exclusive at question level. This is a small convenience sample, not entity-link recall: arbitrary cells can match by coincidence, questions need not mention an entity, and aliases, abbreviations, substrings within a cell, token changes, and phrases over ten tokens are missed. It supports investigating diacritic-insensitive matching, not choosing a threshold.

> [!INFO] **Agent Attribution**
> Prepared by **Codex (GPT-6)** on 2026-11-08 from local train and public-test raw tables.
