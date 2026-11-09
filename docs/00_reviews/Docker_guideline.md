---
id: "Docker_guideline"
title: "Docker submission guide — DataMate (text version)"
category: "reviews"
status: "official"
last_updated: "2026-11-07"
author: "Claude Code"
model: "Claude Opus 5.5"
role: "Transcriber"
source_ref: "https://dl-challenge.zalo.ai/2026/datamate_dkewxftdzo/zac2026_DataMate_docker_guideline_final.pdf (local: assets/zac2026_DataMate_docker_guideline_final.pdf)"
tags:
  - official
  - docker
  - deployment
---

# Docker submission guide (implementation-relevant content)

Text version of the official 10-page PDF. Screenshots and upload logistics are omitted; see the PDF for those.

## 1. What the image must contain

| Item | Notes |
|---|---|
| Inference code | Code and dependencies to read `/data` and write `/result`, fully offline. |
| Training code | Training/fine-tuning source, configs, dependencies, logs and run instructions (§8). |
| Training data pipeline | Generation/preprocessing code, training/validation data, logs, verification checkpoints and a manifest of local paths and checksums (§8). |
| Model weights | All weights, tokenizers and configs needed for inference, including both base model and adapter when used. |
| `predict.sh` | Entry point: `/data` → `/result/submission.jsonl` and `/result/logs/`. |
| `README.md` | Approach, model declarations, and run instructions (§8). |

Only open-source **training-only** base checkpoints may be referenced by public link instead of packaged. Everything needed for inference stays inside the image.

## 2. Test machine and hard limits

| Item | Value |
|---|---|
| GPU | 2 × NVIDIA RTX 5090, 32 GB VRAM each (64 GB total), Blackwell, compute capability 12.0 |
| RAM | 512 GB |
| CUDA | ≥ 12.8, with a PyTorch/vLLM build that supports Blackwell |
| Base image | **Your choice.** Organizers recommend `vllm/vllm-openai:v0.10.1.1` (tested with PyTorch 2.7.1+cu128, vLLM 0.10.1.1); any alternative must support RTX 5090 / compute capability 12.0 |
| Network | Disabled during inference: no APIs, no downloads |
| `/data` | Read-only. Write temporary files elsewhere, e.g. `/tmp` |
| Time limit | 6 hours for the complete private test set (~500 questions), **including model loading** |
| Models | All inference models combined ≤ 15B parameters (every MoE parameter counts, even if loaded separately; includes LLM, embedding, reranker, classifier). Weights publicly released before 26 Oct 2026 under a licence permitting use. Quantization allowed |
| Max image size | 100 GB for the uncompressed `docker save` .tar, all layers included |

## 3. Input and output

### 3.1 `/data`

```text
/data/
├── data/<business_id>/
│   ├── *.csv | *.xlsx | *.sqlite
│   └── README.md
├── rulebook.md              # split-specific rules and vocabulary
├── calendar.csv             # shared solar–lunar calendar
└── questions.jsonl          # id, business_id, question, as_of_date
```

### 3.2 `/result/submission.jsonl`

One JSON object per line: `id`, `type` and `answer` for value types (`number`, `percent`, `string`, `date`, `boolean`, `list`, `table`). `unanswerable` may include `reason`; `abstain` needs no answer. Missing questions count as abstain.

**Write each answer immediately.** If the run stops early or exceeds 6 hours, only saved answers are scored; the rest count as abstain.

### 3.3 `/result/logs/` (required)

One log record per question, any file format. Required fields:

- `id`: question ID.
- `answer`: final answer.
- `elapsed_ms`: non-negative integer wall-clock ms from question start to final answer, including data reads, reasoning and code execution. With batching, measure from when the question enters its batch. Shared model loading is not included here but counts toward the 6 hours.
- `thinking`: the model's reasoning for this question, **as generated** (e.g. text inside `<think>…</think>` or vLLM's `reasoning_content`). Do not summarize or truncate. If several model calls were made, a list of strings in call order. `null` if no reasoning was generated.

For questions solved by code, also:

- `code`: the actual generated code that was executed. For predefined Python, the source file/function and actual inputs. Generated code may call packaged helpers; log the actual call.
- `output`: the computed return value or execution output.

If no code is executed, `code`/`output` may be omitted or `null`. Logs must reflect the actual computation.

Example 1 — model-generated code calling a packaged helper (one line per record in the real file):

```json
{
  "id": "q_01234",
  "answer": {"type": "number", "answer": 48250000},
  "elapsed_ms": 8421,
  "thinking": "The question asks for biz_017 revenue month-to-date as of 2026-08-27, so the range is 2026-08-01 to 2026-08-27. sales.csv has date and amount columns; call compute_revenue over that range.",
  "code": "from src.metrics import compute_revenue\nresult = compute_revenue('/data/data/biz_017', start='2026-08-01', end='2026-08-27')",
  "output": 48250000
}
```

Example 2 — calling a packaged function directly:

```json
{
  "id": "q_0123",
  "answer": {"type": "number", "answer": 48250000},
  "elapsed_ms": 125,
  "thinking": null,
  "code": "src/metrics.py::compute_revenue",
  "inputs": {"data_dir": "/data/data/biz_017", "start": "2026-08-01", "end": "2026-08-27"},
  "output": 48250000
}
```

Referenced source files/functions must be inside the image.

## 4. Folder layout in the image

