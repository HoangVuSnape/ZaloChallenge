# DataMate — Zalo AI Challenge 2026 (team TVD)

Agent chạy **offline**, trả lời câu hỏi tiếng Việt đời thường trên dữ liệu bảng thô của cửa hàng nhỏ (CSV / XLSX / SQLite). Mỗi câu ra một đáp án có kiểu, hoặc `unanswerable`, hoặc `abstain`.

Trang cuộc thi: https://challenge.zalo.ai/portal/datamate

## Kết quả

| Tập | Câu | Điểm (Penalized Accuracy) | Ghi chú |
|---|---|---|---|
| **Train** | 3 000 | **0,7323** (2 396 đúng / 199 sai / 405 abstain) | Tự chấm vì train có `answers.jsonl`. Khi phát lại trên log này với gate đáp án bằng 0 (ticket 41) thì được **~0,75**. Con số lạc quan: few-shot và calibrator đều lấy từ train |
| **Public test** | 1 000 | **0,335** (637 trả lời / 363 abstain) | Điểm leaderboard, không có đáp án để soi. Tăng dần qua các lần nộp 0,211 → 0,251 → 0,335 |
| **Private test** | ~500 | chưa có | BTC chấm sau, có cả loại cửa hàng chưa từng xuất hiện |

Model: **Qwen3-8B**, một model duy nhất, greedy, seed 0. Image Docker chạy hết 1 000 câu public test trong 3 717 s trên 1 RTX 5090, trung bình 3,6 s/câu. Khoảng cách giữa train và public lớn vì public có cửa hàng mới và rulebook dài hơn: chiến lược của team là **thà abstain còn hơn sai** (sai −1, abstain 0).

Kết quả chạy đầy đủ (submission, log từng câu, trace SQL) lưu ở dataset HF private `zaic2026-tvd/datamate-final-results`, không nằm trong git.

## Sơ đồ có animation

Chấm chạy dọc mũi tên là đường dữ liệu đi qua hệ thống. Mỗi sơ đồ có 4 bản trong [`docs/diagrams/media/`](docs/diagrams/media/): ảnh động `_anim.webp` (hiện ngay dưới đây), video gốc `.webm` (6 giây), ảnh tĩnh `.png`, và trang HTML tương tác (zoom, bấm vào từng node).

**Pipeline dữ liệu:** file thô → silver → gold → DuckDB

![Pipeline dữ liệu](docs/diagrams/media/datamate_data_pipeline_anim.webp)

[Video WebM](docs/diagrams/media/datamate_data_pipeline.webm) · [PNG](docs/diagrams/media/datamate_data_pipeline.png) · [HTML tương tác](docs/diagrams/datamate_data_pipeline.html)

**Từ câu hỏi đến đáp án** (bản vẽ ngày 10/11, trước khi chốt đường metric query; nhãn "chưa làm" là trạng thái lúc đó)

![Từ câu hỏi đến đáp án](docs/diagrams/media/datamate_answer_pipeline_anim.webp)

[Video WebM](docs/diagrams/media/datamate_answer_pipeline.webm) · [PNG](docs/diagrams/media/datamate_answer_pipeline.png) · [HTML tương tác](docs/diagrams/datamate_answer_pipeline.html)

**Chấm train với Qwen3-8B host trên Kaggle**

![Chấm train trên Kaggle](docs/diagrams/media/datamate_hosted_model_eval_anim.webp)

[Video WebM](docs/diagrams/media/datamate_hosted_model_eval.webm) · [PNG](docs/diagrams/media/datamate_hosted_model_eval.png) · [HTML tương tác](docs/diagrams/datamate_hosted_model_eval.html)

Thêm: [sơ đồ hệ thống nhiều tab](docs/diagrams/datamate_so_do_he_thong.html), [tổng kết kết quả 15/11](docs/diagrams/15_11_ket_qua.html). Trang HTML phải tải về rồi mở bằng trình duyệt, vì GitHub chỉ hiện mã nguồn.

## Workflow

