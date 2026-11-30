# Query Classification Pipeline (DataMate 2026)

Bộ công cụ phân loại câu hỏi truy vấn dữ liệu kinh doanh phục vụ Zalo AI Challenge 2026.

## Cấu trúc thư mục

- `taxonomy.py`: Khai báo enum, dataclass và hợp đồng định dạng đáp án theo `Evaluation.md` và `rulebook.md`.
- `rule_classifier.py`: Bộ phân loại offline dựa trên hình thái học tiếng Việt, giải mã teencode và mẫu regex.
- `llm_classifier.py`: Client gọi API chuẩn OpenAI-compatible (OpenAI, OpenRouter, vLLM / Kaggle ngrok tunnel, DeepSeek).
- `pipeline.py`: Pipeline điều phối xử lý hàng loạt, streaming JSONL, auto-resume, thống kê và xuất báo cáo.

## Hướng dẫn nhanh

```bash
# 1. Chạy nhanh offline (rule-based) trên public_test:
uv run python scripts/classify_queries.py

# 2. Cắm API vào chạy ("tui cắm api vào chạy cho"):
uv run python scripts/classify_queries.py \
    --mode api \
    --endpoint https://<ngrok-tunnel>/v1 \
    --model qwen3-8b \
    --api-key-env VLLM_API_KEY \
    --concurrency 8

# 3. Chạy chế độ lai (tiết kiệm token):
uv run python scripts/classify_queries.py --mode hybrid
```

Xem tài liệu chi tiết tại: [docs/04_experiments/12_query_classification_pipeline_guide.md](../../../docs/04_experiments/12_query_classification_pipeline_guide.md).
