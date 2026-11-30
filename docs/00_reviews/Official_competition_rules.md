---
id: "Official_competition_rules"
title: "Thể lệ và tài liệu chính thức BTC — DataMate"
category: "reviews"
status: "official"
last_updated: "2026-11-14"
author: "Claude Code"
model: "Claude Haiku 5.5"
role: "Transcriber"
source_ref: "https://challenge.zalo.ai/portal/datamate → Overview: Description, Data, Evaluation, Rule, Submission Guidance (site versions 2026-11-04/05); Docker guide PDF (2026-11-07)"
tags:
  - official
  - rules
  - description
  - data
  - evaluation
  - submission
  - docker
---

# Thể lệ và tài liệu chính thức BTC — DataMate

Tài liệu này gộp toàn bộ tab chính thức của BTC (Description, Data, Evaluation, Rule, Submission Guidance, Docker guide) vào một file. Các mục 1–6 theo đúng thứ tự tab trên trang cuộc thi.

Mục lục: [1. Mô tả đề bài](#1-mô-tả-đề-bài-description) · [2. Dữ liệu](#2-dữ-liệu-data) · [3. Đánh giá](#3-đánh-giá-evaluation) · [4. Thể lệ thi đấu](#4-thể-lệ-thi-đấu-rule) · [5. Nộp bài](#5-nộp-bài-submission-guidance) · [6. Hướng dẫn Docker](#6-hướng-dẫn-docker-text-version)

## 1. Mô tả đề bài (Description)

Spreadsheets and simple databases are the most widely used data systems in the world. A shop owner keeps sales and inventory in Excel; a teacher keeps grades and attendance; a clinic keeps patient visits and medicine batches; an HR officer keeps timesheets; a cooperative keeps yields and input costs; a commune office keeps household statistics; a journalist downloads open data from the General Statistics Office; an employee of a large company wants a number from the data warehouse without waiting for the data team. All of them have the data. Almost none of them can write a query. What they want is to ask in plain Vietnamese — “Tháng này bán chạy nhất mặt hàng gì?”, “Tuần rồi bán được bao nhiêu ly trà sữa?”, “Còn ai nợ tiền chưa trả?”, “Thuốc nào sắp hết hạn trong kho?” — and get a correct answer.

**DataMate** challenges you to build an AI agent that answers natural-language Vietnamese questions directly on structured data (CSV, Excel, SQLite): given the raw files and a question, the agent returns a correct answer — or **declines to answer** when the data cannot support the question. The competition data is anchored in the world of Vietnamese small businesses — the largest group of spreadsheet users in the country and the one with the richest, messiest real-world data — but the capability you build is general: natural-language question answering over tabular data.

**Input:**

 • **A data package** for one business: one or more files (.csv, .xlsx, .sqlite) plus a short README.md describing the business.

 • **A question** in everyday Vietnamese.

 • **An as-of date**: the “today” against which relative time expressions (“tháng này”, “tuần rồi”, “cùng kỳ năm ngoái”) are resolved.

 • **A rulebook** and a **solar–lunar calendar**, shared by every business of the split (see the Data section)).

**Output:**

 • A **final answer** of one of the types in the Evaluation section: a value (number, percent, string, date, boolean, list, table), unanswerable when the data cannot support the question, or abstain when the agent chooses not to answer.

**An example**:

Input — one line of questions.jsonl:

> {"id": "q_06de33fa21cc", "business_id": "biz_118", "question": "sp bán dc nhiều nhất tuần rồi là gì", "as_of_date": "2026-03-04"}

Output — one line of submission.jsonl:

> {"id": "q_06de33fa21cc", "type": "string", "answer": "Xi măng Hà Tiên PCB40 bao 50kg"}

## 2. Dữ liệu (Data)


### Business types

The data covers a wide range of Vietnamese small businesses: grocery stores, coffee and bubble-tea shops, restaurants, pharmacies, building-material stores, motorbike repair shops, mother-and-baby stores, and more. **The private test includes business types that do not appear in the training or public test data.**

