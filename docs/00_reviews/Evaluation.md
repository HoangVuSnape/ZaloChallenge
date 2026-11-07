---
id: "Evaluation"
title: "Official Evaluation tab — DataMate"
category: "reviews"
status: "official"
last_updated: "2026-11-07"
author: "Claude Code"
model: "Claude Opus 5.5"
role: "Transcriber"
source_ref: "https://challenge.zalo.ai/portal/datamate → Overview → Evaluation (images transcribed to text)"
tags:
  - official
  - evaluation
---

**Per-question scoring**

Each answer is scored **correct**, **wrong** or **abstain**. An answer of type abstain (or a missing answer) is an abstain. Any other answer is correct only if its type equals the reference type **and** its value matches the reference as follows; otherwise it is wrong. No partial credit.

| Type | Answer content | Example | Matching rule |
|---|---|---|---|
| `number` | A numeric value (VND amounts, counts, quantities) | `48250000` | Exact match. Reference values are integers (VND amounts, counts, quantities) or rounded to 2 decimals. |
| `percent` | A percentage value, in percent | `-12.45` | Exact match after rounding to 2 decimal places; the sign must be correct. |
| `string` | A name (product, customer, branch, weekday, …) | `"Sting dâu 330ml"` | Both the answer and each accepted form of the reference are normalized, then compared for exact equality. Normalization: (1) Unicode NFC; (2) lowercase; (3) every character that is not a letter, a digit or whitespace is replaced by a space; (4) leading/trailing whitespace removed and runs of whitespace collapsed to one space. Diacritics are not removed. Each reference lists its accepted forms: every spelling of the name that occurs in that business's data, plus its code — after normalization, e.g. `sting dâu 330ml`, `sp0042`. |
| `date` | A date in ISO format | `"2026-08-15"`, `"2025-09"` | Exact match. `yyyy-mm-dd`; questions about a month: `yyyy-mm` (e.g. `"2025-09"`). |
| `boolean` | `true` / `false` | `true` | Exact match. |
| `list` | An ordered list of names or numbers, in the order the question asks for (or the rulebook default) | `["Cà phê sữa", "Bạc xỉu", "Trà đào"]` | Always ordered, and matched position by position. The order is the one the question asks for, or the rulebook default when the question gives none (see Ranking questions below). Elements are matched with the `string` or `number` rule. |
| `table` | A small table: column names and rows | `{"columns": [...], "rows": [[...], ...]}` | Columns are matched by normalized name; if the names do not match, by position. Rows are matched as a set; name cells with the `string` rule, numeric cells with the `number` rule. |
| `unanswerable` | The data does not contain what is needed to answer | — | Correct if and only if the reference is `unanswerable`. |
| `abstain` | The agent chooses not to answer | — | Scored as abstain regardless of the reference. |

<sub>Transcribed from the official image: [assets/evaluation_answer_types.png](assets/evaluation_answer_types.png).</sub>

**Ranking questions.** Rankings use the criterion stated in the question, or the rulebook default when the question gives none, in descending order of that criterion over valid orders only; elements with equal values are ordered by code, ascending. Questions whose reference ranking has a tie at the _k_ boundary (or at rank 1 for “… nhất” questions) are excluded from the test sets. When fewer than _k_ candidates exist, the reference answer is all of them.

**Score**

The leaderboard metric is **Penalized Accuracy (PA)** over the _N_ questions of a test set:

$$
\mathrm{PA} = \frac{1}{N}\sum_{i=1}^{N} s_i,\qquad
s_i = \begin{cases} 1 & \text{answer } i \text{ is correct}\\ 0 & \text{answer } i \text{ is abstain}\\ -1 & \text{answer } i \text{ is wrong} \end{cases}
$$

<sub>Transcribed from the official image: [assets/evaluation_pa_formula.png](assets/evaluation_pa_formula.png).</sub>

Any answer given to an unanswerable question counts as wrong. All questions carry equal weight. Ties in the final ranking are broken by total inference time in the organizers’ re-run, then by earlier submission.

**Implication for the agent:** a wrong answer costs 1 point and an abstain costs 0, so answering has positive expected value only when P(correct) > 0.5.
