# 04: Prototype prompt viết lại câu

Type: prototype
Status: resolved
Blocked by: 03

## Question

Prompt viết lại câu cho Qwen3 (cùng họ model sẽ ship) trông thế nào và cho ra gì?

Làm một bản thô: prompt ngắn, output một dòng câu (hoặc JSON `{"question": ...}` nếu cần schema), tắt suy nghĩ, nhiệt độ 0. Chạy lúc dev trên một mẫu train (vd. bộ smoke20 + 100 câu ngẫu nhiên, không public test) qua model API lúc dev (ADR 0002) hoặc vLLM local nếu có GPU, rồi đặt cạnh `normalized_question` tham chiếu và kết quả guard (ticket 03). Driver xem và chốt prompt, số token tối đa, xử lý câu đã chuẩn (trả nguyên văn).

## Answer

Gộp vào triển khai: prompt viết lại nằm trong [12](12-prompt-viet-lai-va-guard.md); driver xem mẫu output khi chạy [16](16-eval-train-va-bat-mac-dinh.md) thay cho một prototype riêng (hạn 16/11).