Each business covers **12–30 months** of activity with seasonality (Tết, Mid-Autumn, public holidays, paydays, weekends) and ranges from **a few hundred to about 300,000 rows**.

### Package structure

```text
<split>/
├── data/<business_id>/
│   ├── *.csv | *.xlsx | *.sqlite   # one or more data files
│   └── README.md                   # business description and notes
├── rulebook.md                     # default rules and vocabulary
├── calendar.csv                    # solar–lunar calendar (Tết)
├── questions.jsonl                 # one question per line
└── answers.jsonl                   # training only
```

Sample record in `questions.jsonl`:

```json
{"id": "q_01234", "business_id": "biz_017", "question": "thang nay hang nao ban cham nhat, ton nhieu ma ban ko dc", "as_of_date": "2026-08-27"}
```

Training businesses also come with `answers.jsonl`, which contains the reference answer for every training question, linked by `"id"`. Each line follows the submission format, plus an **`"alias"`** field listing other accepted forms of a name answer (alternative spellings found in the data and the item code). **Unanswerable questions have `"answer": null`.** Submissions do not need to include the `"alias"` field.

Sample record in `answers.jsonl` (the reference answer of the example question in the Description section):

```json
{"id": "q_06de33fa21cc", "type": "string", "answer": "Xi măng Hà Tiên PCB40 bao 50kg", "alias": ["SP0001"]}
```

The quality of `README.md` varies: some businesses come with a full data dictionary, others with a few informal notes, some with almost nothing.

### Splits

| Split | Businesses | Questions | Reference answers |
|---|---|---|---|
| Training | 30 | ~3,000 | Yes |
| Public test | 10–20 | ~1,000 | Hidden; scored on the public leaderboard |
| Private test | 10–20 | ~500 | Hidden; released at the private test phase; includes new business types |

### Business rules (default interpretations)

Each split ships its own rulebook (`rulebook.md`), which fixes the default meaning of common terms whenever the question does not say otherwise. **The rulebook may differ between splits, so your agent must read and apply the rulebook of the split it is answering, not a copy of the training rulebook.** Typical rules:

- revenue = sum of line amounts after line-level discounts (order-level vouchers are not deducted), excluding VAT and delivery fees, excluding cancelled orders and orders with any returned item;
- “bán chạy” = by quantity;
- a week runs Monday–Sunday;
- “tháng này” = the month containing the as-of date, up to and including that date;
- default cost = weighted-average purchase cost by lot;
- the Tết window = 23 tháng Chạp to mùng 10 (lunar calendar).

### Submission format

**Submission file.** In both rounds you upload a `submission.jsonl` file, one JSON object per line:

```json
{"id": "q_01234", "type": "string", "answer": "Sting dâu 330ml"}
{"id": "q_01235", "type": "number", "answer": 48250000}
{"id": "q_01236", "type": "percent", "answer": -12.45}
{"id": "q_01237", "type": "date", "answer": "2026-08-15"}
{"id": "q_01238", "type": "boolean", "answer": true}
{"id": "q_01239", "type": "list", "answer": ["Cà phê sữa", "Bạc xỉu", "Trà đào"]}
{"id": "q_01240", "type": "table", "answer": {"columns": ["khach_hang", "so_tien_no"], "rows": [["Chị Lan", 3200000], ["Anh Tú", 1500000]]}}
{"id": "q_01241", "type": "unanswerable", "reason": "Dữ liệu không có giá vốn nên không tính được lợi nhuận"}
{"id": "q_01242", "type": "abstain"}
```

Questions missing from the file are scored as abstain. The `reason` field is optional.

**Docker image.** The image must contain the source code (training and inference), the model weights and a `predict.sh` that reads the test set from `/data` and writes `/result/submission.jsonl`, together with a README. It should also write a per-question log to `/result/logs/`, in any format, containing at least the question id, the final answer and the elapsed time — plus anything else that shows how the answer was reached (e.g. generated code, execution output). The organizers use these logs to resolve differences between your uploaded result and their re-run (Rule 8). Full requirements: mục 6 bên dưới.

### Downloads

