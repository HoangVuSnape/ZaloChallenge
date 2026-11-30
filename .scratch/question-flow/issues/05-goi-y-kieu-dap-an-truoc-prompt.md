# 05: Gợi ý kiểu đáp án trước prompt

Type: grilling
Status: resolved

## Question

Kiểu đáp án đoán trước (`question_shape.expected_answer_type`) đi vào prompt thế nào?

- Chỉ ghi một dòng gợi ý trong prompt, hay thu hẹp luôn enum `output` trong JSON schema (vd. `string` → `argmax`/`argmin`; `list` → `top_k`; `boolean` → `is_monotonic`/`compare`; `percent` → `share_of_total`/`compare`)? Thu hẹp sai thì model không thể ra đúng: chấp nhận rủi ro đó không?
- Regex trả `None` thì không gợi ý gì (giữ nguyên hành vi hiện tại).
- Regex đọc câu nào: câu gốc hay câu viết lại (regex đã có cả dạng teencode).
- Đây là thay đổi ở `query/` nhánh `feature/integrate-datamate-preprocessing`: ticket này chỉ quyết định, phần code vào ticket bàn giao 06.

## Answer

Chốt với driver (2026-11-14): chỉ thêm một dòng gợi ý "Câu hỏi cần đáp án kiểu X" khi `expected_answer_type` trả về một kiểu; không thu hẹp enum `output`. Regex đọc câu gốc. Triển khai: [14](14-goi-y-kieu-dap-an.md).
