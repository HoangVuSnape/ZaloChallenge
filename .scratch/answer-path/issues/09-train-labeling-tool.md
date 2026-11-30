# 09: Công cụ gán nhãn metric query cho train

**What to build:** Công cụ dev (không phải code inference) tìm metric query đúng cho các câu train. Công cụ chạy từng query ứng viên qua `execute_metric_query` và chỉ giữ query nào ra đúng `answers.jsonl`. Câu không khớp được cờ lại, làm danh sách việc cần làm cho catalog hoặc gold.

**Blocked by:** 02

**Status:** claimed

- [ ] Mỗi câu train được đề xuất vài metric query bằng model API. Việc dùng API là hợp lệ vì công cụ chỉ nằm trong scripts dev, và model API không vào manifest (ADR 0002).
- [ ] So khớp đáp án theo đúng luật của `Evaluation.md`: chuẩn hoá chuỗi, chấp nhận alias, sai số số học.
- [ ] Chọn và ghi lại holdout theo business trước lần chạy đầu tiên, dùng lại holdout của Phase 1. Mọi câu thuộc business holdout bị loại khỏi pool few-shot.
- [ ] Câu không có query nào khớp được cờ lại, kèm nhóm lý do nghi ngờ: catalog thiếu, link thất bại, hoặc gold nghi sai.
- [ ] Output nằm trong vùng data không commit và có provenance (model, ngày, phiên bản catalog). Công cụ chạy lại được khi catalog đổi, và báo số câu khớp theo business và theo answer type.
- [ ] Không bao giờ đọc public test hay private test.

## Comments

- 2026-11-12: đã có tool `scripts/experiments/answer_path/label_train_queries.py` cùng test `scripts/experiments/tests/test_label_train_queries.py`.
  - Model mặc định là `anthropic/claude-sonnet-5-5` qua OpenRouter; key lấy từ `OPENROUTER_API_KEY` hoặc `.env`.
  - Mỗi câu nhận k = 3 ứng viên. Prompt gồm available catalog, entity candidate, các concept vắng mặt và `answer_schema`. Mỗi ứng viên chạy qua `execute_metric_query`, hoặc qua `check_absence` nếu là claim `unanswerable`.
  - So khớp đáp án theo `Evaluation.md`: chuẩn hoá chuỗi giữ dấu, alias, số làm tròn 2 chữ số, list theo thứ tự, table theo tên cột rồi so tập dòng.
  - Câu không khớp được cờ `catalog_missing`, `link_failed` hoặc `gold_suspect`.
  - Output nằm ở `data/derived/answer_path_labels/<run>/`: `provenance.json`, `proposals.jsonl` (prompt và response thô), `results.jsonl`, `labels.jsonl`, `flags.jsonl`, `summary.json` (đếm theo business và answer type).
  - `--reuse <run>` chạy lại proposal đã lưu mà không gọi API.
  - Chỉ đọc split có `answers.jsonl`.
- Holdout: theo quyết định của user, dùng lại 6 shop Phase 1 (biz_104, 113, 116, 117, 120, 129). Câu của các shop này vẫn được gán nhãn nhưng mang cờ `holdout: true`, nên pool few-shot phải loại chúng. Provenance ghi rõ holdout này đã retired, không còn là tập đánh giá mới: generator Phase 1 đã xử lý mọi câu train, và ticket 16 đã dùng data biz_117.
- Dry run với proposer giả trên biz_130 (8 câu) chạy hết đường ống. Chưa chạy thật vì máy chưa có API key; ticket vẫn ở trạng thái `claimed` cho tới lần chạy đầu.
- 2026-11-14: **ưu tiên cao, chạy ngay song song với ticket 17** (xem `docs/research/07_paper_research.md` mục 10 (nhánh `tuan/preprocessing`), D8). Mới có nhãn 10/3.000 câu (ticket 22), nên pool few-shot rỗng, calibrator (13) không fit được, và không biết catalog thiếu gì. Lượt chạy đầy đủ cho ra cùng lúc: `labels.jsonl` → pool few-shot (10, 49); `flags.jsonl` (`catalog_missing`, `gold_suspect`) → việc cho catalog và gold, xếp theo số câu. Không cần GPU. Lưu prompt/response API vào `training_code/` theo Docker guideline §8.