```mermaid
flowchart LR
    subgraph P["1 · Tiền xử lý dữ liệu (một lần cho mỗi shop)"]
        R["File thô<br/>xlsx · csv · sqlite<br/>+ README shop"] --> S["Silver<br/>giữ nguyên mọi ô (VARCHAR)<br/>+ provenance"]
        S --> G["Gold<br/>diễn giải theo khái niệm:<br/>bỏ dòng tổng, ffill, ép kiểu VN"]
        G --> I{"Invariant gate<br/>kiểm độc lập"}
        I --> D[("DuckDB<br/>bảng gold + cube")]
    end
    subgraph A["2 · Trả lời (mỗi câu hỏi)"]
        Q["Câu hỏi + as_of_date"] --> C["Context nhỏ &lt; 4k token<br/>catalog · entity linking<br/>few-shot · rulebook"]
        C --> L["Qwen3-8B sinh<br/>metric query JSON<br/>(enum ép tên cột/giá trị)"]
        L --> V["Vote k lượt<br/>+ repair khi JSON sai"]
        V --> X["Compiler → SQL<br/>trên DuckDB"]
        X --> T["Type gate · zero gate<br/>calibrator"]
        T -->|tin cậy đủ| OK["Đáp án có kiểu"]
        T -->|không chắc| AB["abstain"]
    end
    D --> X
```

### 1. Tiền xử lý dữ liệu

Dữ liệu thô rất bẩn: header lặp, dòng `Cộng` cuối mỗi sheet tháng làm doanh thu **gấp đôi** (biz_105), dòng `Cộng ngày` làm tổng ra 200% (biz_110), sheet tách theo tháng, ngày không ghi năm, số kiểu `3,035tr`. Team làm sạch theo hai lớp ([ADR 0003](docs/adr/0003_silver_lossless_gold_interprets.md)):

- **Silver chỉ khôi phục cấu trúc:** tìm header, bỏ dòng/cột trống, gộp các sheet cùng schema. Giữ mọi ô nguyên văn, mỗi dòng có `_file`, `_sheet`, `_row_no`. Không đoán nghĩa theo tên cột.
- **Gold diễn giải theo khái niệm,** theo thứ tự cố định: bỏ dòng không phải dữ liệu → ffill trong phạm vi sheet → áp năm của sheet → ép kiểu bằng một parser số/tiền/ngày VN → khử trùng → suy trạng thái đơn. Quy ước file nằm ở một chỗ duy nhất (`vocabulary.yaml`).
- **Invariant gate** kiểm gold độc lập với code làm sạch, ví dụ số đơn gold phải khớp số mã đơn đếm từ nguồn.

Hiệu quả đo được: engine cũ chỉ khớp **166/278** câu mẫu, gold mới khớp **340/340** ([audit 44 shop](docs/04_experiments/11_all_sme_pipeline_audit.md)).

### 2. Trả lời

LLM không viết SQL. Nó chỉ chọn measure, dimension, filter và time label trong danh sách có sẵn, rồi code tất định làm phần còn lại ([ADR 0004](docs/adr/0004_metric_query_ir_answer_path.md)). Thử nghiệm đối đầu cho thấy model ≤ 15B viết SQL tự do chỉ đạt PA +0,13, trong khi đường metric query đạt +0,71 ([báo cáo 15/11](docs/04_experiments/13_bao_cao_15_11_answer_path.md)).

Các lớp chống trả lời sai: hard abstain khi link mơ hồ hoặc query không hợp lệ; type gate (đáp án phải đúng kiểu câu hỏi đòi); zero gate (số 0 thường là filter không khớp dòng nào); calibrator logistic fit trên train theo kiểu leave-one-business-out.

## Dữ liệu

| Split | Shop | Câu hỏi | Đáp án |
|---|---|---|---|
| Train | 30 (`biz_*`) | 3 000 | `answers.jsonl` (có `alias`; unanswerable → `"answer": null`) |
| Public test | 14 (`dev_*`) | 1 000 | ẩn (leaderboard) |
| Private test | 10–20 | ~500 | ẩn; **có loại cửa hàng không có ở train/public** |

- File (train + public): 176 `.xlsx`, 30 `.csv`, 2 `.sqlite`; tên và header tiếng Việt. 26 file xlsx có 2–20 sheet, thường mỗi tháng một sheet. Mỗi shop có 12–30 tháng dữ liệu, tối đa ~300k dòng.
- `README.md` của từng shop có chất lượng rất khác nhau, nhưng là nguồn nghĩa cột chính xác nhất.
- **`rulebook.md` khác nhau giữa các split** (public dài hơn train 34 dòng): luôn đọc `/data/rulebook.md` lúc chạy.
- Câu hỏi rất đời thường: khoảng 26% không dấu, nhiều viết tắt (`sp`, `dc`, `ko`, `bao nhiu`).

