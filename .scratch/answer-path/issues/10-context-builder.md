# 10: Context builder và schema theo câu

**What to build:** Với mỗi câu hỏi, code tất định dựng prompt nằm trong ngân sách token và sinh JSON schema riêng cho câu đó. Prompt gồm:

- available catalog: YAML tiếng Việt, kèm alias;
- profile SME: khoảng ngày có data, các bảng dùng được;
- entity candidate;
- đoạn rulebook liên quan;
- few-shot: các câu train gần nhất, kèm metric query của chúng.

**Blocked by:** 04, 09

**Status:** resolved

- [x] Phần catalog đưa vào prompt được lọc tất định theo availability của SME. Measure hoặc dimension không khả dụng thì không có trong prompt và không có trong `enum` của schema.
- [x] Schema đặt trường `reasoning` trước metric query; trần token của `reasoning` là tham số. Các `enum` sinh từ available catalog và entity candidate.
- [x] Few-shot lấy từ pool nhãn của ticket 09, loại câu của business đang hỏi và của business holdout. Phương pháp chọn few-shot là tham số; mặc định là lexical, để không cần thêm model.
- [x] Prompt không chứa sample rows hay bảng thô. Có kiểm tra ngân sách token, có báo độ dài thực tế, và khi vượt ngân sách thì cắt bớt theo thứ tự ưu tiên đã định.
- [x] Test:
  - SME chỉ có data bán hàng thì không thấy measure tồn kho hay công nợ trong prompt;
  - schema từ chối giá trị nằm ngoài danh sách candidate.

## Comments

- 2026-11-12: code xong, test bằng gold tổng hợp và model giả; chưa đo trên model thật.
  - `src/datamate/query/context.py`: `build_context` trả `QuestionContext` (prompt, schema, số token, `dropped`, `over_budget`, id few-shot). `answer_question` dùng nó và ghi `context` vào log; nhận thêm `pool`, `business_id`, `context_params`.
  - Catalog trong prompt là YAML tiếng Việt: `metrics.yaml` có thêm `description` cho measure và dimension, `synonyms` cho dimension (loader nhận hai trường tuỳ chọn mới). Mỗi dimension liệt kê entity candidate kèm điểm.
  - Profile: khoảng ngày có data, bảng gold dùng được, số giá trị mỗi dimension. Không có dòng dữ liệu.
  - Rulebook: dòng nguyên văn (đọc lúc chạy) của measure được câu hỏi gọi tên, nếu không có thì của measure trong few-shot, nếu không có nữa thì mọi measure khả dụng; cộng predicate của chúng và dimension câu hỏi chạm tới.
  - Few-shot: `FewShotPool` (TF-IDF cosine trên từ và bigram đã fold), bỏ holdout khi nạp, bỏ câu của `business_id` đang hỏi và câu dùng measure/dimension shop này không có. `few_shot_method` chỉ nhận `lexical`.
  - Ngân sách: cắt theo `TRUNCATION_ORDER` = few-shot (ít giống nhất trước) → dòng rulebook → profile. Task, catalog, candidate và câu hỏi không bị cắt; vượt thì `over_budget`.
  - Đếm token mặc định là ước lượng `len/3` (`approx_tokens`); ticket 11 truyền tokenizer thật qua `ContextParams.count_tokens`. Trần `reasoning` tính bằng ký tự (`reasoning_max_chars`), đưa vào `maxLength` của schema.
  - `max_candidates` cắt candidate cho cả prompt lẫn schema; kiểm tra entity mơ hồ vẫn dùng toàn bộ candidate.
  - Dev: `scripts/experiments/answer_path/export_few_shot_pool.py` ghép `labels.jsonl` với `questions.jsonl` thành `<run>/few_shot_pool.jsonl`. Đường dẫn pool trong image do ticket 11 quyết.
  - Còn mở: các tham số mặc định (budget 4000, k=4, 20 candidate, 600 ký tự) là placeholder, đo ở ticket 11/12. Pool thật cần lượt gán nhãn đầy đủ của ticket 09.
