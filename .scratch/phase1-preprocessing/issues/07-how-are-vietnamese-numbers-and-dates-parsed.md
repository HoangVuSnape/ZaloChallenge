# How are Vietnamese numbers and dates parsed

Type: grilling
Status: resolved
Blocked by: 01, 15
Map: [map.md](../map.md)

## Question

How should generic parsing produce candidate numeric and date interpretations without losing original values? Decide evidence for locale, percent, Excel serial and type inference; handling of ambiguous, mixed and unparseable values; and how downstream consumers see uncertainty and provenance. HITL.

## Related decision

Respect the original-value access and explicit interpretation selection in [What is the business-data preparation contract](15-what-is-the-business-data-preparation-contract.md); a parse failure must not silently become zero.

## Comments

### Round 1 — 2026-11-08

Agreed with the driver:

- Phase 1 proposes numeric and date interpretations for business data, and numeric, amount and absolute-date spans in questions. Resolving relative time and applying the runtime rulebook to determine periods remain in later phases.
- Produce interpretations per source value or question span, using column, sheet, README and source-format information as scoped evidence. Do not force every value in a column into one type; preserve the possibility that a numeric-looking value is a code or a name.
- Link results to original values or question spans and locations, with candidate interpretations, transformations and evidence. Distinguish empty data, unprocessed data, read or parsing failures, ambiguity and preferred interpretations. A preferred interpretation needs evidence; parsing failures do not become zero. The concrete API remains for the consumer-interface ticket.

### Round 2 — 2026-11-08

Agreed with the driver:

- Retain valid alternatives when separators or date order are ambiguous, such as `1,234` or `05/06/2026`. Scope supporting evidence to its source, including README, format and related values; prefer an interpretation only under a rule checked on train or self-generated data. Do not assume one locale solely from Vietnamese text, and preserve exceptions in mixed columns.
- Propose an Excel-serial date only when there is relevant date evidence, such as date type/format or column, sheet and neighboring-cell context. Use the workbook's date system when available; expose source number, format, epoch and reader interpretation separately where available. Do not convert numbers merely because they fall in a date-like range. Preserve hours, minutes and seconds where present.
- Represent `12,5%` as 12.5 percent, equivalent to a ratio of 0.125, with units and conversion explicit. Distinguish an Excel number with percent format from percent text and avoid treating a percent-like span inside a name or code as necessarily a measurement. Preserve source precision, use exact decimal processing where feasible and defer answer rounding to the relevant rulebook/output stage. The original discussion used the term `percentage points` imprecisely; see the review clarification below.
- Preserve a date lacking a year as a partial interpretation. Where evidence supports it, also expose a conditional candidate using the sheet year; apply the condition according to the runtime split's rulebook. Invalid dates remain invalid or unresolved, never silently repaired or treated as missing.

