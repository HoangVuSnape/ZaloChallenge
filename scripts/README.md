# scripts/

Development-only tools. Nothing here is packaged for inference, and `src/datamate/` must never import from `scripts/` (enforced by `tests/test_import_boundaries.py`).

| Path | Status | Rule |
|---|---|---|
| `profile_*.py` | Stable | Read-only data profilers. Run from the repo root. |
| `experiments/answer_path/` | Active | Answer-path dev tools: frozen splits, train evaluation, hosted-model client, labelling. See its [README](experiments/answer_path/README.md). |
| `experiments/question_preprocessing/` | Active | Question-preprocessing dev tools (`normalize_questions.py`, `review_normalized_questions.py`, `models_normalizer.json`, `system_prompt.txt`). |
| `experiments/*.py`, `experiments/archive/` | **Frozen record** | Phase 0 pilots. Docs under `docs/04_experiments/` cite these files by path, and `run_normalization_qa.py` lists some of them by file name for provenance. Do not move, rename or "tidy" them; fix a bug in place or add a new tool instead. |
| `experiments/tests/` | Active | Tests for any tool under `scripts/`. Tests of frozen tools stay as they are. |

## Adding a new tool

1. Pick the topic folder that matches the owning team or purpose: `experiments/question_preprocessing/`, `experiments/business_data/` or `experiments/model_comparison/` (compare candidate models; see [ADR 0002](../docs/adr/0002_model_registry_and_selection.md)). Create it with its first tool. Do not add new files to the flat `experiments/` root.
2. Run as a module from the repo root: `python -m scripts.experiments.<topic>.<tool>`. Resolve data paths from `ROOT = Path(__file__).resolve().parents[N]`, never from the working directory.
3. Keep competition data, outputs and logs under git-ignored `data/`. Never commit keys or `.env`.
4. Logic that inference needs belongs in `src/datamate/`, written for offline use and tested there. A script may call into `datamate`; the reverse is forbidden.
5. When a tool generates training data through a hosted API, keep its prompts and raw responses so they can be packaged under `training_code/data_generation/` (see [ADR 0001](../docs/adr/0001_repo_layout_follows_submission_contract.md)).
6. Read official data only from `data/raw/<split>/` and write only to `data/derived/<artifact>/<run>/` (regenerable) or `data/labels/<artifact>/` (human-reviewed). See the README "Local data layout".

Tests for a tool live in `scripts/experiments/tests/` (module path `scripts.experiments.tests.test_<name>`). Run all experiment tests from the repo root with `python -m unittest discover -s scripts/experiments/tests`.
