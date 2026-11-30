# 03: Guard và giao diện của package chuẩn hoá câu hỏi

Type: grilling
Status: resolved

## Question

Package `question_preprocessing` có giao diện gì, và guard cho câu viết lại kiểm những gì?

- Giao diện thuần (không import engine): ví dụ `apply_dictionary(text) -> DictResult`, `rewrite_prompt(text) -> str`, `accept_rewrite(raw, dict_text, llm_output) -> RewriteResult`; runtime truyền LLM vào từ ngoài. Bản ghi trả về giữ gì (câu gốc, câu sau từ điển, câu viết lại, câu cuối cùng, danh sách chỗ sửa có nguồn, lý do bỏ bản viết lại).
- Guard phải giữ nguyên: chữ số và biểu thức số, ngày / tháng / năm, mã (chữ + số), cụm viết hoa / trong ngoặc kép? So sánh theo dạng nào (multiset token số sau `fold`?).
- Vi phạm thì sao: bỏ bản viết lại và dùng câu sau từ điển (mặc định đề xuất), hay bỏ cả hai.
- Có dùng `contracts` hiện có (`OperationResult`, `InterpretationStatus`) hay chỉ dataclass riêng cho MVP.

## Answer

Chốt với driver (2026-11-14): package `src/datamate/question_preprocessing/` thuần (chỉ import `contracts`, `values`; LLM truyền từ runtime). Guard so sánh sau `fold`: (1) mọi token chứa chữ số của câu gốc phải còn đủ; (2) mọi cụm đã khớp tên riêng trong dữ liệu (runtime truyền vào dạng chuỗi) phải còn nguyên; (3) độ dài không quá 2 lần hoặc dưới 1/2 câu gốc. Vi phạm → dùng câu sau từ điển, ghi lý do. Dataclass riêng cho MVP, chưa dùng `OperationResult`. Triển khai: [12](12-prompt-viet-lai-va-guard.md).