| | |
|---|---|
| ![Phân bố kiểu đáp án train](log/figures/01_answer_type_distribution.png) | ![Định dạng file và bẫy cấu trúc](log/figures/03_business_domains_and_files.png) |
| Kiểu đáp án trên train: `number` chiếm 62,8%, `percent` 19,3% | 84,6% là Excel; 16 shop có ô gộp/khoảng trống, 7 shop có dòng tổng |
| ![Số câu mỗi shop](log/figures/02_questions_per_business.png) | ![Biểu thức thời gian](log/figures/04_temporal_intent_distribution.png) |
| Số câu mỗi shop: train 40 hoặc ~118 câu, public 21–129 câu | Biểu thức thời gian: "tháng X" áp đảo; "tuần rồi", "hôm qua", Tết phải giải theo `as_of_date` và lịch âm |

Thêm: [lý do câu unanswerable](log/figures/05_unanswerable_reasons.png), [báo cáo chất lượng dữ liệu](log/quality_reports/), [audit dữ liệu](log/audits/).

## Nên đọc

| Thứ tự | Tài liệu | Để làm gì |
|---|---|---|
| 1 | [Official_competition_rules.md](docs/00_reviews/Official_competition_rules.md) | Luật thi: định dạng đáp án, cách chấm, Docker guideline |
| 2 | [ADR 0003](docs/adr/0003_silver_lossless_gold_interprets.md), [ADR 0004](docs/adr/0004_metric_query_ir_answer_path.md) | Hai quyết định kiến trúc chính: làm sạch dữ liệu và đường trả lời |
| 3 | [CONTEXT.md](CONTEXT.md) | Thuật ngữ: metric query, catalog, hard/soft abstain, data absence |
| 4 | [Báo cáo 15/11](docs/04_experiments/13_bao_cao_15_11_answer_path.md) | Các cải tiến cuối và con số đo được |
| 5 | [Audit pipeline 44 shop](docs/04_experiments/11_all_sme_pipeline_audit.md) | Vì sao phải viết lại lớp làm sạch |
| 6 | [Model decision](docs/research/01_model_decision.md), [Paper research §10](docs/research/07_paper_research.md) | Chọn model và lý do bỏ SQL tự do, decision gate, normalizer |
| 7 | [Log và format SFT](docs/04_experiments/14_log_va_sft_format.md) | Đọc log từng câu, trace và cấu trúc thư mục kết quả |
| 8 | [01_open_questions.md](docs/00_reviews/01_open_questions.md) | Các điểm mơ hồ đã chốt |
| — | [Answer-path map](.scratch/answer-path/map.md) | Danh sách ticket và tiến độ |

## Ràng buộc cứng

| Ràng buộc | Giá trị |
|---|---|
| Model | Weights công khai, phát hành **trước 26/10/2026**, licence cho phép dùng |
| Tham số | **≤ 15B tổng mọi model dùng lúc suy luận** |
| Runtime | Offline hoàn toàn, tắt mạng |
| Phần cứng | 2 × RTX 5090 (32 GB), 512 GB RAM, CUDA ≥ 12.8 |
| Thời gian | **6 giờ cho ~500 câu private, tính cả load model** |
| I/O | `/data` chỉ đọc; ghi `/result/submission.jsonl` từng dòng + một log mỗi câu ở `/result/logs/` |
| Tái lập | \|PA(nộp) − PA(chạy lại)\| ≤ 0,03 → seed cố định, greedy |
| Cấm | Hard-code đáp án; rẽ nhánh theo id câu hoặc id shop; train trên public/private test |

### Định dạng đáp án

| type | format | ví dụ |
|---|---|---|
| `number` | số JSON, tiền là VND nguyên, còn lại làm tròn 2 chữ số | `48250000` |
| `percent` | số **theo phần trăm**, 2 chữ số, âm khi giảm | `-12.45` |
| `string` | tên đúng như trong dữ liệu | `"Sting dâu 330ml"` |
| `date` | `"YYYY-MM-DD"` hoặc `"YYYY-MM"` | `"2026-08-15"` |
| `boolean` | `true` / `false` | `true` |
| `list` | mảng có thứ tự | `["Cà phê sữa", "Bạc xỉu"]` |
| `table` | `{"columns": [...], "rows": [[...]]}` | |
| `unanswerable` | dữ liệu không trả lời được | `{"type": "unanswerable"}` |
| `abstain` | từ chối trả lời | `{"type": "abstain"}` |

**Điểm (Penalized Accuracy):** đúng +1, abstain 0, sai −1, chia cho tổng số câu. Sai định dạng tính là sai.

## Bản đồ repo

