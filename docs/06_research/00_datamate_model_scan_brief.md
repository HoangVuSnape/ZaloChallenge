---
id: "00_datamate_model_scan_brief"
title: "DataMate: brief khảo sát model cho cuộc thi"
category: "research"
status: "approved"
last_updated: "2026-11-13"
author: "Copilot"
model: "Copilot SDK in VS Code"
role: "Research Brief"
tags:
  - datamate
  - model-selection
  - offline-inference
  - competition
---

# DataMate: brief khảo sát model cho cuộc thi

## 1. Đây là cuộc thi gì?

**DataMate — Zalo AI Challenge 2026** yêu cầu xây dựng một agent AI chạy offline,
trả lời câu hỏi tiếng Việt tự nhiên trên dữ liệu dạng bảng của một doanh nghiệp
nhỏ. Dữ liệu có thể là CSV, Excel hoặc SQLite, thường lộn xộn và có README mô tả
nghiệp vụ.

Một input gồm:

- bộ dữ liệu của một SME;
- câu hỏi tiếng Việt đời thường;
- `as_of_date`, dùng để hiểu các mốc tương đối như “tháng này” hoặc “tuần rồi”;
- `rulebook.md` và calendar của split.

Agent phải trả về câu trả lời có kiểu (`number`, `percent`, `string`, `date`,
`boolean`, `list`, `table`), hoặc `unanswerable` / `abstain`.

Đây **không chỉ là bài toán text-to-SQL**. Model phải hiểu câu hỏi tiếng Việt,
chọn đúng measure/dimension/thời gian; còn việc áp luật nghiệp vụ, tính SQL,
format kết quả và quyết định không đoán phải được code kiểm soát.

Nguồn chính thức:

- [Mô tả cuộc thi](../00_reviews/Desc.md)
- [Luật model và submission](../00_reviews/Rule_submission.md)
- [Luật chấm](../00_reviews/Evaluation.md)
- [Docker guideline](../00_reviews/Docker_guideline.md)
- [ADR 0003: silver/gold](../adr/0003_silver_lossless_gold_interprets.md)
- [ADR 0004: metric query và answer path](../adr/0004_metric_query_ir_answer_path.md)

## 2. Bài toán kỹ thuật cần model phục vụ

Đường runtime mục tiêu:

```text
Vietnamese question
  → normalize / understand intent
  → choose metric query JSON
  → validate measure, dimension, entity and time
  → compile deterministic SQL
  → execute on gold/cube
  → format typed answer
  → write submission + log
```

Pipeline dữ liệu phía dưới:

```text
raw CSV/XLSX/SQLite
  → silver: khôi phục cấu trúc, giữ text và provenance
  → binding: ánh xạ cột vào concept
  → gold: schema nghiệp vụ chung, ép kiểu và áp rulebook §8
  → cube: lớp truy vấn cho metrics
```

### Vai trò model ưu tiên

1. **LLM sinh metric query**: chọn measure, dimension, filter, top-k và time
   label từ context có schema ràng buộc.
2. **Embedding model**: tìm few-shot/reference question tương tự hoặc hỗ trợ
   tìm entity khi exact match không đủ.
3. **Reranker / entity linker**: chỉ dùng nếu benchmark chứng minh có lợi; entity
   linking phải bảo vệ mã, số 0 đầu và tên tiếng Việt.
4. **Calibrator/classifier abstain**: chỉ thêm khi có validation train rõ ràng;
   không được thay thế các hard checks của code.

OCR/vision không phải ưu tiên: dữ liệu đầu vào chính thức là bảng CSV, Excel và
SQLite, không phải ảnh scan.

## 3. Hard gates khi khảo sát model

Một model chỉ được vào shortlist chính khi vượt tất cả gate sau:

| Gate | Yêu cầu |
|---|---|
| Release date | Weights được phát hành công khai trước **26/10/2026** |
| License | License cho phép mục đích sử dụng của cuộc thi |
| Offline | Tải weights trước; inference không gọi API, không network, không download |
| Parameter budget | Tổng parameters của **mọi model inference** ≤ **15B**, kể cả model không load đồng thời; MoE tính toàn bộ parameters |
| Hardware | Chạy được trên 2 × RTX 5090 32 GB và 512 GB RAM |
| Time | Đủ nhanh để xử lý khoảng 500 câu private trong 6 giờ, gồm model loading |
| Determinism | Có thể chạy greedy/fixed seed/fixed batch để sai khác PA giữa hai lần ≤ 0.03 |
| Data policy | Không train, tune prompt hoặc fit threshold bằng đáp án public/private |
| Packaging | Weights, tokenizer và dependency cần thiết đóng gói được vào Docker offline |

Model không có bằng chứng tin cậy cho một gate phải ghi là `unverified`, không
được trình bày như lựa chọn hợp lệ.

## 4. Nhiệm vụ của agent khi scan model

Khi được giao khảo sát model cho DataMate, hãy làm theo thứ tự:

### Bước 1 — Hiểu đúng use case

- Đọc file này và các nguồn chính thức ở mục 1.
- Xác định model đang được đề xuất cho vai trò nào.
- Không đánh đồng “model tốt trên text-to-SQL benchmark” với “model phù hợp
  cho metric query tiếng Việt offline”.

