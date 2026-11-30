# Profile the question text in train and public test

Type: task
Status: resolved
Map: [map.md](../map.md)

## Question

What does the question language actually look like? Extend the profiling script and report with: frequency of abbreviations/teencode tokens; share of questions with no diacritics; Telex typing artifacts (e.g. `ddieenj`, `vaayj`); number/amount expressions (`55k`, `1tr2`, `1.5 triệu`); date/period expressions; how entity mentions differ from the exact data values. Aggregate stats and token counts only. AFK.

## Answer

Extended the profiling suite with [question surface probes](../../../scripts/profile_questions.py) and a [train-only entity surface comparison](../../../scripts/profile_question_entities.py). The aggregate findings, reproduction commands and detection limits are in the [raw table and question profile](../../../docs/02_data_normalization/00_raw_table_profile.md#question-language-profile). The probes are descriptive, not validated labels or dictionary entries; the entity comparison is a 60-question convenience sample. Public-test text was used only for aggregate description, not dictionary construction or threshold fitting.

## Review note

Review 2026-11-08: The fixed probes report surface matches, not validated error rates; the 60-question convenience sample does not measure entity-link recall. Retain as exploratory evidence, not a normalization requirement or threshold. The evaluation ticket must measure both preservation and usefulness.
