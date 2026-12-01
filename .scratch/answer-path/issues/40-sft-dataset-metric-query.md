# 40: Bộ dữ liệu SFT cho model 8B sinh metric query (nhãn đã kiểm bằng chạy thật + teacher)

**Type:** task
**Status:** claimed
**Blocked by:** — (huấn luyện thật nằm ở ticket sau; ticket này chỉ làm dữ liệu và đánh giá cách chia)
**Effort:** M (không cần GPU để làm dữ liệu; teacher qua `free-stack`)

## Vì sao

Ticket 39 (probe SQL tự do bằng `gpt-oss-120b`, 56 câu đầu) cho thấy model lớn viết SQL vẫn thua đường metric query. Ở câu ngẫu nhiên, PA SQL 0,54 so với metric 0,85. Ở các câu metric đang abstain, SQL sai khoảng một nửa. Lỗi chính là bịa tên cột và quên luật nghiệp vụ. Kết luận:

- Model 8B chỉ làm **một việc hẹp**: đọc câu tiếng Việt rồi điền metric query. Compiler, type gate và calibrator giữ luật, tính toán và định dạng đáp án.
- Model lớn chỉ dùng **lúc làm dữ liệu** (teacher), không có lúc nộp bài.

Nguồn nhãn đã có sẵn: lượt train đủ 3.000 câu (`data/derived/train_shards/merged`) có **2.396 câu với `metric_query` chạy ra đáp án khớp `answers.jsonl`**. Phần còn thiếu là khoảng 600 câu abstain hoặc sai. Đó là chỗ SFT có thể giúp nhiều nhất, và cũng là chỗ teacher phải sinh nhãn.

## Cần làm

1. **Gom nhãn đã kiểm** (`scripts/experiments/answer_path/build_sft_data.py`, chỉ đọc train):
   - Mỗi câu có `metric_query` và điểm +1 thì **chạy lại query đó** trên gold train để xác nhận đáp án vẫn khớp với code hiện tại (compiler đã đổi qua các ticket).
   - Lọc các câu đúng do may mắn:
     - `output` hoặc `answer_type` lệch với dạng câu hỏi (`type_agrees` = 0);
     - query có filter không chạm dòng nào nhưng đáp án vẫn khớp;
     - câu gold là `unanswerable` mà query trả số.
   - Ghi: `id`, `business_id`, `question`, `as_of_date`, `prompt` (đúng prompt runtime, gồm context và few-shot loại shop đang hỏi), `target` (JSON metric query, giữ `reasoning` ngắn), `source = "self_verified"`.
2. **Teacher cho câu còn thiếu** (abstain hoặc sai ở lượt train):
   - Gọi `free-stack` với **đúng prompt runtime** (cùng schema JSON), yêu cầu metric query, **không phải SQL**.
   - Chạy qua compiler và chấm theo `answers.jsonl`. Chỉ giữ câu ra đúng, `source = "teacher_verified"`.
   - Câu teacher vẫn sai thì không ép nhãn, chỉ ghi lại để phân tích.
   - Lưu nguyên prompt và phản hồi API (luật nộp bài: `training_code/logs/`).
   - Câu gold `unanswerable`: nhãn là output `unanswerable` kèm `needs`, chỉ khi rulebook §7 khớp.
3. **Không bật thinking.**
   - Target là JSON một lượt có trường `reasoning` dưới 300 ký tự, giống schema runtime (`enable_thinking=False`).
   - Không đưa khối `<think>` vào dữ liệu.
4. **Chia theo shop, dùng split đã khoá:**
   - Dùng `scripts/experiments/answer_path/splits/seed42.json` (train/valid/test theo shop). Không chia lại theo câu.
   - Few-shot trong prompt chỉ lấy từ shop thuộc phần train.
   - Báo số mẫu theo phần, theo `output`, theo ngành.
5. **Kiểm tra trước khi train** (chưa train ở ticket này):
   - Thống kê độ dài prompt và target theo token Qwen3. Target phải nằm trong `max_tokens` 1024; prompt trong ngân sách 4000.
   - Đếm trùng câu hỏi gần giống nhau giữa train và valid (cùng mẫu câu khác shop) để biết valid có bị "dễ" không.
6. **Ghi vào `training_code/`:**
   - Script và prompt teacher vào `training_code/data_generation/`.
   - Manifest (đường dẫn, sha256, số mẫu, model teacher, ngày gọi) vào `training_code/data_manifest.json`.
   - Dữ liệu thật ở `training_code/data/`, đã git-ignore; không commit dữ liệu.

## Không được làm

- Không dùng câu hay đáp án public test, private test.
- Không sinh nhãn SQL, không train model viết SQL (ADR 0004, ticket 39).
- Không giữ nhãn teacher chưa kiểm bằng chạy thật.
- Không chia theo câu, vì few-shot và đánh giá sẽ rò thông tin shop.

## Tiêu chí xong

- File SFT train/valid theo shop, kèm bảng số mẫu theo `source`, `output` và ngành.
- Tỉ lệ teacher cứu được trên các câu thiếu nhãn, và chi phí giây/câu.
- `training_code/data_manifest.json` có mục cho bộ dữ liệu này.

## Ticket sau (chưa mở)

- Train LoRA Qwen3-8B (hoặc 14B) trên bộ này, eval trên shop valid/test của seed42 với harness `eval_train`, so PA với model gốc.
- Rủi ro chính là overfit 30 shop, trong khi private có ngành mới. Chỉ thay model nếu PA trên shop giữ ra tăng rõ và không tăng câu sai.

## Comments

- 2026-11-15: **làm bước 1 (nhãn tự kiểm).**
  - Script `scripts/experiments/answer_path/build_sft_data.py`: dựng lại prompt bằng code runtime hiện tại, chạy lại query trên gold, ghi target đủ 12 khoá với `unmapped: []`, chia theo shop theo `seed42`.
  - Đầu ra `data/derived/sft/20261115T115825Z-seed42/`: train 1.786, valid 338, test 302 (tổng 2.426); loại 558 câu sai hoặc abstain, 16 câu không còn đúng với code hiện tại.
  - Format và hướng dẫn: `docs/04_experiments/14_log_va_sft_format.md`.
  - 2026-12-01: **quyết định (người dùng): không đưa bộ SFT vào archive HF (ticket 52)**, vì dữ liệu còn thô, chưa đủ sạch để SFT. Thư mục `data/derived/sft/` để nguyên tại chỗ.
  - Còn lại: bước 2 (teacher cho khoảng 600 câu chưa có nhãn, gồm `unsold_count`), bước 5 (độ dài theo token Qwen3, trùng mẫu câu giữa các phần), bước 6 (`training_code/data_manifest.json`).

