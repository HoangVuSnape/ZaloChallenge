# 09: Công cụ gán nhãn metric query cho train

**What to build:** Công cụ dev (không phải code inference) tìm metric query đúng cho các câu train. Công cụ chạy từng query ứng viên qua `execute_metric_query` và chỉ giữ query nào ra đúng `answers.jsonl`. Câu không khớp được cờ lại, làm danh sách việc cần làm cho catalog hoặc gold.

**Blocked by:** 02

**Status:** ready-for-agent

- [ ] Mỗi câu train được đề xuất vài metric query bằng model API. Việc dùng API là hợp lệ vì công cụ chỉ nằm trong scripts dev, và model API không vào manifest (ADR 0002).
- [ ] So khớp đáp án theo đúng luật của `Evaluation.md`: chuẩn hoá chuỗi, chấp nhận alias, sai số số học.
- [ ] Chọn và ghi lại holdout theo business trước lần chạy đầu tiên, dùng lại holdout của Phase 1. Mọi câu thuộc business holdout bị loại khỏi pool few-shot.
- [ ] Câu không có query nào khớp được cờ lại, kèm nhóm lý do nghi ngờ: catalog thiếu, link thất bại, hoặc gold nghi sai.
- [ ] Output nằm trong vùng data không commit và có provenance (model, ngày, phiên bản catalog). Công cụ chạy lại được khi catalog đổi, và báo số câu khớp theo business và theo answer type.
- [ ] Không bao giờ đọc public test hay private test.
