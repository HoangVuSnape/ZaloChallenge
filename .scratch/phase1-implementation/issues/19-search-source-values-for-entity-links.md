# 19: Search source values for entity links

**What to build:** Let a consumer retrieve source-grounded entity-link candidates for question phrases from a business's original source values.

**Blocked by:** 05: Catalog a business and read original CSV evidence; 18: Agree the search-evidence contract with the data and integration groups.

**Status:** handed-off

**Owner:** Integration group (`linking/`) with Business data + DuckDB. Handed off on 2026-11-10: split from the former ticket 12; outside the question-preprocessing scope of `tuan/preprocessing`. Kept as a reference proposal; the owning group decides whether to reuse, change or drop it. Do not implement it on this branch.

- [ ] Search original source values independently of guessed table boundaries or roles, preserving question spans, original values, leading-zero codes, occurrence references, transformations and retrieval evidence.
- [ ] Support scoped exact/NFC and appropriate normalized variants, bounded expansion, truncation and separate search/index coverage; do not equate an empty completed search with unanswerability or semantic recall.
- [ ] Return results in the agreed search-evidence contract type so that 12 can consume them unchanged.
- [ ] Verify consumer behavior with synthetic CSV, XLSX and SQLite evidence, identical values in distinct locations, ambiguous names, leading zeros and truncated or failed searches.
