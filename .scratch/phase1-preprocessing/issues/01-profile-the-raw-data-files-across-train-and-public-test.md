# Profile the raw data files across train and public test

Type: task
Status: resolved
Map: [map.md](../map.md)

## Question

What do the raw tables actually look like? Build a profiling script (kept in the repo) and a numbered report under `docs/` with aggregate stats only, covering: file/sheet inventory per business; header-row position and title banners; footer/total rows; multi-sheet workbooks and how similar their schemas are; number formats seen (`1.250.000`, `65,000.0000`, `12,5%`); date formats (DD/MM/YYYY, ISO, Excel serials, ambiguous DD/MM vs MM/DD); CSV encodings/delimiters; SQLite schemas; the vocabulary of Vietnamese column headers; README quality per business. AFK. Resolved when the report exists and its findings are linked here.

## Answer

Completed the aggregate raw-table scan and profiling script. The [raw table profile](../../../docs/02_data_normalization/00_raw_table_profile.md) records inventory, candidate headers and footers, sheet similarity, formats, SQLite schemas and README indicators, with method limitations. The reusable [profiling script](../../../scripts/profile_raw_tables.py) reads both splits locally and emits aggregate JSON. The recorded full scan had no file-read errors.

## Review note

Review 2026-11-08: The inventory remains useful descriptive evidence, not proof that headers, totals, joins or cleaned tables are correct. The scan does not validate source preservation, multiple tables per sheet, semantic compatibility or end-to-end queryability. The business-data contract and train evaluation tickets cover those gaps; no new resolution is implied.
