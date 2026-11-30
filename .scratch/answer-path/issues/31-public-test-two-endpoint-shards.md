# 31: Chạy public test trên 2 endpoint Kaggle song song rồi gộp kết quả

**What to build:** Một tool dev trong `scripts/experiments/answer_path/public_shards.py` gồm 3 lệnh:

1. `split`: tách `data/public_test/public_test` (1000 câu, 14 shop) thành 2 shard cân bằng số câu. Tách **theo business_id** để mỗi shop chỉ build gold một lần. Mỗi shard là một thư mục có cấu trúc giống `/data` (`questions.jsonl`, `rulebook.md`, `calendar.csv`, `data/<shop>`), đặt dưới `data/derived/public_test_shards/`.
2. `run`: chạy pipeline thật (`datamate.runtime.run`, giống `predict.sh`) trên một shard, gọi model qua endpoint OpenAI-compatible (ngrok của từng acc Kaggle). Mỗi terminal chạy một shard với một endpoint.
3. `merge`: gộp `submission.jsonl` và log của 2 shard thành 1 file, giữ thứ tự `questions.jsonl` gốc, bỏ trùng id, báo id còn thiếu.

**Phạm vi:** chỉ `scripts/experiments/`. Không đụng `src/`, không đổi `predict.sh`. Output nằm dưới `data/derived/` (không commit). Public test không có đáp án: tool chỉ sinh submission, không chấm điểm và không fit gì trên public test.

**Blocked by:** None

**Status:** resolved

- [x] `split` cân bằng 2 shard, ghi `SHARDS.json` (shop và số câu của từng shard).
- [x] `run --shard N --endpoint URL` chạy được (dry-run qua fake server), mỗi attempt có cấu trúc giống eval: `result/`, `run.log`, `progress.log`, `traces/<id>.json` (SQL + output), `fingerprint.json`, `stage_report.json` (không chấm).
- [x] `merge` ra `merged/submission.jsonl` đủ 1000 id (hoặc báo id thiếu).
- [x] Test cho `split` và `merge` trong `scripts/experiments/tests/`.

## Comments

- 2026-11-14: user cần chạy public test trên 2 host Kaggle (2 acc, 2 domain ngrok) ở 2 terminal rồi gộp lại.
- 2026-11-14: đã tách public test: shard 1 = 491 câu (dev_002, 003, 004, 005, 007, 009, 013), shard 2 = 509 câu (dev_001, 006, 008, 010, 011, 012, 014). `split`/`merge` có test (`test_public_shards`). `run` chưa chạy thử đầu-cuối vì endpoint đang offline; pool few-shot mặc định lấy run nhãn train mới nhất vì `src/datamate/resources/answer_path/few_shot_pool.jsonl` chưa có.
- 2026-11-14: thêm run.log / progress.log / traces / fingerprint / stage_report cho `run`. `Tracer` nhận `scorer=None` (public test): `failed_at` = `answered` hoặc stage abstain, `points` = null. Dry-run 2 câu shard 1 qua `fake_openai_server` ra đủ file. Chưa chạy với endpoint thật.
- 2026-11-14: lần chạy thật đầu tiên (code cũ): shard 1 có 72 câu; shard 2 có 347 câu, trong đó 248 abstain do build gold của dev_001/006/012 bị KeyboardInterrupt. Sửa: `answered_ids` không tính abstain có stage `gold_build` (chạy lại sẽ hỏi lại); deadline vô hạn đổi thành 30 ngày để run.json không chứa `Infinity` (cũng sửa trong eval_train).
- 2026-11-14: notebook host: ô keep-alive tự tắt ngrok + vLLM khi đã phục vụ request và rảnh IDLE_STOP_MIN=15 phút (đọc /metrics của vLLM).