- Train: https://dl-challenge.zalo.ai/2026/datamate_dkewxftdzo/train.zip
- Public test: https://dl-challenge.zalo.ai/2026/datamate_dkewxftdzo/public_test.zip

Local copies: `data/datazip/` (git-ignored). Never commit competition data.

## 3. Đánh giá (Evaluation)

**Per-question scoring**

Each answer is scored **correct**, **wrong** or **abstain**. An answer of type abstain (or a missing answer) is an abstain. Any other answer is correct only if its type equals the reference type **and** its value matches the reference as follows; otherwise it is wrong. No partial credit.

| Type | Answer content | Example | Matching rule |
|---|---|---|---|
| `number` | A numeric value (VND amounts, counts, quantities) | `48250000` | Exact match. Reference values are integers (VND amounts, counts, quantities) or rounded to 2 decimals. |
| `percent` | A percentage value, in percent | `-12.45` | Exact match after rounding to 2 decimal places; the sign must be correct. |
| `string` | A name (product, customer, branch, weekday, …) | `"Sting dâu 330ml"` | Both the answer and each accepted form of the reference are normalized, then compared for exact equality. Normalization: (1) Unicode NFC; (2) lowercase; (3) every character that is not a letter, a digit or whitespace is replaced by a space; (4) leading/trailing whitespace removed and runs of whitespace collapsed to one space. Diacritics are not removed. Each reference lists its accepted forms: every spelling of the name that occurs in that business's data, plus its code — after normalization, e.g. `sting dâu 330ml`, `sp0042`. |
| `date` | A date in ISO format | `"2026-08-15"`, `"2025-09"` | Exact match. `yyyy-mm-dd`; questions about a month: `yyyy-mm` (e.g. `"2025-09"`). |
| `boolean` | `true` / `false` | `true` | Exact match. |
| `list` | An ordered list of names or numbers, in the order the question asks for (or the rulebook default) | `["Cà phê sữa", "Bạc xỉu", "Trà đào"]` | Always ordered, and matched position by position. The order is the one the question asks for, or the rulebook default when the question gives none (see Ranking questions below). Elements are matched with the `string` or `number` rule. |
| `table` | A small table: column names and rows | `{"columns": [...], "rows": [[...], ...]}` | Columns are matched by normalized name; if the names do not match, by position. Rows are matched as a set; name cells with the `string` rule, numeric cells with the `number` rule. |
| `unanswerable` | The data does not contain what is needed to answer | — | Correct if and only if the reference is `unanswerable`. |
| `abstain` | The agent chooses not to answer | — | Scored as abstain regardless of the reference. |

<sub>Transcribed from the official image: [assets/evaluation_answer_types.png](assets/evaluation_answer_types.png).</sub>

**Ranking questions.** Rankings use the criterion stated in the question, or the rulebook default when the question gives none, in descending order of that criterion over valid orders only; elements with equal values are ordered by code, ascending. Questions whose reference ranking has a tie at the _k_ boundary (or at rank 1 for “… nhất” questions) are excluded from the test sets. When fewer than _k_ candidates exist, the reference answer is all of them.

**Score**

The leaderboard metric is **Penalized Accuracy (PA)** over the _N_ questions of a test set:

$$
\mathrm{PA} = \frac{1}{N}\sum_{i=1}^{N} s_i,\qquad
s_i = \begin{cases} 1 & \text{answer } i \text{ is correct}\\ 0 & \text{answer } i \text{ is abstain}\\ -1 & \text{answer } i \text{ is wrong} \end{cases}
$$

<sub>Transcribed from the official image: [assets/evaluation_pa_formula.png](assets/evaluation_pa_formula.png).</sub>

Any answer given to an unanswerable question counts as wrong. All questions carry equal weight. Ties in the final ranking are broken by total inference time in the organizers’ re-run, then by earlier submission.

**Implication for the agent:** a wrong answer costs 1 point and an abstain costs 0, so answering has positive expected value only when P(correct) > 0.5.

## 4. Thể lệ thi đấu (Rule)

**Competition rounds**

