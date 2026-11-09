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

**Cleaned table**:
An optional structurally transformed representation of source data. Its headers, types or sheet combinations may remain uncertain or incomplete, and it does not establish the result of applying business rules.
_Avoid_: normalized table, processed data

**Column role**:
A possible business meaning of a column in a candidate or cleaned table (for example order date, status, line amount, customer), independent of its Vietnamese header. A role is a hint, not necessarily a confirmed interpretation.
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
