# Survey public Vietnamese teencode and abbreviation dictionaries

Type: research
Status: resolved
Map: [map.md](../map.md)

## Question

Which public Vietnamese teencode / abbreviation / chat-normalization word lists exist on GitHub (and similar), what are their licences, size, format and coverage of business/retail vocabulary, and which are safe to vendor into the image (licence must permit use; record source + revision)? Recommend which to adopt and what filtering they need. AFK.

## Answer

Research (2026-11-08). Full write-up: [`docs/research/teencode_dictionaries.md`](../../../docs/research/teencode_dictionaries.md).

- No public list targets retail or accounting. Primary source: a hand-written retail glossary (~50–150 entries) built from train questions (`dthu`, `sp`, `sl`, `đh`, `hđ`, `ncc`, `ck`, …).
- Optional seed: ViSoLex `dict/dictionary.json` (HaDung2002/visolex, MIT, commit `53c62c728e`, 3,091 keys). Its keys may derive from CC BY-NC-SA data; decide in ticket 09.
- If seeded: drop profanity, pronoun/kinship, education/media and name terms; drop or hand-rank the 295 multi-candidate keys (`sp→sư phạm`, `ck→chồng`, `tr→trời`); route `k`/`tr`/`đ` after numbers to the numeric parser; expand only unambiguous tokens.
- Unusable: Vinorm `Acronyms.txt` (harmful senses), the common 394-line `teencode.txt` (no licence), ViLexNorm and derivatives (CC BY-NC-SA).

## Review note

Review 2026-11-08: Treat the retail glossary size and seed as recommendations, not approved deliverables. ViSoLex has an MIT repository label but unresolved upstream provenance; do not vendor it until the actual file and upstream rights are verified. The survey cannot establish that no other suitable list exists. Ticket 09 decides the dictionary policy and permitted inputs.
