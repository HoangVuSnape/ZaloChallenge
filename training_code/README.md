# training_code/

Verification and reproduction material required by the organizers (Docker guideline §4 and §8). This directory ships in the image at `/code/training_code/`.

**Status: no training and no data generation has been packaged yet.** Nothing below is claimed until the corresponding file exists. Replace each "Pending" entry with the real content, or state explicitly that the step was not performed.

| Item | Location | Status |
|---|---|---|
| Training entry point | `train.sh` | Pending (exits with an error until implemented) |
| Training source | `src/` | Pending |
| Training and generation settings | `configs/` | Pending |
| Generation and preprocessing scripts, prompts and templates | `data_generation/` | Pending |
| Training and validation data used | `data/` | Pending |
| Training logs and API responses | `logs/` | Pending |
| Verification checkpoints, if needed | `checkpoints/` | Pending |
| Local paths, sizes, SHA-256, base-model URLs | `data_manifest.json` | Empty (no datasets or base models recorded) |
| Pinned training dependencies | `requirements.txt` | Empty |

## What must be written here before submission

- **Exact commands** to prepare data, train and export, with hardware, run time, the generator model and settings, the final checkpoint or adapter, and every nondeterministic step.
- **Data and evidence:** all training and validation data actually used, run configs, logs, and the prompts and responses of any API-generated or non-reproducible data.
- **`data_manifest.json`:** for each dataset the local path, source and version, file size, SHA-256, counts and split; for each omitted training-only base checkpoint its public URL, fixed revision, licence, required files and SHA-256.
- Never train on public or private test data, or collect test answers (Rule 6).

## Development tools that may feed this directory

`scripts/experiments/question_preprocessing/reference_questions.py` is a development-time generator that calls a hosted API. Its output is `unreviewed` and stays in the git-ignored `data/derived/`. If any of it is used for training, the script, its prompts, the raw responses and the reviewed records are exported here at packaging time. Do not commit competition-derived data: `data/`, `logs/` and `checkpoints/` here are git-ignored (only their `.gitkeep` is tracked).
