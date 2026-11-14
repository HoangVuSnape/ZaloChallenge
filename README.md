# DataMate — Zalo AI Challenge 2026

Build an offline AI agent that answers everyday Vietnamese questions over a small business's raw tabular data (CSV / XLSX / SQLite) and returns a typed answer, says `unanswerable`, or abstains.

Official page: https://challenge.zalo.ai/portal/datamate

## Task in one screen

**Input per question** (`/data/questions.jsonl`):

```json
{"id": "q_06de33fa21cc", "business_id": "biz_118", "question": "sp bán dc nhiều nhất tuần rồi là gì", "as_of_date": "2026-03-04"}
```

The agent reads `/data/data/<business_id>/` (data files + `README.md`), the split's `/data/rulebook.md`, and `/data/calendar.csv`. `as_of_date` is "today" for relative time expressions.

**Output per question** (`/result/submission.jsonl`, one line each):

```json
{"id": "q_06de33fa21cc", "type": "string", "answer": "Xi măng Hà Tiên PCB40 bao 50kg"}
```

| type | format | example |
|---|---|---|
| `number` | JSON number, no units/separators; money = integer VND, else rounded to 2 dp | `48250000` |
| `percent` | JSON number **in percent**, 2 dp, negative for decrease | `-12.45` (not `-0.1245`) |
| `string` | name exactly as in the data (or its item code) | `"Sting dâu 330ml"` |
| `date` | `"YYYY-MM-DD"`, or `"YYYY-MM"` for month questions | `"2026-08-15"` |
| `boolean` | `true` / `false` | `true` |
| `list` | ordered JSON array (single item still an array) | `["Cà phê sữa", "Bạc xỉu"]` |
| `table` | `{"columns": [...], "rows": [[...]]}`; first column = entity name | `{"columns": ["khach_hang","so_tien_no"], "rows": [["Chị Lan", 3200000]]}` |
| `unanswerable` | data cannot support the question; `reason` optional | `{"type": "unanswerable"}` |
| `abstain` | agent declines | `{"type": "abstain"}` |

**Score — Penalized Accuracy:** correct +1, abstain 0, wrong −1, averaged over all questions. Answer only when P(correct) > 0.5. A wrong format is a wrong answer.

## Hard constraints

| Constraint | Value |
|---|---|
| Models | Any public weights released **before 26 Oct 2026** under a licence permitting use; fine-tuning and quantization allowed |
| Parameter budget | **≤ 15B total across all inference models** (LLM + embedding + reranker + classifier, even if never loaded together; all MoE params count) |
| Runtime | Fully offline, network disabled; no external APIs |
| Hardware | 2 × RTX 5090 (32 GB each), 512 GB RAM; CUDA ≥ 12.8 (Blackwell, compute capability 12.0) |
| Time | **6 h for ~500 private-test questions, including model loading** (≈ 40 s/question) |
| Docker image | Any base image that runs on RTX 5090; ≤ 100 GB uncompressed; entry point `bash /code/predict.sh` with no args |
| I/O | `/data` read-only; write `/result/submission.jsonl` incrementally + one log record per question in `/result/logs/` |
| Logs | `id`, `answer`, `elapsed_ms`, raw `thinking` (untruncated, or `null`), plus `code` / `output` when code ran |
| Reproducibility | \|PA(uploaded) − PA(re-run)\| ≤ 0.03 → fix seeds, greedy decoding |
| Forbidden | Hard-coded answers; logic keyed on question/business IDs; training on public/private test data; human in the loop |

## Data facts (checked on the downloaded data)

| Split | Businesses | Questions | Answers |
|---|---|---|---|
| Train (`data/raw/train/`) | 30 (`biz_*`) | 3,000 | `answers.jsonl` (with `alias` list; unanswerable → `"answer": null`) |
| Public test (`data/raw/public_test/`) | 14 (`dev_*`) | 1,000 | hidden (leaderboard) |
| Private test | 10–20 | ~500 | hidden; **includes business types not in train/public** |

- Train answer-type mix: number 1884, percent 578, list 193, date 145, string 88, unanswerable 70, boolean 23, table 19.
- Files (train + public test): 176 `.xlsx`, 30 `.csv`, 2 `.sqlite`; names and headers are Vietnamese (e.g. `DonHang_ChiTiet.xlsx`, `SoBanHang.xlsx`, `TonKho.xlsx`). 150 of the xlsx files have one sheet; 26 have 2–20 sheets, often one per month (`T01_2025`, `04.2025`, `Thang 02 2026`), so a period can be split across sheets. 7 xlsx files start with a title row above the header. 12–30 months per business, up to ~300k rows.
- Per-business `README.md` quality varies from a full data dictionary to almost nothing.
- **`rulebook.md` differs per split** (public test adds rules absent from train). Always parse `/data/rulebook.md` at run time; never bake in the training copy.
- Questions are colloquial; about 26% have no Vietnamese diacritics at all (train and public test alike), and many use abbreviations or typos (`sp`, `dc`, `ko`, `bao nhiu`).

