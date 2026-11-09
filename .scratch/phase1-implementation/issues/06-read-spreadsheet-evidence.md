# 06: Read spreadsheet source evidence

**What to build:** Let a consumer inspect original XLSX sheets, values and available spreadsheet metadata within a declared budget.

**Blocked by:** 05: Catalog a business and read original CSV evidence.

**Status:** ready-for-agent

- [ ] Discover sheets including hidden ones and read cells in bounded windows with stable, 1-based source positions, preserving blank cells, duplicates and material outside candidate tables.
- [ ] Expose available hidden-row and sheet status, merged ranges, cell formats, workbook date system, formulas and cached values; disclose unavailable metadata rather than inventing values.
- [ ] Use the specified bounded value reader and on-demand metadata pass; report partial coverage when metadata work exceeds its budget without blocking independent value reads.
- [ ] Exercise synthetic XLSX fixtures through the consumer interface, including hidden content, formulas, merged cells and resource-limited metadata.
