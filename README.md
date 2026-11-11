# DataMate — Zalo AI Challenge 2026 (`Team_TVD`)

Giải pháp **Hybrid Neuro-Symbolic Data Analyst** cho bài toán **Zalo AI Challenge 2026: DataMate** của đội **Team_TVD**.

- **Docker image tag**: `zaic2026_datamate_team_tvd:final`
- **Model Registry**: [`models/manifest.toml`](models/manifest.toml) (`Qwen/Qwen3-8B` mặc định 8.19B hoặc `Qwen/Qwen3-14B` 14.8B; đều Apache-2.0, release `2025-04-29 < 2026-10-26`, tổng active `<= 15.0B`).

## 1. Kiến trúc hệ thống
1. **Stage 0 — Hybrid Data Lakehouse & Entity Linking** (`src/data_prep/`):
   - Nạp tự động `.xlsx`, `.csv`, `.sqlite`/`.db` qua `BusinessDataLoader`.
   - Chuẩn hóa ngày (tự suy luận `DMY`/`MDY` theo cột, phát hiện ambiguous dates), số kiểu Việt Nam (bao gồm âm hậu tố `15.000-`), trạng thái đơn hàng và bảng `AGGREGATE_REPORT` tách biệt khỏi chi tiết qua `DataCleaner` (`src/data_prep/cleaner.py`).
   - Lưu Parquet + DuckDB views (`v_sales`, `v_returns`, `v_ledger`, ...) và kiểm toán invariants (`DataQualityAuditor`).
   - Liên kết thực thể tiếng Việt không dấu/gõ tắt (`EntityLinker`) & chuẩn hóa an toàn câu hỏi giữ nguyên mã sản phẩm (`safe_preprocess_question`).
2. **Stage 1 — Teacher Trace Distillation & Sandbox Verification** (`src/data_prep/`):
   - Sinh chuỗi suy luận + code Python (`generate_traces.py`) hỗ trợ Gemini / OpenRouter / OpenAI.
   - Thực thi kiểm chứng trong sandbox DuckDB + Pandas + Âm lịch offline và chấm khớp 100% đáp án chuẩn qua `validate_traces.py`.
   - Đóng gói SFT dataset định dạng ChatML + `<think>...</think>` tách rời hoàn toàn theo `business_id` (`build_dataset.py`, zero shop leakage).
3. **Stage 2 — QLoRA Fine-Tuning & Merge Export** (`src/training/train.py`, `training_code/`):
   - Huấn luyện QLoRA và gộp trọng số 16-bit BF16 vào `models/datamate-qwen3-8b` để phục vụ vLLM offline (`training_code/train.sh`).
4. **Stage 3 — Offline vLLM + Sandbox + Abstain Consensus** (`src/inference/`):
   - Suy luận nội bộ bằng `RulebookParser`, `ShopCardBuilder`, `TextGenerator` (`VllmEngine` / `TransformersEngine`), `PythonSandbox`, `AbstainDecisionEngine`, và chuẩn hóa output theo đúng spec chấm điểm (`formatter.py`, `scoring.py`).
   - Ghi nhận kết quả theo từng dòng vào `/result/submission.jsonl` và full reasoning log vào `/result/logs/<id>.json`.

## 2. Chạy kiểm thử cục bộ
```bash
pip install -r requirements.txt
pytest tests/ -v
```

## 3. Tạo dữ liệu Stage 1 & Huấn luyện Stage 2 (Cloud GPU)
```bash
# Tạo file .env từ .env.example và điền GEMINI_API_KEY hoặc OPENROUTER_API_KEY
python scripts/run_stage1_datagen.py

# Trên Cloud GPU Linux (A100 / L4 / 2x RTX 5090):
pip install -r training_code/requirements.txt
bash training_code/train.sh
```

## 4. Đóng gói & Chạy Docker chấm điểm offline (`Team_TVD`)
```bash
# Build image (khi đã có weights trong models/datamate-qwen3-8b/)
docker build -t zaic2026_datamate_team_tvd:final .

# Chạy container hoàn toàn offline theo chuẩn BTC
docker run --rm --gpus all --network none \
  -v "$(pwd)/public_test:/data:ro" \
  -v "$(pwd)/result:/result" \
  zaic2026_datamate_team_tvd:final
```