## Repository map

| Path | Contents |
|---|---|
| [`AGENTS.md`](AGENTS.md) | Instructions for AI coding agents working in this repo |
| [`docs/00_reviews/Desc.md`](docs/00_reviews/Desc.md) | Official task description |
| [`docs/00_reviews/Evaluation.md`](docs/00_reviews/Evaluation.md) | Official scoring: matching rules per type, ranking ties, PA formula |
| [`docs/00_reviews/Data.md`](docs/00_reviews/Data.md) | Official data description: package layout, splits, default rules, submission examples |
| [`docs/00_reviews/Rule_submission.md`](docs/00_reviews/Rule_submission.md) | Official technical rules (models, offline, compute, reproducibility) |
| [`docs/00_reviews/Docker_guideline.md`](docs/00_reviews/Docker_guideline.md) | Official Docker guide: image contents, logs, `predict.sh`, scoring command |
| [`docs/00_reviews/01_open_questions.md`](docs/00_reviews/01_open_questions.md) | Ambiguities and their resolutions |
| [`docs/06_research/00_datamate_model_scan_brief.md`](docs/06_research/00_datamate_model_scan_brief.md) | Brief cho agent khảo sát model phù hợp với DataMate |
| [`docs/00_reviews/00_documentation_guidelines.md`](docs/00_reviews/00_documentation_guidelines.md) | How to write docs in this repo |
| `docs/00_reviews/assets/` | Original official PDFs and images |
| `data/` | Competition data (git-ignored, see below) |
| `notebooks/` | Exploration only; logic that inference needs moves to `src/datamate/` |
| [`src/datamate/`](src/datamate/) | Inference code shipped in the image (src layout; currently `contracts/` and the `__main__.py` entry point) |
| `tests/` | Tests for `src/datamate/`, including package import-boundary rules |
| `models/` | Model weights (git-ignored; packaged into the image) and the tracked `manifest.toml` listing candidate models and the one-line selection switch, see [ADR 0002](docs/adr/0002_model_registry_and_selection.md) |
| [`predict.sh`](predict.sh), [`Dockerfile`](Dockerfile), [`.dockerignore`](.dockerignore), [`requirements.txt`](requirements.txt) | Mandatory submission items; see "Submission" below |
| [`training_code/`](training_code/README.md) | Mandatory training and data-generation evidence shipped in the image (skeleton until packaging) |
| [`docs/adr/`](docs/adr/) | Architecture decisions, including how this repo maps to the submission `/code/` layout |
| [`docs/diagrams/`](docs/diagrams/) | Diagrams the team chooses to share (empty for now) |
| [`scripts/README.md`](scripts/README.md) | Dev-only tools and the rule that frozen Phase 0 experiments are not moved |
| [`docs/02_data_normalization/02_team_project_structure.md`](docs/02_data_normalization/02_team_project_structure.md) | Team layout, question/business-data boundaries and integration contract |
| [`docs/02_data_normalization/03_gold_cleaning_readme.md`](docs/02_data_normalization/03_gold_cleaning_readme.md) | Cài dependency, chạy test và sinh dữ liệu gold/audit |
| [`scripts/experiments/question_preprocessing/`](scripts/experiments/question_preprocessing/) | Development-only reference-question generation; not inference |
| `scripts/experiments/` | Train-only prototypes and experiments, including source-reading experiments |

## Team workflows

Question preprocessing and business-data/DuckDB preparation are separate work streams. See the [team project structure](docs/02_data_normalization/02_team_project_structure.md) for ownership, runtime package layout, dependency rules and the evidence/coverage handoff, and [ADR 0001](docs/adr/0001_repo_layout_follows_submission_contract.md) for how the repository maps to the organizers' `/code/` submission layout. The [reference-generation guide](docs/04_experiments/09_phase_1_reference_generation.md) describes the existing online development tool.

Setup and checks: `uv sync`, then `uv run basedpyright --level error` (types, `src` and `tests`), `python -m unittest discover -s tests -t .` (runtime package, import rules, submission layout) and `python -m unittest discover -s scripts/experiments/tests` (experiment tools; one test needs `data/raw/train/`). CI (`.github/workflows/ci.yml`) runs everything except the experiment tests. After changing dependencies: `uv lock && uv export --no-dev --no-emit-project -o requirements.txt`.

