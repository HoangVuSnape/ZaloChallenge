# 07: Read SQLite source snapshots safely

**What to build:** Let a consumer inspect original SQLite tables as committed, read-only source evidence without silently coercing mixed values.

**Blocked by:** 05: Catalog a business and read original CSV evidence.

**Status:** handed-off

**Owner:** Business data + DuckDB group. Handed off on 2026-11-10: outside the question-preprocessing scope of `tuan/preprocessing`. Kept as a reference proposal; the owning group decides whether to reuse, change or drop it. Do not implement it on this branch.

- [ ] Discover and read tables with source references and preserved duplicate multiplicity, retaining original storage types or reporting unsupported conversions and attribution limitations.
- [ ] Read a consistent committed snapshot including relevant WAL and companion files without writing to the input; report failed or partial scope when consistency cannot be guaranteed.
- [ ] Package and pin the DuckDB SQLite extension for offline use and include relevant source files and reader versions in compatibility fingerprints.
- [ ] Verify through synthetic SQLite fixtures, including an active WAL and mixed storage types, that input files remain unchanged and independent sources remain usable after failures.
