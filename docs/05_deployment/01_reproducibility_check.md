---
id: "01_reproducibility_check"
title: "Reproducibility Check — Kiểm tra trước khi nộp"
category: "deployment"
status: "draft"
last_updated: "2026-11-03"
author: "Big Pickle"
model: "big-pickle"
role: "Reviewer"
source_ref: "Rule_submission.md Điều 4, 7, 8; Evaluation.md"
tags:
  - checklist
  - reproducibility
  - acceptance
---

# Reproducibility Check — Kiểm tra trước khi nộp

## 1. Mục tiêu (Objective)

Danh sách kiểm tra **đóng được**, chạy trước mỗi lần nộp, để không mất điểm vì lỗi vận hành thay vì lỗi mô hình. Mọi mục đều phải kiểm được bằng lệnh hoặc bằng đọc code, không bằng "tôi nghĩ là ổn".

## 2. Bối cảnh & Ràng buộc (Context & Constraints)

Ba điều khoản quyết định:

- **Điều 8:** điểm cuối là lần **organizer re-run** image. `submission.jsonl` upload chỉ để xác định ai được re-run. Nếu `|PA(upload) − PA(re-run)| > 0.03` thì phải giải trình log, có thể bị loại.
- **Điều 7:** quá 6 giờ hoặc terminate sớm → chỉ phần đã ghi vào `/result/submission.jsonl` được chấm, phần còn lại tính `abstain`.
- **Điều 4:** hard-code đáp án hoặc logic theo `question_id` / `business_id` là vi phạm.

## 3. Đặc tả kỹ thuật (Specification)

### 3.1. Kiểm tra tự động (chạy được bằng script)

```text
C1  jsonl_wellformed      mỗi dòng parse được, có "id" và "type"
C2  jsonl_one_per_q       count(output) == count(questions), id set khớp tuyệt đối
C3  jsonl_types_valid     type ∈ {number, percent, string, date, boolean, list, table,
                                  unanswerable, abstain}
C4  no_data_write         hash cây /data trước và sau khi chạy, phải giống nhau
C5  offline_ok            chạy với --network none, không lỗi DNS/socket
C6  determinism           chạy 2 lần, diff output = rỗng
C7  param_budget          tổng tham số model khai báo ≤ 15e9
C8  wallclock             ngoại suy từ 200 câu ≤ 0.7 × 6h
C9  no_id_leak            grep code: không có so sánh trực tiếp với id câu hỏi/business
C10 crash_resilience      kill ở 50%, file có ≥ 49% dòng hợp lệ
```

### 3.2. Kiểm tra thủ công (cần người đọc)

| ID | Câu hỏi | Cách kiểm |
|---|---|---|
| M1 | Quy ước `percent` (`10` vs `0.1`) đã đối chiếu dev gold chưa? | So 5 mẫu gold |
| M2 | Quy ước `date` giữ đúng độ phân giải gold (`YYYY-MM` vs `YYYY-MM-DD` vs `YYYY-Qn`)? | So 5 mẫu gold |
| M3 | `boolean` là `true/false` hay `Có/Không`? | So 5 mẫu gold |
| M4 | `list` dùng dấu phân cách gì? | So 5 mẫu gold |
| M5 | `table` là list-of-objects hay TSV? | So 2 mẫu gold |
| M6 | "tuần rồi" dùng `calendar` hay `rolling7`, và giá trị đó có trong `run_config`? | Đọc config |
| M7 | Rule Card nào chưa verify và tầng 5 có thật sự không dùng? | Đọc `unverified_metrics` |
| M8 | Có nhánh nào phụ thuộc "còn bao nhiêu thời gian" không? | grep timeout/budget trong nhánh quyết định |
| M9 | Calibration đã refit sau quantization chưa? | So thời điểm fit vs thời điểm chốt quant |
| M10 | Có báo cáo riêng precision/recall nhánh `unanswerable`? | Đọc log eval |

### 3.3. Ngưỡng chấp nhận

| Chỉ số | Ngưỡng | Nếu vi phạm |
|---|---|---|
| `|PA(upload) − PA(re-run)|` | ≤ 0.03 | **Không được nộp.** Đây là điều kiện loại |
| Wall-clock ngoại suy | ≤ 70% × 6 h | Cắt beam/số lượt gọi |
| `C1`–`C4` | pass tuyệt đối | Không nộp |
| `C6` determinism | diff rỗng | Bỏ mọi nguồn phi tất định ở `00_docker_guideline.md` §3.4 |
| Tổng tham số | ≤ 15B | Đổi model hoặc bỏ reranker |

### 3.4. Quy trình trước khi nộp

```mermaid
flowchart TD
    A["freeze config + seed"] --> B["build image, ghi checksum"]
    B --> C["chạy C1-C10 trên public test"]
    C -->|fail| A
    C -->|pass| D["chạy M1-M10"]
    D -->|fail| A
    D -->|pass| E["chạy lần 2, so PA"]
    E -->|> 0.03| A
    E -->|ok| F["nộp: image + checksum + README model table"]
```

## 4. Code mẫu (Implementation)

```bash
# C7 — đếm tham số từ bảng khai báo, không tin trí nhớ
python - <<'PY'
total = 8.2e9 + 4.0e9 + 0.57e9 + 0.57e9
print(f"{total/1e9:.2f}B  ok={total <= 15e9}")
PY

# C6 — determinism
docker run --rm --network none -v $PWD/pub:/data:ro -v $PWD/out1:/result img
docker run --rm --network none -v $PWD/pub:/data:ro -v $PWD/out2:/result img
diff out1/submission.jsonl out2/submission.jsonl && echo "deterministic"
```

## 5. Rủi ro & Trường hợp biên (Edge Cases & Risks)

| Rủi ro | Hậu quả | Giảm thiểu |
|---|---|---|
| Tin vào PA upload mà không chạy lại | Lệch > 0.03 → có thể bị loại | C6 bắt buộc |
| Chỉ test trên 20 câu | Ngoại suy sai, vượt 6 h | Đo 200 câu |
| `id` tự sinh hoặc sắp xếp lại | 0 điểm toàn bộ | `C2` |
| Quên flush | Kill giữa chừng mất cả file | Append + flush từng dòng |
| Model weight tải runtime | Fail offline | Bake vào image |
| Logic rẽ nhánh theo `business_id` vì "tiện" | Vi phạm Điều 4 | `C9` + review |
| Calibration fit trên FP16 nhưng chạy 4-bit | Over-abstention | `M9` |
| Không có baseline "luôn abstain" | Không biết PA có ý nghĩa không | Chạy baseline 1 lần |

## 6. Checklist kiểm thử (Acceptance Criteria)

- [ ] `C1`–`C10` pass trên public test.
- [ ] `M1`–`M10` có câu trả lời bằng văn bản, không phải "chắc là".
- [ ] `|PA(upload) − PA(re-run)| ≤ 0.03` đo được, bằng số.
- [ ] Baseline "luôn abstain" = 0.000 và baseline "luôn trả lời" đã đo.
- [ ] Bảng khai báo model đủ 4 dòng, tổng ≤ 15B, có commit hash.
- [ ] Image có checksum công bố kèm link tải.
- [ ] Wall-clock ngoại suy ≤ 70% ngân sách.

---

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Big Pickle (big-pickle)** vào ngày 2026-11-03.