The competition runs on a leaderboard with two rounds:

 • **Round 1 — Public test:** teams develop their solutions, run them on the public test set and upload submission.jsonl. Scores appear on the public leaderboard and are for reference only during development.

 • **Final solution submission:** before the solution deadline, the final solution is submitted as a Docker image, following the organizers’ separate Docker guideline. For scoring, the organizers mount the test set into the container at /data and collect /result/submission.jsonl.

 • **Round 2 — Private test:** after teams submit and freeze their solutions, the organizers release the private test set. Teams run their frozen solution on it and upload submission.jsonl. The final ranking is based on the organizers’ re-run of the submitted Docker images (Rule 8).

**Technical requirements**

Every solution must meet all of the following requirements:

 **1. Teams and eligibility** follow the general regulations of Zalo AI Challenge 2026.

 **2. Models.** You may use any model whose weights were publicly released before **26 October 2026** under a licence that permits such use, and you may fine-tune it freely. Across all models used at inference by your solution (language models, embedding models, rerankers, classifiers), whether loaded at the same time or not, the **total number of parameters must not exceed 15 billion**, counting all parameters of mixture-of-experts models. Any quantization is allowed. The models used must be declared in the solution README.

 **3. No external services.** Inference must run fully offline inside your Docker image: no calls to commercial LLM APIs, no downloads, no network access of any kind. The image is run with networking disabled.

 **4. No human in the loop.** Answers must be produced by your system without manual intervention. Hard-coding answers, or logic keyed on question or business identifiers, is prohibited.

 **5. Code execution.** Your agent may generate and execute code inside the container; this is expected but not required. The data directory is mounted read-only; write temporary files elsewhere.

 **6. Data.** You may use the provided training data, data you synthesize yourself, and publicly available datasets and models. You may not use the public or private test data for training, nor collect answers to test questions by any means.

 **7. Compute reference.** Solutions are verified on a machine with **2 × NVIDIA RTX 5090 (32 GB VRAM each, 64 GB total), 512 GB RAM**. Your solution must process the entire private test set within **6 hours** of wall-clock time on this machine, including model loading. Blackwell GPUs require CUDA ≥ 12.8 and a matching PyTorch/vLLM build; the Docker guideline specifies the base image to use.

 **8. Final score and reproducibility.** The score of the organizers’ re-run of your submitted Docker image on the private test set is your final score. The submission.jsonl you upload during the private test phase determines only the provisional leaderboard and which teams are re-run. Your solution must be deterministic enough that the two runs agree: a solution is considered reproducible if |PA(uploaded) − PA(re-run)| ≤ 0.03. If the difference exceeds 0.03, the organizers will examine the logs written by your image (see Submission format, Section Data), may run the image once more, and may request additional information from the team; if the difference cannot be explained, the entry is disqualified. If the re-run exceeds the time limit of Rule 7 or terminates early, only the answers written to /result/submission.jsonl before termination are scored; the rest count as abstain.

## 5. Nộp bài (Submission Guidance)

