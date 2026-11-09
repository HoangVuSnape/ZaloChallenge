# 11: Prepare reversible question variants

**What to build:** Let a consumer prepare a question independently of business data while retaining its raw text and uncertain interpretations.

**Blocked by:** None (can start immediately).

**Status:** ready-for-agent

- [ ] Preserve the question record and raw-to-NFC span mappings; generate number, unit and code protection candidates before valid Telex/VNI alternatives, then contextual teencode candidates and the raw-derived diacritic-free variant.
- [ ] Preserve overlapping number, code and word readings, transformation chains and ambiguous dictionary meanings; do not promote VNI digits in protected spans or make source-dependent promotions in preparation.
- [ ] Build versioned candidate rules and dictionaries from train and checked self-generated material only; retain entry provenance and review status, and do not use unapproved external sources.
- [ ] Exercise the consumer interface with synthetic questions covering NFC offsets, `đ`, Telex/VNI, `55k`, code collisions, incomplete budgets and ambiguous expansions.
