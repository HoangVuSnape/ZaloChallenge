---
id: "00_docker_guideline"
title: "Docker Guideline — Đóng gói offline, read-only, tất định"
category: "deployment"
status: "draft"
last_updated: "2026-11-03"
author: "Big Pickle"
model: "big-pickle"
role: "MLOps Engineer"
source_ref: "Rule_submission.md Điều 3, 5, 7, 8"
tags:
  - docker
  - offline
  - reproducibility
  - submission
---

# Docker Guideline — Đóng gói offline, read-only, tất định

## 1. Mục tiêu (Objective)

Đặc tả cách đóng gói hệ thống thành Docker image chạy **hoàn toàn offline**, đọc `/data` ở chế độ **read-only**, ghi `/result/submission.jsonl`, và đủ tất định để `|PA(upload) − PA(re-run)| ≤ 0.03`.

## 2. Bối cảnh & Ràng buộc (Context & Constraints)

| Yêu cầu | Nguồn |
|---|---|
| Không network, kể cả tải model | Điều 3 |
| `/data` read-only; ghi file tạm ra ngoài | Điều 5 |
| 2 × RTX 5090, CUDA ≥ 12.8, PyTorch/vLLM build tương ứng | Điều 7 |
| ≤ 6 giờ wall-clock, **tính cả load model** | Điều 7 |
| Khai báo mọi model trong solution README | Điều 2 |
| Không hard-code đáp án, không logic theo `question_id`/`business_id` | Điều 4 |
| Chấm trên **lần re-run** image, không phải file upload | Điều 8 |

## 3. Đặc tả kỹ thuật (Specification)

### 3.1. Contract thư mục

```text
/data            (ro)  ├── questions.jsonl
                       ├── rulebook/            # dùng chung cả split
                       ├── calendar/            # bảng âm–dương, chỉ tra
                       └── biz_<id>/            # mỗi doanh nghiệp
                             ├── README.md
                             └── *.xlsx | *.csv | *.sqlite

/result          (rw)  └── submission.jsonl      # append-only, flush mỗi dòng
/tmp/work        (rw)  └── duckdb/, cache/       # scratch
```

### 3.2. Nguyên tắc ghi output

1. **Append + flush mỗi dòng.** Nếu container bị kill ở 90%, 90% câu đã có dòng hợp lệ — 10% còn lại thành `abstain` (0 điểm) thay vì mất cả file.
2. **Ghi theo thứ tự `questions.jsonl`**, không sắp xếp lại.
3. **Mỗi câu đúng một dòng**, kể cả khi exception.
4. **Không bao giờ ghi vào `/data`.** Kiểm tra bằng chạy trên bản copy read-only.

### 3.3. Thứ tự khởi động và ngân sách thời gian

```mermaid
flowchart LR
    A["load model (8B+4B @4bit)"] --> B["warmup 3 câu"]
    B --> C["loop SME"]
    C --> D["census + canonicalize<br/>(~1 s/SME)"]
    D --> E["rule compile (LLM, 1 lần)"]
    E --> F["loop câu hỏi"]
    F --> G["write line + flush"]
```

| Giai đoạn | Ngân sách | Ghi chú |
|---|---|---|
| Load model | ≤ 10 phút | Đo thật, vLLM load 8B 4-bit thường 1–3 phút |
| Warmup | ≤ 2 phút | Tránh câu đầu chậm bất thường |
| Census + canonicalize | ≤ 30 phút cho toàn bộ | ~1–2 s/SME |
| Rule compile | ≤ 30 phút | 1 lượt/SME |
| Inference chính | **phần còn lại** | Phải đo 200 câu rồi ngoại suy |
| **Biên an toàn** | **≥ 30%** | Nếu ngoại suy ra 5.5 h thì phải cắt cấu hình |

### 3.4. Tất định

`|PA(upload) − PA(re-run)| ≤ 0.03` là điều kiện sống còn. Nguồn phi tất định cần kiểm soát:

| Nguồn | Cách xử lý |
|---|---|
| Sampling | `temperature=0`, `top_p=1`, seed cố định **nếu** runtime hỗ trợ |
| Beam | Beam cố định, không early-stop theo thời gian |
| Batch size khác nhau | Batch ảnh hưởng kết quả ở một số kernel → cố định batch |
| Thứ tự duyệt SME | Sắp xếp theo `business_id`, không theo thứ tự filesystem |
| `set`/`dict` iteration | Không dựa vào thứ tự; sort tường minh |
| Timeout | Không dùng timeout làm nhánh quyết định (nó biến thời gian thành nội dung) |
| Ngày hiện tại | Không dùng `today()`; chỉ dùng `as_of_date` |

Điểm cuối quan trọng: nếu có bất kỳ nhánh nào phụ thuộc "còn bao nhiêu thời gian", hai lần chạy sẽ khác nhau. Ngân sách thời gian chỉ được dùng để **cắt** cấu hình, không để **đổi** câu trả lời.

### 3.5. Khai báo model (bắt buộc theo Điều 2)

Solution README phải có bảng:

| Model | Vai trò | Tham số | Quantization | Nguồn |
|---|---|---:|---|---|
| Qwen3-8B | Generator | 8.2B | 4-bit | HF repo + commit hash |
| Qwen3-4B-Instruct | Verifier | 4.0B | 4-bit | HF repo + commit hash |
| bge-m3 | Embedder | 0.57B | — | HF repo + commit hash |
| bge-reranker-v2-m3 | Reranker | 0.57B | — | HF repo + commit hash |
| **Tổng** | | **13.4B** | | **≤ 15B ✔** |

## 4. Code mẫu (Implementation)

```python
# vòng ngoài cùng: không exception nào được thoát ra ngoài
with open("/result/submission.jsonl", "a", encoding="utf-8") as out:
    for q in read_questions("/data/questions.jsonl"):
        try:
            ans = answer_one(q)
        except Exception as e:
            log.warning("q=%s failed: %r", q["id"], e)
            ans = {"type": "abstain"}
        out.write(json.dumps({"id": q["id"], **ans}, ensure_ascii=False) + "\n")
        out.flush()
```

## 5. Rủi ro & Trường hợp biên (Edge Cases & Risks)

| Rủi ro | Hậu quả | Giảm thiểu |
|---|---|---|
| Container bị kill giữa chừng | Mất toàn bộ điểm nếu không flush | Append + flush từng dòng |
| Model load lâu hơn dự kiến | Vượt 6 giờ, chỉ phần đã ghi được chấm | Đo load thật; biên 30% |
| `CUDA_VISIBLE_DEVICES` không set | Dùng 1 GPU, chậm gấp đôi | Set tường minh, log device map |
| Model weight bị tải lúc runtime | Fail vì không có network | Bake vào image, verify offline build |
| Ghi file vào `/data` | Fail vì read-only (tốt) hoặc làm hỏng test | Không có đường code nào mở `/data` để ghi |
| Batch không cố định | PA lệch giữa 2 lần chạy | Cố định batch, seed |
| Dùng `today()` | Câu hỏi tương đối sai ngày | Chỉ `as_of_date` |
| Log quá nhiều | Đầy disk, chậm | Log mức WARNING + rotate |

## 6. Checklist kiểm thử (Acceptance Criteria)

- [ ] `docker run --network none` chạy được, không có truy cập mạng nào (test bằng cách chặn DNS).
- [ ] Mount `/data` với `:ro` — toàn bộ pipeline vẫn chạy.
- [ ] Kill container ở 50% và kiểm tra file có 50% dòng hợp lệ.
- [ ] Chạy 2 lần trên cùng input, diff output: 100% dòng giống nhau.
- [ ] Wall-clock 200 câu × ngoại suy ≤ 70% ngân sách 6 giờ.
- [ ] Bảng khai báo model có trong README, tổng ≤ 15B.
- [ ] Không có chuỗi `business_id ==` hoặc `question_id ==` nào trong code quyết định đáp án (Điều 4).

---

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Big Pickle (big-pickle)** vào ngày 2026-11-03.