**Docker Guide:** [official PDF](https://dl-challenge.zalo.ai/2026/datamate_dkewxftdzo/zac2026_DataMate_docker_guideline_final.pdf) — local copy [assets/zac2026_DataMate_docker_guideline_final.pdf](assets/zac2026_DataMate_docker_guideline_final.pdf), text version mục 6 bên dưới.



**I. Public Test Round (October 26 – November 16)**  
- Participating teams build their own solutions, run them on the organizers’ public test set, and submit result files (JSONL) via the Submission section on the Zalo AI Challenge portal. Teams are allowed up to 5 submissions per day, and the quota will be reset at the end of each day. Scores and rankings will be displayed on the public leaderboard.  
- On November 16, participating teams must submit their complete solutions, including training code, inference code, and data, in the form of a Docker package to the organizers via the “Solution Submission” form on the Zalo AI Challenge portal. Since the Docker file is usually quite large, teams should provide a checksum and a public Google Drive link so that the organizer can download it.  
Each team is allowed up to 2 submissions. The organizer will only evaluate the last submission. Submission deadline: 23:59 (GMT+7).

**II. Private Test Round (November 20 – November 23)**   
- At 9:00 AM on November 20, the organizer will release the private test set. Participating teams will run their submitted solutions on this set and submit the result files (JSONL) via the Submission section on the Zalo AI Challenge portal, with a deadline of 23:59 (GMT+7) on November 23. The private leaderboard will be displayed in chronological order (based on submission time).

The organizer will evaluate the submitted solutions to verify results, review source code, and detect any cheating. The top 2 teams will be announced on December 2.

## 6. Hướng dẫn Docker (text version)

Text version of the official 10-page PDF. Screenshots and upload logistics are omitted; see the PDF for those.

### 1. What the image must contain

| Item | Notes |
|---|---|
| Inference code | Code and dependencies to read `/data` and write `/result`, fully offline. |
| Training code | Training/fine-tuning source, configs, dependencies, logs and run instructions (§8). |
| Training data pipeline | Generation/preprocessing code, training/validation data, logs, verification checkpoints and a manifest of local paths and checksums (§8). |
| Model weights | All weights, tokenizers and configs needed for inference, including both base model and adapter when used. |
| `predict.sh` | Entry point: `/data` → `/result/submission.jsonl` and `/result/logs/`. |
| `README.md` | Approach, model declarations, and run instructions (§8). |

Only open-source **training-only** base checkpoints may be referenced by public link instead of packaged. Everything needed for inference stays inside the image.

### 2. Test machine and hard limits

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

### 3. Input and output

#### 3.1 `/data`

```text
/data/
├── data/<business_id>/
│   ├── *.csv | *.xlsx | *.sqlite
│   └── README.md
├── rulebook.md              # split-specific rules and vocabulary
├── calendar.csv             # shared solar–lunar calendar
└── questions.jsonl          # id, business_id, question, as_of_date
```

#### 3.2 `/result/submission.jsonl`

One JSON object per line: `id`, `type` and `answer` for value types (`number`, `percent`, `string`, `date`, `boolean`, `list`, `table`). `unanswerable` may include `reason`; `abstain` needs no answer. Missing questions count as abstain.

**Write each answer immediately.** If the run stops early or exceeds 6 hours, only saved answers are scored; the rest count as abstain.

#### 3.3 `/result/logs/` (required)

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

### 4. Folder layout in the image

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

### 5. `predict.sh` rules

1. Run as `bash /code/predict.sh` with **no arguments**.
2. Read `/data`; write `submission.jsonl` and per-question logs under `/result`. Create missing output directories.
3. Fix defaults for model, seed, temperature, batch size and all other settings inside the image. The organizers will not modify them.
4. No manual intervention, hard-coded answers, or logic keyed on question/business IDs.
5. Agents may generate and execute code inside the container (optional).

### 6. Reproducibility

Required: |PA(uploaded) − PA(re-run)| ≤ 0.03. Use fixed seeds or greedy decoding. Above 0.03 the organizers review the logs; if unexplained, the entry is disqualified.

GPU batching may change outputs between runs even with greedy decoding. Before submitting, run the image twice on the same input and compare the two `submission.jsonl` files, or compute PA on the training set (it has `answers.jsonl`).

### 7. Run time

- Whole private test within 6 wall-clock hours, including loading and initialization. Budget: model loading + (average seconds per question × 500).
- Reference only: Qwen3-14B initialization took ~2 minutes (128,155 ms) including compilation and CUDA graphs.
- At the time limit the container is stopped; unsaved answers count as abstain.
- Tie-break: lower total inference time in the organizers' re-run.

### 8. README and training code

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

### 9. Build notes (from the organizers' tested sample)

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

### 10. Scoring command (test with exactly this)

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
> Gộp từ 5 file đã transcribe trước đó (Desc, Data, Evaluation, Rule_submission, Docker_guideline; bởi **Claude Code (Claude Opus 5.5)**, 2026-11-07) thành một file bởi **Claude Code (Claude Haiku 5.5)** ngày 2026-11-14. Nội dung giữ nguyên; chỉ đổi cấu trúc tiêu đề.