| Đường dẫn | Nội dung |
|---|---|
| [`src/datamate/`](src/datamate/) | Code suy luận chạy trong image: `ingestion/` (silver), `semantic/` (gold), `linking/`, `query/` (metric query, compiler, repair, refine), `runtime/` (vòng chạy, calibrator), `engines/` (vLLM) |
| `tests/` | Test cho `src/`, gồm luật import và bố cục bài nộp |
| [`scripts/`](scripts/README.md) | Công cụ dev: chạy train theo shard, chấm điểm, fit calibrator. Không import từ `src/` |
| [`predict.sh`](predict.sh), [`Dockerfile`](Dockerfile), [`requirements.txt`](requirements.txt), [`training_code/`](training_code/README.md) | Các mục bắt buộc của bài nộp |
| `models/` | Weights (không commit) và [`manifest.toml`](models/manifest.toml) ghim model |
| [`docs/`](docs/) | Luật thi, ADR, kiến trúc, thí nghiệm, nghiên cứu, sơ đồ |
| [`log/`](log/README.md) | Báo cáo audit dữ liệu và biểu đồ |
| `.scratch/` | Ticket dạng markdown ([cách dùng](docs/agents/issue-tracker.md)) |
| [`AGENTS.md`](AGENTS.md) | Hướng dẫn cho AI agent làm việc trong repo |

## Bài nộp

README này được chép vào `/code/README.md` trong image. Các mục dưới đây là mục BTC yêu cầu (Docker guideline §8).

### Approach

Đọc dữ liệu của shop bằng `src/datamate/ingestion` (silver, không mất thông tin) và dựng gold theo khái niệm trong DuckDB (`src/datamate/semantic`). Mỗi câu hỏi: dựng context nhỏ (catalog khả dụng, entity candidate, few-shot từ train, đoạn rulebook) → Qwen3-8B sinh một metric query JSON có ràng buộc schema → bỏ phiếu k lượt, sửa lại khi JSON bị validator từ chối → compiler tất định sinh SQL và chạy trên DuckDB → type gate, zero gate và calibrator quyết định trả lời hay abstain. Log mỗi câu ghi `thinking` (trường `reasoning` của model), metric query, SQL đã chạy và output. Chi tiết: [ADR 0004](docs/adr/0004_metric_query_ir_answer_path.md).

### Models

Tổng: 8,2B tham số (≤ 15B).

| Name | Source | Revision | Release date | Licence | Parameters |
|---|---|---|---|---|---|
| Qwen3-8B | https://huggingface.co/Qwen/Qwen3-8B | `b968826d9c46dd6066d109eabc6255188de91218` | 2025-04-29 | Apache-2.0 | 8,2B |

### Data

Chỉ dùng dữ liệu train của BTC. Few-shot pool và calibrator lấy từ lượt chạy Qwen3-8B trên 3 000 câu train, chấm bằng `answers.jsonl`. Calibrator fit trên 2 616 câu, kiểm theo kiểu leave-one-business-out. Không dùng public/private test để train hay chỉnh ngưỡng. Xem `training_code/data_manifest.json`.

### Build and run

```bash
docker build --platform linux/amd64 -t zaic2026_datamate_tvd:final .
docker run --rm --gpus '"device=0,1"' --network none --shm-size=16g --entrypoint bash \
  -v /path/to/split:/data:ro -v /path/to/output:/result \
  zaic2026_datamate_tvd:final /code/predict.sh
```

## Phát triển

```bash
uv sync
uv run basedpyright --level error
python -m unittest discover -s tests -t .
```

Lấy dữ liệu (không bao giờ commit `data/`):

```bash
mkdir -p data/datazip data/raw
curl -L -o data/datazip/train.zip       https://dl-challenge.zalo.ai/2026/datamate_dkewxftdzo/train.zip
curl -L -o data/datazip/public_test.zip https://dl-challenge.zalo.ai/2026/datamate_dkewxftdzo/public_test.zip
unzip -q data/datazip/train.zip       -d data/raw
unzip -q data/datazip/public_test.zip -d data/raw
```

Quy ước thư mục: `data/raw/<split>/` là dữ liệu gốc, chỉ đọc; code chỉ ghi vào `data/derived/` (sinh lại được) hoặc `data/labels/` (nhãn người duyệt). Image không bao giờ chứa `data/`: lúc chấm BTC mount split vào `/data:ro`. Sau khi đổi dependency: `uv lock && uv export --no-dev --no-emit-project -o requirements.txt`.