Evidence: a read-only train sample contains a date column with both text `01/02/2025` and a numeric `45689` formatted `General`, and another sheet with `1/1` and a year in the sheet name. These are examples, not evidence of prevalence. The train rulebook's §8 specifies the sheet-year rule; the runtime rulebook can differ. [Microsoft's Excel date systems documentation](https://support.microsoft.com/en-us/excel/date-systems-in-excel) describes the 1900 and 1904 systems.

### Round 3 — 2026-11-08

Agreed with the driver:

- Expose values and source scopes that are unprocessed, failed or ambiguous; do not silently drop such values and present a partial result as complete. Later consumers may revisit the source or choose a supported interpretation; where evidence is insufficient, they may abstain. A parse failure alone does not establish `unanswerable`.
- Recognize candidates such as `55k` → 55,000 and `1tr2` → 1,200,000 when the corresponding multiplier interpretation is supported, while preserving the original span and possible code/name interpretations. Attach a currency such as VND only with evidence. Expose sign, unit and multiplier transformations; do not apply product unit-conversion semantics in Phase 1.
- Rules and source evidence are the foundation. A suitable local inference model may optionally propose source-grounded interpretations for unusual or conflicting formats. Check syntax and value validity deterministically, preserve uncertainty, and do not treat those checks as proof of meaning. Model assistance is not a default without train or self-generated evaluation; all inference models count towards the 15B and overall runtime limits.
- Require train and self-generated evaluation of numeric/date interpretations, including mixed formats, separators, percentages, 1900/1904 serials, invalid or yearless dates, times and collisions with codes/names. Assess missed correct candidates, incorrect preferred interpretations, source/coverage preservation and cost. The quality-evaluation ticket decides sampling, metrics and acceptance thresholds.

### Round 4 — 2026-11-08

Agreed with the driver:

- A plain number in a column headed `Tỷ lệ (%)` does not by itself determine scaling: for example, `0.125` may mean 0.125% or a 0.125 ratio equivalent to 12.5%. Keep reasonable interpretations and only prefer one with suitable evidence; do not automatically multiply or divide by 100 based solely on the header.
- Preserve the granularity of a month-only interpretation such as `05/2025` without inventing a day; do not choose a century for a two-digit year without supporting evidence or assign a timezone that the source does not state. If a workbook's date system is unreadable, retain the source number and disclose any assumptions or remaining possible systems instead of choosing one as certain.
- Per-value interpretations need not be fully scanned and materialized at startup. Support bounded or on-demand processing with scope-level rules and per-value exceptions, reporting examined scope, failures and candidate-generation limits. A single candidate does not establish that no other interpretation exists.

## Answer

Decided with the driver and confirmed as a whole on 2026-11-08. Phase 1 proposes interpretations; it does not assert that every source value has one correct, discoverable type or apply the split's business rules.

### Scope and consumer contract

- Propose numeric and date interpretations per business-data value, and numeric, amount and absolute-date interpretations per question span. Retain access to the original source value or question span and its location. A numeric-looking value may also be a code or name; do not force an entire mixed column to one type. Resolving relative time and applying the runtime rulebook to determine periods remain in later phases.
- Expose each candidate's value and type, relevant unit or granularity, source reference, transformations, supporting evidence and assumptions. Distinguish unprocessed, empty, read failure, parse failure, ambiguous and preferred interpretations; expose alternatives and candidate-generation limitations. A single candidate does not prove alternatives are impossible. A preferred interpretation needs scoped evidence and rules checked on train or self-generated data; no unsupported numerical confidence score is required.
- Consumers explicitly choose source data or an interpretation and can request more evidence within the resource limits. Report the scope examined and failed or unprocessed values. Do not silently substitute zero or present a partial calculation as complete after dropping failed values. A consumer may inspect the source and resolve an interpretation; if the remaining evidence is insufficient, it may abstain. Parse failure alone does not establish `unanswerable`.
- Allow bounded, incremental or on-demand interpretation, with rules for a source scope and per-value exceptions; no full scan or physical copy per cell is required at startup. The [consumer-interface decision](17-what-is-the-concrete-phase-1-consumer-interface.md) will specify operations and data shapes.

### Numbers, units and percentages

- Generate valid candidates for locale-sensitive separators rather than imposing a Vietnamese locale globally: `1,234`, for example, can represent 1,234 or 1.234. README statements, source formats and related values may support a candidate within their actual scope; preserve conflicts and mixed-format exceptions.
- Recognize number-expression candidates such as `55k` → 55,000 and `1tr2` → 1,200,000 when the multiplier reading is supported. Preserve the original span, possible code/name readings, sign and transformations. Attach VND or another semantic unit only when evidence supports it. Product unit-conversion semantics remain in Phase 2.
- For `12,5%`, distinguish the percentage value 12.5 from its equivalent ratio 0.125 and record any conversion. An Excel value of 0.125 with percent formatting has a percent display interpretation, but keep the stored value and format separate from text `12,5%`. A percent-like span in a name or code is not necessarily a measurement. A plain `0.125` beneath a percent header may mean 0.125% or a 0.125 ratio; a header alone does not justify an automatic factor of 100.
- Preserve available source precision and use exact decimal processing where feasible; do not silently round during preparation. Apply answer formatting and rounding only at the relevant later stage. Source-reader limitations must be disclosed rather than inventing unavailable precision.
- The challenge's final-answer contract is mandatory: a `percent` answer is a JSON number on the percent scale (where 100 denotes 100%), without `%`; `12,4%` is `12.4`, not `0.124` or `"12,4%"`. It is matched after rounding to two decimal places, with the sign preserved. Thus a value already established as the ratio `0.124` must be multiplied by 100 exactly once for a percent answer; a value already established as 12.4 percent must not be multiplied again. A `number` answer is also a JSON number without grouping separators or units, with monetary values in integer VND. See [Evaluation](../../../docs/00_reviews/Official_competition_rules.md), [Data](../../../docs/00_reviews/Official_competition_rules.md) and the runtime rulebook §9. This describes the answer boundary; it does not decide the units of every input cell.

### Dates and Excel values

- Preserve valid alternatives for ambiguous day/month order, such as `05/06/2026`. Validate calendar components; invalid dates remain invalid or unresolved and are not silently repaired or treated as missing.
- Keep partial dates and their precision: `1/1` can remain day/month without a year, while `05/2025` can remain a month without an invented day. Where supported, offer a sheet-year interpretation conditionally and apply that condition according to the runtime split's rulebook. Do not choose a century for a two-digit year without evidence, invent a timezone, or discard available time components.
- Propose an Excel serial-date interpretation only when relevant type, format or source context provides evidence; a number in a date-like range alone is insufficient. When available, retain or expose the source number, workbook date system, cell format and reader result separately, as well as hours, minutes and seconds. If the epoch or another source detail cannot be read, disclose that limitation and any conditional possibilities rather than asserting one as certain. Do not silently convert an invalid calendar date.

### Optional model assistance and evaluation

- Rules and source evidence form the baseline. A suitable local inference model may optionally propose source-grounded interpretations for unfamiliar or conflicting formats. Validate source references, syntax and candidate values deterministically where possible; these checks do not prove the intended meaning. Preserve alternatives and uncertainty. Do not make model assistance the default without train or self-generated evaluation; all inference models and work remain within the combined 15B and six-hour limits. The map's existing constraints on a separate question-normalization model continue to apply.
- The [train-sample quality decision](12-how-is-the-train-sample-check-for-preprocessing-quality-buil.md) owns sampling, metrics and thresholds. Require evaluation of candidate omissions, incorrect preferred readings, source and coverage preservation, and cost using train and self-generated examples. Cover mixed formats, locale, percent scaling, both Excel date systems, invalid and incomplete dates, times, and collisions with names/codes. Build and validate rules, prompts and thresholds using train and self-generated data only. Runtime source evidence is used to interpret the input being answered, not as training or evaluation data.

### Evidence and limits

The [raw table profile](../../../docs/02_data_normalization/00_raw_table_profile.md) records many syntactically ambiguous dates and date-like numbers; its pattern counts do not establish the intended interpretations. A small read-only train inspection found `01/02/2025` beside numeric `45689` with `General` format in a date column, `1/1` on a sheet named for 2025, a timestamp with seconds, and percentage text inside product names. These examples do not establish prevalence or private-test behavior. Train rulebook §8 supplies a sheet-year rule, but the runtime rulebook can differ. Excel's [1900 and 1904 date systems](https://support.microsoft.com/en-us/excel/date-systems-in-excel) and [percentage formatting](https://support.microsoft.com/en-us/excel/format-numbers-as-percentages-in-excel) are distinct from the underlying value. No parser, evaluated accuracy or acceptance threshold is established by this decision.

## Review clarification — 2026-11-08

On the driver's request, the answer contract was checked against the official [Evaluation](../../../docs/00_reviews/Official_competition_rules.md), the original [evaluation image](../../../docs/00_reviews/assets/evaluation_answer_types.png), and §9 of both the train and public-test rulebooks. Both rulebooks give `12.4` as the correct `percent` answer for 12.4% and reject `0.124` and `"12,4%"`. These requirements govern submitted answers, not a universal representation for all business-data cells.

The earlier phrase `12.5 percentage points` was imprecise: `12.5%` is a percentage value, while percentage points describe a difference between percentage values. For example, a change from 10% to 12.5% is an increase of 2.5 percentage points and a 25% relative increase. The agreed numeric equivalence `12.5% = 0.125` is unchanged; the terminology and final-answer requirement are clarified above.
