# 52: Gom kết quả train/public test cuối vào `data/data_archirve_final/` để lưu trên Hugging Face

**What to build:** Một thư mục lưu trữ duy nhất, chỉ lưu trên HF (không commit git), gồm kết quả chạy cuối của train (3000 câu) và public test (1000 câu), cùng dữ liệu phụ trợ (zip gốc, DuckDB gold, phân loại câu hỏi). Có `README.md` giải thích từng thư mục, model, ngày chạy, PA, commit.

**Phạm vi:** chỉ di chuyển file dưới `data/` (vốn đã bị `.gitignore`), thêm dòng ignore tường minh. Không đụng `src/`, `predict.sh`.

**Acceptance criteria:**
- [x] `train/` = `data/derived/train_shards` (merged, merged_calibrated, EVAL_REPORT.json, shard traces).
- [x] `public_test/` = `data/derived/public_test_shards_v2` (bản nộp PA 0,335).
- [x] `data_classification/`, `datazip/`, `duckdb/` chuyển vào.
- [x] `.gitignore` có dòng `/data/data_archirve_final/`.
- [x] `README.md` giải thích thư mục.
- [ ] Upload lên HF dataset repo private (người làm).

**Lưu ý:** script dev đọc đường dẫn cũ (`build_sft_data.py`, `refit_calibrator.py`, `sql_probe.py`, `tracer_web.py`, `train_shards.py`, notebook 06, `materialize_gold_duckdb.py`) sẽ không thấy dữ liệu nữa cho tới khi trỏ lại hoặc chuyển ngược.

**Ghi chú:**
- 2026-12-01: user chuyển `private_test.zip`, `private_test_v2.zip` vào `datazip/` (bỏ bản `public_test.zip` trùng ở gốc). Tạo dataset repo private `zaic2026-tvd/datamate-final-results` và upload bằng `hf upload-large-folder`.
- 2026-12-01: user yêu cầu move (dữ liệu chưa commit). Lượt Docker cuối trên vast.ai (662 trả lời / 338 abstain) không có bản local nên không có trong archive.
