---
id: "01_qwen3_8b_fincot_vn_compliance"
title: "Compliance review: Qwen3-8B-FinCoT-VN"
category: "research"
status: "review"
last_updated: "2026-11-13"
author: "Copilot"
model: "Copilot SDK in VS Code"
role: "Model Compliance Review"
tags:
  - datamate
  - qwen
  - model-selection
---

# Compliance review: `nmihtrug/Qwen3-8B-FinCoT-VN`

## Kết luận

Model này **chưa có bằng chứng vi phạm hard constraint**, và đạt các điều kiện
đã xác minh:

- public release trước hạn 26/10/2026;
- license được khai báo là Apache-2.0;
- 8.19B parameters, dưới giới hạn 15B nếu chạy một mình.

Tuy nhiên, model **chưa được clear hoàn toàn** để đưa vào submission. Cần xác
minh offline loading và nguồn dữ liệu fine-tuning. Ngoài ra, model card khuyến
nghị sampling thay vì greedy decoding, có thể xung đột với yêu cầu
determinism của DataMate.

## Đối chiếu constraint

| Điều kiện | Kết quả | Bằng chứng / việc còn thiếu |
|---|---|---|
| Release trước 26/10/2026 | **Đạt** | Hugging Face commits API ghi commit đầu tiên ngày 15/04/2026 |
| License permissive | **Đạt theo model card** | Model card khai báo Apache-2.0; cần lưu license cùng weights khi đóng gói |
| ≤15B parameters | **Đạt nếu chạy riêng** | Safetensors metadata: 8,190,735,360 parameters (~8.19B) |
| Offline inference | **Chưa xác minh** | Ví dụ dùng `from_pretrained`; phải bundle weights/tokenizer/dependencies và chạy khi network disabled |
| Không dùng public/private answers để train | **Chưa xác minh** | Model card chỉ nói fine-tune trên tác vụ financial reasoning/code-generation, không có dataset manifest hoặc tuyên bố loại trừ DataMate test |
| Deterministic rerun | **Rủi ro** | Model card khuyến nghị sampling và không khuyến nghị greedy; cần benchmark với decoding cố định |
| Tiếng Việt | **Có tín hiệu phù hợp** | Tên và model card mô tả Vietnamese financial reasoning, nhưng vẫn cần benchmark trên train/synthetic data |

## Nguồn primary

1. Model card: <https://huggingface.co/nmihtrug/Qwen3-8B-FinCoT-VN/raw/main/README.md>
   - metadata/license: lines 1–7;
   - mô tả fine-tuning: lines 10–11;
   - loading examples: lines 51–63;
   - decoding recommendation: lines 130–133 và 326–332.
2. Hugging Face commits API:
   <https://huggingface.co/api/models/nmihtrug/Qwen3-8B-FinCoT-VN/commits/main>
3. Hugging Face safetensors metadata:
   <https://huggingface.co/api/models/nmihtrug/Qwen3-8B-FinCoT-VN?expand%5B%5D=safetensors>
4. Hugging Face repository tree:
   <https://huggingface.co/api/models/nmihtrug/Qwen3-8B-FinCoT-VN/tree/main?recursive=true>
5. Linked Qwen license:
   <https://huggingface.co/Qwen/Qwen3-8B/raw/main/LICENSE>
6. Competition rules:
   [Rule_submission.md](../00_reviews/Rule_submission.md), mục Technical requirements.

## Việc phải làm trước khi shortlist

1. Tải toàn bộ model/tokenizer trước, sau đó chạy một test process với network
   disabled; không cho phép lazy download.
2. Ghi revision/commit và license vào model manifest của submission.
3. Hỏi/kiểm tra provenance của fine-tuning; nếu không chứng minh được không dùng
   public/private DataMate answers, đánh dấu `unverified`.
4. Benchmark metric-query JSON validity, answer correctness, abstention,
   latency, VRAM và hai lần chạy deterministic trên train/holdout/synthetic.
5. Tính tổng parameters của toàn bộ inference stack, không chỉ model này.

> [!INFO] **Agent Attribution**
> Review này được tổng hợp bởi **Copilot (Copilot SDK in VS Code)** ngày 2026-11-13 từ model card, Hugging Face API/repository và luật chính thức của DataMate.
