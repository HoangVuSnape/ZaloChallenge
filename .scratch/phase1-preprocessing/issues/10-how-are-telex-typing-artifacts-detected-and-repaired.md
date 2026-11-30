# How are Telex typing artifacts detected and repaired

Type: grilling
Status: resolved
Blocked by: 02
Map: [map.md](../map.md)

## Question

Given the question profile: which rule set detects and repairs Telex/VNI artifacts (`ddieenj` → điện, `vaayj` → vậy) without corrupting valid words, codes or entity names? Where does it sit relative to dictionary expansion and NFC? HITL.

## Related decision

Coordinate ordering and preservation with the decision in [What goes into the teencode dictionary and how are ambiguous tokens handled](09-what-goes-into-the-teencode-dictionary-and-how-are-ambiguous.md); avoid silently rewriting possible entities or codes.

## Answer

Decided with the driver (2026-11-08):

- Preserve the raw question. Make an NFC working copy with mappings back to the original spans. Identify possible numbers, units, codes and entities as protection candidates, without assuming unidentified spans are safe.
- Use deterministic rules for common Telex and VNI tone keys, vowel transformations and `dd`/`d9` → `đ`. Generate candidates only for valid Vietnamese syllables; retain distinct results of valid key placements. This is not general diacritic restoration. Syllable validity alone does not establish intent.
- A repair may enter the primary normalized question only when the key pattern is compatible, a checked vocabulary entry or specific context rule supports it, and there is no significant conflict with a plausible name, code, number or entity. Otherwise preserve the original and expose the alternatives. Entity detection cannot guarantee protection of unseen names. VNI digits in particular may belong to codes or quantities.
- Generate repairs on the NFC copy, then allow teencode dictionary rules to consider both original spans and relevant repair candidates. Preserve original spans, alternatives, transformations and provenance for entity linking and subsequent interpretation; do not turn chained ambiguous transformations into certainty. For example, `ddieenj` can propose `điện` and `vaayj` can propose `vậy`; these examples do not establish accuracy.
- The [train-sample evaluation](12-how-is-the-train-sample-check-for-preprocessing-quality-buil.md) must assess useful repairs, corruption of valid words, entity/code/number preservation and ambiguity handling. Sampling, metrics and acceptance thresholds remain for that ticket. The profile reports unvalidated surface probes, not error rates; no rule or threshold is fitted on public-test questions or answers.
