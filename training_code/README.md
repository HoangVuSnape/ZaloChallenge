# Training Code & Reproducibility Guide — Team_TVD

Thư mục này chứa toàn bộ mã nguồn, cấu hình và tài liệu tái lập quá trình huấn luyện mô hình cho **Team_TVD** tại Zalo AI Challenge 2026 (DataMate).

## 1. Kiến trúc tổng thể
- **Stage 0 (Hybrid Lakehouse + Rulebook + Entity Linking)**:
  - Chuẩn hóa `.xlsx` / `.csv` / `.sqlite` vào DuckDB + Parquet (`src/data_prep/cleaner.py`, `src/data_prep/lakehouse.py`).
  - Tự động suy luận DMY/MDY theo từng cột ngày, phân lập sheet báo cáo tổng hợp (`AGGREGATE_REPORT`) khỏi hợp nhất bảng chi tiết, phát hiện số âm hậu tố (`15.000-`) và liên kết thực thể tiếng Việt (`src/data_prep/entity_linker.py`).
- **Stage 1 (Teacher Trace Distillation + Sandbox Verification)**:
  - Tạo SFT traces bằng Gemini / OpenRouter / OpenAI (`scripts/run_stage1_datagen.py` -> `src/data_prep/generate_traces.py`).
  - Mọi trace đều phải thực thi lại thành công và khớp ground truth trong sandbox offline (`src/data_prep/validate_traces.py`, dùng `PythonSandbox` + `compare_answers`).
  - Chia `train` và `val` tách rời hoàn toàn theo `business_id` (`src/data_prep/build_dataset.py`) nhằm tránh shop leakage.
- **Stage 2 (QLoRA Fine-Tuning & Merge Export)**:
  - Base model mặc định: `Qwen/Qwen3-8B` (8.19B params, Apache-2.0, release 2025-04-29). Phương án dự phòng dung lượng cao: `Qwen/Qwen3-14B` (14.8B <= 15B limit).
  - Huấn luyện QLoRA với định dạng ChatML + `<think>...</think>` reasoning block và export weights 16-bit BF16 cho vLLM offline (`src/training/train.py --merge-export`).

## 2. Quy trình chạy tái lập
```bash
# 1. Cài đặt môi trường training (Cloud GPU Linux)
pip install -r training_code/requirements.txt

# 2. Thiết lập API key tạo trace Stage 1 trong .env (copy từ .env.example)
python3 scripts/run_stage1_datagen.py

# 3. Copy / tạo dataset train & val rồi huấn luyện + merge checkpoint vào models/datamate-qwen3-8b
bash training_code/train.sh
```

## 3. Kiểm tra toàn vẹn dữ liệu & trọng số
- File `training_code/data_manifest.json` ghi lại đường dẫn, số lượng bản ghi và mã băm SHA-256 của dataset huấn luyện.
- File `models/manifest.toml` kiểm soát tổng tham số active `<= 15.0B`, ngày phát hành `< 2026-10-26`, và mã băm SHA-256 của weights trước khi suy luận offline.
