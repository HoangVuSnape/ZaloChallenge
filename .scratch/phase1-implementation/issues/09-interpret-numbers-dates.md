# 09: Interpret numbers and dates without losing ambiguity

**What to build:** Let a consumer request source-linked number and date interpretations without confusing candidates, failures or empty values with established facts.

**Blocked by:** 05: Catalog a business and read original CSV evidence.

**Status:** handed-off

**Owner:** Business data + DuckDB group. Handed off on 2026-11-10: outside the question-preprocessing scope of `tuan/preprocessing`. Kept as a reference proposal; the owning group decides whether to reuse, change or drop it. Do not implement it on this branch.

- [ ] Preserve original values, source references, transformations, units, precision, assumptions and competing interpretations for mixed locale numbers, expressions, percentages and code/name collisions.
- [ ] Expose valid ambiguous, partial and absolute dates, times and conditional sheet-year candidates; support both Excel date systems where metadata is available and disclose missing evidence.
- [ ] Distinguish unprocessed, empty, invalid, read failure and parse failure; never silently substitute zero, round away source precision or resolve relative time.
- [ ] Verify consumer-visible behavior with synthetic fixtures covering `55k`, `1tr2`, percent text versus cell format, 1900/1904 serials, invalid and yearless dates and ambiguous separators.
