# DataMate

An offline agent that answers colloquial Vietnamese questions about one small business's raw tabular data, returning a typed answer, `unanswerable`, or an abstention.

## Language

### Inputs

**Business**:
One shop's folder of raw data files plus its `README.md`, identified by a `business_id`.
_Avoid_: store, shop, company, client

**Split**:
One released set of businesses and questions (train, public test, private test), each with its own rulebook.
_Avoid_: dataset, fold

**Rulebook**:
The split's `rulebook.md` stating default business rules and answer formats; it differs between splits.
_Avoid_: rules file, config

**As-of date**:
The date a question treats as "today" when resolving relative time expressions.
_Avoid_: current date, today, reference date

### Preprocessing

**Business data catalog**:
An inventory of a business's source files, discovered raw tables and candidate tables, including their preparation state and what remains unknown.

**Evidence coverage**:
The source scope for which a specified preparation or retrieval operation was performed, and whether it completed. Completed coverage does not by itself establish that an interpretation is correct.

**Raw table**:
A source unit as it sits in a file: an XLSX sheet, a CSV, or a SQLite table, with source content intact. One raw table need not correspond to exactly one business table; it can contain multiple candidate tables.
_Avoid_: source data, input table

**Candidate table**:
A proposed table structure identified in the source data; its boundaries, header and relationship to raw tables may be uncertain.
_Avoid_: confirmed table

**Silver table**:
A raw table with its structure recovered (header row found, fully empty rows and columns removed) and every non-empty source row kept with its cell text verbatim and its provenance (file, sheet, row position, year stated by the sheet or file name). It applies no business meaning: no row is dropped for being a total, no value is read as a number or date.
_Avoid_: cleaned table, normalized table, processed data

**Gold table**:
One of a fixed set of business tables (orders, order lines, payments, stock…) whose names, columns and types are the same for every business. A gold table is built from silver tables through a binding and applies only the rulebook's file-recording rules; business rules such as which orders count as revenue are applied later, by metrics.
_Avoid_: cube, fact table, final table

**Binding**:
For one business, the evidence-backed assignment of silver columns to concepts and of silver tables to gold tables, with the evidence (README description, header, value profile) and the columns rejected and why.
_Avoid_: mapping, schema match

**Concept**:
A business meaning a column can carry (order code, order date, line amount, quantity…), with a fixed value type. Whether a value is read as an identifier, a number or a date follows from its concept, never from its header text.
_Avoid_: field, semantic type

**File convention**:
A recurring way businesses lay out rows that are not data: total and subtotal rows, header rows repeated inside the data, non-goods lines (vouchers, shipping fees), separate returns tables. Each convention is declared once and applies to every business.
_Avoid_: summary keyword, cleaning rule

**Invariant gate**:
The set of checks, computed from the raw files independently of the pipeline under test, that every business's gold tables must satisfy (no row lost without a reason, identifiers kept verbatim, no total row kept, money conserved, plausible magnitudes); a change that raises a new failure on any known business does not land.
_Avoid_: audit, data test

**Column role**:
A possible business meaning of a column in a candidate or silver table (for example order date, status, line amount, customer), independent of its Vietnamese header. A role is a hint, not necessarily a confirmed interpretation.
_Avoid_: column type, semantic type, field kind

**Relationship candidate**:
A proposed connection between business-data source regions or columns, supported by scoped evidence but not necessarily established as a business relationship.

**Normalized question**:
A question represented for interpretation after Unicode normalization and supported teencode or Telex/VNI interpretations, kept alongside the raw question and uncertain alternatives.
_Avoid_: cleaned question, rewritten query

**Reference normalized question**:
A proposed or human-reviewed normalization of a train question, retained as reference data for developing or evaluating question normalization.
_Avoid_: gold question, ground-truth normalization

**Number or date interpretation**:
A proposed reading of an original business-data value or question span as a number or date. It remains connected to its source and may have alternatives or unresolved uncertainty.

**Entity link**:
A mapping from a phrase in a question to a candidate exact value in the business's source data (such as a product name, customer name or item code); the mapping may be ambiguous.
_Avoid_: entity match, lookup, resolution
