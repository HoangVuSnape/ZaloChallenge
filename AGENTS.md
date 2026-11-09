# AGENTS.md — instructions for AI agents

You are helping a team build a solution for **DataMate (Zalo AI Challenge 2026)**: an offline agent that answers Vietnamese questions over tabular business data.

## Read first, in this order

1. [`README.md`](README.md): task, answer formats, hard constraints, data facts.
2. [`docs/00_reviews/Evaluation.md`](docs/00_reviews/Evaluation.md): exact matching rules. Format errors score −1.
3. [`docs/00_reviews/Data.md`](docs/00_reviews/Data.md) and `data/raw/train/rulebook.md`: default business rules and answer formatting rules.
4. [`docs/00_reviews/Docker_guideline.md`](docs/00_reviews/Docker_guideline.md): before writing anything that touches `/data`, `/result`, logging, `predict.sh` or the Docker image.
5. [`docs/00_reviews/01_open_questions.md`](docs/00_reviews/01_open_questions.md): resolved ambiguities. Do not re-introduce assumptions marked wrong there.

Docs with `status: "official"` in their front matter are the organizers' texts (verbatim or transcribed). Treat them as the source of truth; if any team doc disagrees with them, the official doc wins.

## Non-negotiable rules for any code you write

- **Offline at inference.** No API calls, no model/package downloads at run time. All weights load from local paths inside the image.
- **≤ 15B parameters summed over every model used at inference.** Weights must be publicly released before 26 Oct 2026 with a permissive licence. Record name, source, revision, release date, licence and parameter count for each model.
- **Never** hard-code answers or branch on `id` / `business_id` values.
- **Never** train, tune prompts or fit thresholds on public-test or private-test answers. Train data (`answers.jsonl`) and self-generated data only.
- **Read the rulebook at run time** from `/data/rulebook.md`; it differs between splits.
- `/data` is read-only; write temp files to `/tmp`.
- **Write each answer to `/result/submission.jsonl` as soon as it is final** (append + flush), so a timeout keeps finished answers.
- **Write one log record per question** to `/result/logs/` with `id`, `answer`, `elapsed_ms`, raw untruncated `thinking` (or `null`), and the actual `code` + `output` when code was executed.
- **Determinism:** fixed seeds, greedy decoding, fixed batch settings; all defaults set inside `predict.sh` (run with no arguments).
- **Time budget:** ~500 questions in 6 h including model load. Measure seconds/question on the public test.
- **When unsure, abstain.** Wrong = −1, abstain = 0; answer only when P(correct) > 0.5. Use `unanswerable` only when the data truly lacks the needed information (rulebook §7).

## Local data paths

| Split | Path |
|---|---|
| Train (with answers) | `data/raw/train/` |
| Public test | `data/raw/public_test/` |

To score yourself, run on `data/raw/train/` and compare to `answers.jsonl` using the matching rules in `Evaluation.md` (string normalization: NFC → lowercase → non-alphanumerics to space → collapse whitespace; accept any `alias`).

## Documentation conventions

New docs follow [`docs/00_reviews/00_documentation_guidelines.md`](docs/00_reviews/00_documentation_guidelines.md): numbered snake_case files, YAML front matter with `author` / `model` / `role`, and an Agent Attribution callout. Never commit anything under `data/`.

## Code layout

- Inference code lives only in `src/datamate/<domain>/` (src layout; `uv sync` installs it editable). Tests for it live in `tests/`; run `python -m unittest discover -s tests -t .`.
- Dependency directions and ownership: [`docs/02_data_normalization/02_team_project_structure.md`](docs/02_data_normalization/02_team_project_structure.md). `tests/test_import_boundaries.py` enforces them, and fails for an undeclared package or any network/dev-only import.
- Mandatory submission items exist as an honest skeleton: `predict.sh`, `Dockerfile`, `.dockerignore`, `requirements.txt`, `training_code/`. Do not remove or rename them (`tests/test_submission_layout.py` enforces). `requirements.txt` is generated: after changing dependencies run `uv lock && uv export --no-dev --no-emit-project -o requirements.txt`. `predict.sh` takes no arguments and `src/` must never read the repo's `data/` or `answers.jsonl`.
- `scripts/` is development-only. Never import it from `src/`. Do not move or rename the flat Phase 0 files in `scripts/experiments/`; see `scripts/README.md`.
- Repo ↔ submission mapping: [`docs/adr/0001_repo_layout_follows_submission_contract.md`](docs/adr/0001_repo_layout_follows_submission_contract.md).
- Data layout: `data/raw/<split>/` is read-only official data; code writes only to `data/derived/` (regenerable) or `data/labels/` (human-reviewed). See README "Local data layout".

## Agent skills

### Issue tracker

Issues live as local markdown files under `.scratch/<effort>/` on the working branch (current map: `.scratch/phase1-preprocessing/map.md`). See `docs/agents/issue-tracker.md`.

### Triage labels

Default five-label vocabulary (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `CONTEXT.md` and `docs/adr/` at the repo root, created lazily. See `docs/agents/domain.md`.

### Diagrams (Archify)

Use the repo copy at `.agents/skills/archify/` (locked in `skills-lock.json`), never a global install. Run every command from the repo root with the repo script, e.g. `node .agents/skills/archify/bin/archify.mjs doctor`. Write each diagram to `.archify/<type>-<slug>-<YYYYMMDD-HHMMSS>/` and set `meta.output` in `candidate.json` as a path relative to the repo root. Commit only `candidate.json` and the HTML; the `*.delivery.json`, `*.finalize*.json` and `*.browser-check.json` receipts hold absolute local paths and are git-ignored. `check` validates a committed HTML without them; `--require-provenance` needs a fresh `deliver` run first.
