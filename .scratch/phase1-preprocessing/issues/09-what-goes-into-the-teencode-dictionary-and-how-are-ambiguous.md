# What goes into the teencode dictionary and how are ambiguous tokens handled

Type: grilling
Status: resolved
Blocked by: 02, 03, 05
Map: [map.md](../map.md)

## Question

Given the question profile, the dictionary survey and the compliance decision: which entries are kept, what counts as unrelated teencode to remove, how safe variants are generated, and how context-dependent tokens are resolved (`k` = không vs nghìn after a number, `tr` = triệu, `dt` = doanh thu vs điện thoại)? How do we make sure expansion never alters an entity name? HITL.

## Answer

Decided with the driver (2026-11-08):

- Curate entries by their usefulness in business questions: intent, metrics, entities, time and question words. Exclude unrelated social-media slang. A token with several senses can remain as a candidate; a business sense is not automatically correct. Do not set a target dictionary size before validation.
- Build candidates from train questions and checked self-generated variants; never mine public-test questions for dictionary construction. External sources may be added only after verifying the rights and provenance of the actual data file. ViSoLex is not approved for inclusion while its upstream provenance remains unresolved; this is not a legal conclusion that it is prohibited.
- Generate variants only through explicit transformations such as removing diacritics, known abbreviations or spacing changes. Review semantic and entity/code collisions before acceptance; generated variants do not automatically become expansion rules.
- Expand automatically only when a sufficiently specific context rule supports it. Otherwise preserve the token and expose candidate meanings to later interpretation; do not select a sense merely because it appears first or is common in business. Rules require train-only validation.
- Recognize number expressions such as `50k` and `1tr2` before word-level expansion, preserving the original and parsed result as a candidate. A nearby number alone does not prove a monetary meaning: a span may be a code or entity. Interpret standalone `k` as “không” and `tr` as a monetary unit only when the respective context supports it.
- Preserve the raw question and record expansions as interpretations with provenance. Do not automatically replace spans that may be names, codes or entities when their identity is uncertain; provide the original and candidates to entity linking. Entity recognition can miss unseen names, so this policy does not promise perfect protection.
- For each accepted entry record its variant, candidate meanings, applicability conditions, source and review status; retain conflicts rather than resolving them by dictionary order.
- The train-sample evaluation ticket decides sampling, labels, metrics and thresholds. It must assess entity/code/number preservation, ambiguity handling and usefulness on train questions. The entity-linking and Telex tickets specify their respective interfaces and ordering.

The profiling probes and survey recommendations are exploratory, not validated entries or performance guarantees. The split rulebook remains authoritative at runtime.
