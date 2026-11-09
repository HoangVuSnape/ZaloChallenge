# 12: Find entity links and refine questions

**What to build:** Let a consumer retrieve source-grounded entity-link candidates and refine a question only when source coverage and validated rules justify it.

**Blocked by:** 05: Catalog a business and read original CSV evidence; 11: Prepare reversible question variants.

**Status:** ready-for-agent

- [ ] Search original source values independently of guessed table boundaries or roles, preserving question spans, original values, leading-zero codes, occurrence references, transformations and retrieval evidence.
- [ ] Support scoped exact/NFC and appropriate normalized variants, bounded expansion, truncation and separate search/index coverage; do not equate an empty completed search with unanswerability or semantic recall.
- [ ] Promote a repair only for a qualified versioned rule after a completed scoped search with no significant source, number or code conflict; partial, failed and unstarted searches cannot promote.
- [ ] Verify consumer behavior with synthetic CSV, XLSX and SQLite evidence, identical values in distinct locations, ambiguous names, leading zeros and truncated or failed searches.