**Hoàn tất bước khi** vai trò của từng model và interface đầu vào/đầu ra đã được
ghi rõ.

### Bước 2 — Thu thập bằng chứng primary

Ưu tiên model card, repository chính thức, release tag, license file và tài liệu
runtime chính thức. Với mỗi model, ghi:

- tên đầy đủ và organization;
- URL nguồn chính thức;
- revision/tag/commit;
- ngày release;
- license;
- parameter count; với MoE ghi cả active và total nếu có;
- context length;
- tokenizer/language coverage, đặc biệt tiếng Việt;
- quantization hoặc checkpoint dùng để chạy;
- yêu cầu VRAM/RAM và runtime tương thích;
- bằng chứng model chạy offline;
- hạn chế đã biết.

Không coi một bài blog hoặc leaderboard không trích nguồn là bằng chứng cho
license, release date hoặc parameter count.

**Hoàn tất bước khi** mỗi trường hard gate có source citation hoặc được đánh dấu
`unverified`.

### Bước 3 — Lập shortlist dưới 15B

Tính tổng parameter theo đúng luật cuộc thi:

```text
total_inference_parameters
  = LLM + embedding + reranker + classifier + mọi model inference khác
```

Quantization giảm VRAM, **không làm giảm parameter count dùng để xét budget**.
Nếu chưa cần một model phụ, không thêm nó chỉ vì benchmark đẹp.

**Hoàn tất bước khi** có bảng tổng parameters và không có candidate shortlist nào
vượt 15B.

### Bước 4 — Thiết kế benchmark local

Không dùng đáp án public/private. Benchmark tối thiểu dùng:

- train questions và `answers.jsonl`;
- dữ liệu synthetic do team tự tạo;
- holdout theo business từ train;
- câu hỏi reference đã review nếu chúng chỉ dùng train.

Đánh giá riêng:

- JSON/schema validity;
- đúng measure/dimension/time;
- entity linking;
- SQL/result correctness;
- answer formatting;
- abstain precision/recall;
- latency cold start và warm run;
- peak VRAM/RAM;
- tính ổn định giữa hai lần chạy.

Không chỉ báo cáo accuracy trung bình. Penalized Accuracy của cuộc thi phạt
answer sai `-1`, abstain là `0`, nên model cần biết khi nào không chắc.

**Hoàn tất bước khi** benchmark có dataset split, seed, prompt/context version,
runtime version và lệnh tái chạy.

### Bước 5 — Đề xuất kiến trúc

Mỗi đề xuất phải chỉ rõ:

```text
model → input context → constrained output → deterministic code
```

Context nên nhỏ và được lọc theo SME/query, thường gồm available measures,
gold availability, khoảng ngày dữ liệu, entity candidates, rulebook liên quan
và vài reference questions gần nhất. Không nhồi toàn bộ raw rows vào prompt.

Code phải giữ quyền kiểm soát đối với:

- schema validation;
- entity candidate enum;
- time resolution;
- SQL compilation;
- formatting;
- rulebook checks;
- abstain/unanswerable.

**Hoàn tất bước khi** có sơ đồ đường đi của một câu hỏi và không có nhánh
network/API/human-in-the-loop trong inference.

## 5. Mẫu bảng kết quả bắt buộc

Kết quả scan nên dùng bảng sau:

| Model | Vai trò | Params | License | Release | Context | Vietnamese evidence | Offline | VRAM/RAM | Latency | Status |
|---|---|---:|---|---|---:|---|---|---|---:|---|
| `<name>` | LLM / embedding / ... | `<B>` | `<license>` | `<date>` | `<tokens>` | `<source>` | pass / fail / unverified | `<measurement>` | `<measurement>` | shortlist / reject / unverified |

Sau bảng phải có:

1. tổng parameter của stack;
2. lý do chọn;
3. rủi ro;
4. benchmark evidence;
5. điều kiện cần kiểm tra tiếp;
6. nguồn citation cho từng kết luận quan trọng.

## 6. Các lỗi cần tránh

- Chọn model vì tên “reasoning” hoặc leaderboard mà không kiểm release/license.
- Tính budget theo active parameters của MoE thay vì toàn bộ parameters.
- Gọi API trong benchmark rồi kết luận model chạy được offline.
- Dùng public/private answers để prompt-tune, fit threshold hoặc chọn model.
- Đưa raw rows không giới hạn vào context.
- Cho LLM tự viết SQL hoặc tự bịa entity value ngoài catalog.
- Dùng accuracy thường thay cho Penalized Accuracy và abstention analysis.
- Ghi “model hỗ trợ tiếng Việt” mà không có test/citation cụ thể.

## 7. Definition of done cho model scan

Một bản scan được xem là hoàn chỉnh khi:

- đã mô tả rõ use case DataMate và vai trò model;
- mỗi candidate có đủ evidence cho release, license, params và offline;
- tổng stack không vượt 15B;
- có benchmark local tái chạy được trên train/synthetic data;
- có latency và memory measurement, không chỉ ước lượng;
- có shortlist, rejected list và lý do loại;
- có architecture recommendation và các rủi ro còn mở;
- không sử dụng đáp án public/private ngoài mục đích đánh giá được phép.

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Copilot (Copilot SDK in VS Code)** vào ngày 2026-11-13 để làm brief cho agent khảo sát model phục vụ DataMate.
