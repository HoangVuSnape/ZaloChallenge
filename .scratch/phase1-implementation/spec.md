# Phase 1 data and question preprocessing — implementation handoff

Status: ready-for-agent

Canonical specification: [Phase 1 data and question preprocessing](../../docs/02_data_normalization/01_phase_1_preprocessing_spec.md). This handoff indexes that specification for planning; the linked spec and official challenge documents govern details. Do not interpret this handoff as evidence of an existing implementation or completed evaluation.

## Scope on `tuan/preprocessing` (updated 2026-11-10)

The driver's team assignment is now **question preprocessing only**; business-data preprocessing is done by another group (see the ownership table in [team project structure](../../docs/02_data_normalization/02_team_project_structure.md)).

- **In scope here:** 01–04 (reference normalized questions), 11 (prepare question variants), 12 (refine questions from search evidence), 15 (measure question preprocessing quality), 18 (search-evidence contract), and the question part of 17.
- **Handed off (`Status: handed-off`):** 05–10, 13, 14, 16, 19, 20. They stay as reference proposals for the owning groups and must not be implemented on this branch.
- Stories and decisions below about business data, storage and resources describe the wider Phase 1 design; for this branch they are context, not work.

## Problem Statement

A later consumer must interpret colloquial Vietnamese questions against heterogeneous business files without losing the original evidence or confusing guesses and partial coverage with facts. Files may contain irregular spreadsheets, CSVs, SQLite databases, ambiguous values and inconsistent structure. Question variants may collide with names, numbers and codes. The inference environment is offline and resource-limited.

## Solution

Build Phase 1 as an in-process, bounded, source-first preparation interface. It catalogs and reads business data, offers explicit interpretations and source-grounded entity candidates, and preserves question text and alternatives. DuckDB is the internal database, with optional Parquet; original inputs remain read-only and independently accessible. Report provenance, coverage, uncertainty and failures throughout. Later phases consume the evidence and own business semantics and final answers.

## User Stories

1. As a downstream consumer, I want to discover business files and source units, so that I can locate evidence without assuming a universal schema.
2. As a downstream consumer, I want to read original values and locations, including blanks, duplicates and content outside proposed tables, so that I can verify derived interpretations.
3. As a downstream consumer, I want unsupported sources and inaccessible metadata reported by scope, so that failures are not mistaken for absent data.
4. As a downstream consumer, I want candidate table regions and headers with evidence and alternatives, so that irregular spreadsheets remain interpretable.
5. As a downstream consumer, I want hidden content, formulas and cached values exposed where available, so that source information is not silently discarded.
6. As a downstream consumer, I want proposed row roles and sheet relationships, so that I can inspect exclusions or combined views without accepting an unverified structure.
7. As a downstream consumer, I want source-linked number and date candidates with alternatives and units, so that ambiguous formats are not coerced into a false fact.
8. As a downstream consumer, I want column-role and relationship candidates with scoped evidence, so that I can investigate business data without a fixed schema.
9. As a downstream consumer, I want optional structural joins to preserve multiplicity and report collisions and unmatched rows, so that I can detect misleading results.
10. As a downstream consumer, I want raw questions and mapped normalized variants preserved, so that repairs remain traceable and reversible.
11. As a downstream consumer, I want abbreviation and typing-repair alternatives protected against names, numbers and codes, so that uncertain normalization does not corrupt meaning.
12. As a downstream consumer, I want source-grounded entity candidates and their retrieval methods, so that I can inspect exact values and ambiguity.
13. As a downstream consumer, I want operation budgets, coverage, pagination and continuation, so that I can distinguish completed work from truncation and expand evidence when resources allow.
14. As a downstream consumer, I want only explicitly selected views and evidence-backed preferred interpretations, so that a candidate is not silently treated as correct.
15. As an operator, I want compatible work cached within a run and invalidated when dependencies change, so that repeated questions reuse work without stale results.
16. As an operator, I want interrupted publication, cache corruption and storage exhaustion handled explicitly, so that incomplete artifacts are not reported as complete.
17. As an operator, I want work bounded by time, memory, storage and concurrency, so that the whole offline run can make progress within the shared deadline.
18. As an evaluator, I want contract tests and separately reported train-only quality measurements, so that file loading is not mistaken for semantic accuracy.
19. As an evaluator, I want held-out businesses and independently reviewed source-grounded labels, so that evaluation limitations and potential overfitting are visible.
20. As an operator, I want model assistance gated by eligibility and measured benefit, so that unverified model proposals never become default behavior.
21. As a developer, I want reference normalized questions proposed by the OMP agent from development-business train questions and reviewed by a human, so that normalization can be evaluated and a project normalization model fine-tuned without leaking the evaluation holdout.