`/code/predict.sh` and the §3 input/output paths are fixed. Document any other locations in `/code/README.md`.

```text
/code/
├── predict.sh                     # entry point
├── README.md
├── requirements.txt
├── src/                           # inference code
├── models/                        # model weights
└── training_code/
    ├── README.md
    ├── requirements.txt           # pinned training dependencies
    ├── train.sh                   # training entry point, if trained
    ├── configs/                   # training and generation settings
    ├── src/                       # training source code, if trained
    ├── data_generation/           # generation and preprocessing scripts
    ├── data/                      # train/validation data
    ├── logs/                      # training logs
    ├── checkpoints/               # verification checkpoints, if needed
    └── data_manifest.json         # local paths, SHA-256; base model public URLs
```

For inference, include both base model and adapter, or a merged checkpoint.

## 5. `predict.sh` rules

1. Run as `bash /code/predict.sh` with **no arguments**.
2. Read `/data`; write `submission.jsonl` and per-question logs under `/result`. Create missing output directories.
3. Fix defaults for model, seed, temperature, batch size and all other settings inside the image. The organizers will not modify them.
4. No manual intervention, hard-coded answers, or logic keyed on question/business IDs.
5. Agents may generate and execute code inside the container (optional).

## 6. Reproducibility

Required: |PA(uploaded) − PA(re-run)| ≤ 0.03. Use fixed seeds or greedy decoding. Above 0.03 the organizers review the logs; if unexplained, the entry is disqualified.

GPU batching may change outputs between runs even with greedy decoding. Before submitting, run the image twice on the same input and compare the two `submission.jsonl` files, or compute PA on the training set (it has `answers.jsonl`).

## 7. Run time

- Whole private test within 6 wall-clock hours, including loading and initialization. Budget: model loading + (average seconds per question × 500).
- Reference only: Qwen3-14B initialization took ~2 minutes (128,155 ms) including compilation and CUDA graphs.
- At the time limit the container is stopped; unsaved answers count as abstain.
- Tie-break: lower total inference time in the organizers' re-run.

## 8. README and training code

`/code/README.md` must include:

- **Approach:** reading data, generating/executing code, choosing answers.
- **Models:** name, public source, fixed revision, original release date, licence, parameter count.
- **Data:** sources/versions, generation/preprocessing method, train/validation sample counts.
- Never train on public/private test data or collect test answers (Rule 6).

`/code/training_code/` must support verification and reproduction:

- **Code/environment:** training and data-generation/preprocessing source, configs, prompts/templates, pinned dependencies and seeds.
- **Data/evidence:** all train/validation data, logs, run configs and verification checkpoints inside the image. Save prompts/responses for API-generated or non-reproducible data.
- **README:** exact preparation/training/export commands, hardware, runtime, generator model/settings, final checkpoint/adapter, any nondeterministic steps.
- **`data_manifest.json`:** local paths, sources/versions, file sizes, SHA-256 checksums, dataset counts/splits.
- For omitted training-only base checkpoints: public URLs, fixed revisions, licences, required files, SHA-256.
- State explicitly if no training or data generation was performed.

## 9. Build notes (from the organizers' tested sample)

- Build for `linux/amd64`. `.dockerignore` must not exclude training data.
- Reset `ENTRYPOINT []` if your base image has one (the vLLM image starts a server by default).
- Set `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`; load models from local paths.
- Two-GPU issues seen with the recommended vLLM image: init hang fixed by `nvidia-nccl-cu12==2.27.7`; the GPU pair lacked P2P, so `NCCL_P2P_DISABLE=1`.
- Image tag: `zaic2026_datamate_<team_name>:final` (lowercase team name).

Reference Dockerfile (for the recommended base image):

```dockerfile
FROM vllm/vllm-openai:v0.10.1.1
ENTRYPOINT []
ENV HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
    PIP_NO_CACHE_DIR=1 NCCL_P2P_DISABLE=1
WORKDIR /code
COPY requirements.txt /code/requirements.txt
RUN pip install --no-cache-dir -r /code/requirements.txt
RUN pip install --no-cache-dir --no-deps nvidia-nccl-cu12==2.27.7
COPY models/ /code/models/
COPY training_code/ /code/training_code/
COPY predict.sh README.md /code/
COPY src/ /code/src/
RUN chmod +x /code/predict.sh
CMD ["bash", "/code/predict.sh"]
```

## 10. Scoring command (test with exactly this)

```bash
docker run --rm --gpus '"device=0,1"' --network none --shm-size=16g \
  --entrypoint bash \
  -v /path/to/public_test:/data:ro \
  -v /path/to/output:/result \
  zaic2026_datamate_<team_name>:final /code/predict.sh
```

No privileged mode, Docker socket, host credentials or host services. The default 64 MiB `/dev/shm` breaks NCCL; the organizers use `--shm-size=16g`.

Pre-submit checks:

- Runs to the end with no errors and no network.
- `submission.jsonl` covers every question in the published format.
- Every question has a log record with `id`, `answer`, `elapsed_ms`, `thinking`.
- Estimated private-test time fits in 6 hours.
- Two runs agree, or their training-set PA differs by ≤ 0.03.
- One `linux/amd64` image, uncompressed .tar ≤ 100 GB.

---

> [!INFO] **Agent Attribution**
> Transcribed from the official PDF by **Claude Code (Claude Opus 5.5)** on 2026-11-07.