Only `src/datamate/contracts/` exists so far; the source readers, DuckDB ingestion and question normalizer are **not yet implemented**, and existing scripts are experiments, not a submission pipeline. New inference code must run offline and preserve access to the original business data.

## Submission

This file is copied to `/code/README.md` in the image. The organizers require the sections below (Docker guideline §8); each is filled in as the solution is built, and an unfilled section says so.

The mandatory items exist: [`predict.sh`](predict.sh), [`requirements.txt`](requirements.txt) (generated, do not edit: `uv export --no-dev --no-emit-project -o requirements.txt`), [`Dockerfile`](Dockerfile), [`.dockerignore`](.dockerignore), `src/`, `models/` and [`training_code/`](training_code/README.md). `python -m datamate` and `training_code/train.sh` currently exit with an error because the pipeline is not implemented, so a build cannot be mistaken for a working solution. `tests/test_submission_layout.py` fails if any mandatory item is removed.

### Approach

Pending: how data is read, how code is generated and executed, and how answers are chosen.

### Models

No model is selected yet. Declare every model used at inference here (name, public source, fixed revision, original release date, licence, parameter count) from `models/manifest.toml` ([ADR 0002](docs/adr/0002_model_registry_and_selection.md)). Total across all models ≤ 15B.

| Name | Source | Revision | Release date | Licence | Parameters |
|---|---|---|---|---|---|

### Data

Pending: sources and versions, generation and preprocessing method, train and validation sample counts. See `training_code/data_manifest.json`.

### Build and run

```bash
docker build --platform linux/amd64 -t zaic2026_datamate_<team_name>:final .
docker run --rm --gpus '"device=0,1"' --network none --shm-size=16g --entrypoint bash \
  -v /path/to/split:/data:ro -v /path/to/output:/result \
  zaic2026_datamate_<team_name>:final /code/predict.sh
```

## Getting the data

Data is git-ignored and must never be committed. Download and extract:

```bash
mkdir -p data/datazip data/raw
curl -L -o data/datazip/train.zip       https://dl-challenge.zalo.ai/2026/datamate_dkewxftdzo/train.zip
curl -L -o data/datazip/public_test.zip https://dl-challenge.zalo.ai/2026/datamate_dkewxftdzo/public_test.zip
unzip -q data/datazip/train.zip       -d data/raw     # -> data/raw/train/
unzip -q data/datazip/public_test.zip -d data/raw     # -> data/raw/public_test/
```

### Local data layout

```text
data/                        git-ignored; only .gitkeep is tracked
  datazip/                   downloaded archives
  raw/<split>/               official data, read-only: one split directory has the same shape as the container's /data
                             (questions.jsonl, rulebook.md, calendar.csv, data/<business_id>/…)
  derived/<artifact>/<run>/  anything generated by code from raw; safe to delete and regenerate
  labels/<artifact>/         human-reviewed labels; irreplaceable, back up (create on first review)
  derived/runs/<split>/<run-id>/   a run's /result (submission.jsonl, logs/): upload or score from here
```

Rules: never write under `data/raw/`; tools write only to `data/derived/` (the reference generator enforces this) or `data/labels/`. Splits (for example a business-held-out set) are manifests of IDs, not copies of data. Resources that ship in the image (dictionaries, weights) belong in `src/datamate/resources/` or `models/`, not here.

**What ships and what does not.** The image never contains `data/`: the organizers mount the test split at `/data:ro`, so inference reads only `/data` and never the repo's `data/` or `answers.jsonl` (enforced by `tests/test_import_boundaries.py`). Training data actually used, with prompts and API responses and a `data_manifest.json`, is exported to `training_code/data/` at packaging; anything inference needs at run time ships under `src/datamate/resources/`. Details: [ADR 0001](docs/adr/0001_repo_layout_follows_submission_contract.md).

**Running on a split locally** (the organizers' scoring command, with a split as `/data`):

```bash
docker run --rm --gpus '"device=0,1"' --network none --shm-size=16g --entrypoint bash \
  -v "$PWD/data/raw/public_test":/data:ro \
  -v "$PWD/data/derived/runs/public_test/<run-id>":/result \
  zaic2026_datamate_<team_name>:final /code/predict.sh
```

Train runs score against `data/raw/train/answers.jsonl` with a script in `scripts/`; public-test results are uploaded for the leaderboard; private-test data appears only after the solution is frozen (it is released on 20 Nov, after the 16 Nov image deadline) and is placed at `data/raw/private_test/`. Never use run outputs on public or private test to train or tune (Rule 6).

## Local environment

Python 3.12, managed with `uv` (`uv sync`). Dependencies in `pyproject.toml`: duckdb, polars, pandas, pyarrow, openpyxl, python-calamine, fastexcel; dev group: jupyterlab, ipykernel.