## Implementation Decisions

- The canonical spec defines the logical operations, result shapes, validation gate, source references, lifecycle and coverage; implement them incrementally without assuming later-phase implementations.
- Use run-scoped DuckDB for internal catalog, state, lookup and suitable table-shaped artifacts, with optional Parquet and one coordinating read-write process. Preserve original source access and apply dependency-aware invalidation and recoverable publication.
- Read SQLite sources safely, preserving committed snapshots and reporting conversion limitations; package any required DuckDB extension for offline use. XLSX and CSV handling, metadata, and failure behavior follow the canonical spec.
- Keep preparation generic: no per-business or per-file hard-coded fixes, no identifier-based branching, and no universal business schema. Preserve raw text, values, source locations, alternatives and uncertainty.
- Business rules, relative-time resolution, answer generation and final abstention belong to later phases. The split rulebook is read at runtime; never write to `/data`.
- Optional structural model assistance is not a default without the specified evidence. A separate normalization model must satisfy the under-1B and total-model gates and demonstrate benefit under the specified evaluation. Neither model is selected.
- Limits, thresholds and target-hardware performance remain to be selected or measured under the canonical spec. Do not tune on public/private test answers.
- Existing profiling and experiment scripts are evidence and potential prior art, not a production Phase 1 implementation or a mandate to reuse their internals.
- Reference normalized questions (canonical spec §3.15) are a development-time deliverable, not inference code. The OMP agent proposes them; it is outside the submitted image, so it does not count toward the 15B budget and no offline claim is made for it. Select and record the evaluation holdout before the first generation run and exclude all questions of its businesses. Use the §3.15 JSONL record format with its review states; every proposal starts `unreviewed`, only a human changes its status, and only `accepted` or `revised` records enter fine-tuning data. Record generation provenance and keep records out of git. A fine-tuned model used at inference must pass the §2 and §3.13 gates.

## Testing Decisions

- The primary seam is the Phase 1 consumer interface: exercise observable results using synthetic CSV, XLSX and SQLite fixtures, including source reads, candidate generation, question preparation, entity retrieval, provenance, coverage, bounded operations and failures. Test behavior rather than internal layouts or specific heuristics.
- Add lower-level tests for readers, cache publication, invalidation or difficult algorithms when a failure cannot be reliably observed or diagnosed through the consumer interface. Existing `unittest` experiments provide examples, not proof that the production contract is covered.
- Cover the canonical spec's required test matrix, including mixed types, WAL snapshots without writes to `/data`, duplicate and hidden data, ambiguous parsing, protected spans, invalid cursors, storage exhaustion and safe deadline behavior.
- Evaluate train-only and self-generated quality separately from contract checks. Preserve the held-out business and independent-review protocol, report uncertainty and unresolved labels, and lock thresholds on development data before held-out evaluation.
- For reference normalized questions, check that no holdout or public/private-test question appears, every record conforms to the §3.15 format, offsets index `raw_text`, and the fine-tuning set contains only human-reviewed `accepted` or `revised` records; report counts by status and business.
- Benchmark DuckDB ingest, lookup, cache and full run on suitable workloads and target hardware when available. Report resource use, partial coverage, reproducibility and pending evidence; do not assert numeric gates or model benefit before measurement.

## Out of Scope

- Phase 2 business rules, unit conversion semantics, relative time and lunar-calendar interpretation.
- Later-phase model selection, text-to-SQL, answer formatting, abstention calibration and implementation of the full answering pipeline.
- Model adoption or claiming completion of the deferred normalization and structural model comparisons.
- Training on public/private test answers, hard-coded answers, runtime downloads, and writes to `/data`.

## Further Notes

The canonical spec is approved and supplies detailed acceptance criteria. This handoff does not replace it. Work remains on the existing `tuan/preprocessing` branch under the local tracker policy. Implementation tickets should be independently verifiable slices with genuine blocking edges; do not treat resolved wayfinder decision tickets as implementation tickets. Follow the repository's required reading order and official-source precedence.

## Update 2026-11-14: model scope

Per [07 §10](../../docs/research/07_paper_research.md): the image ships **one** LLM and no separate normalization, structural or decision model. User story 21's "project normalization model fine-tuned" and the optional model assistance in the scope notes are out of scope for the 16/11 submission. Reference normalized questions remain a development-time deliverable for evaluation only.
