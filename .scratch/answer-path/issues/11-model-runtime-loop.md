# 11: Nối model thật và vòng chạy runtime

**What to build:** `predict.sh` chạy không cần đối số:

1. đọc danh sách câu hỏi;
2. dựng gold cho từng SME;
3. với mỗi câu, gọi model thật với decoding có ràng buộc, rồi ghi ngay vào submission và log.

Có deadline toàn cục cho cả lần chạy.

**Blocked by:** 10

**Status:** claimed

- [x] Adapter engine dùng structured output; backend chọn theo kết quả prototype.
- [x] `models/manifest.toml` có ít nhất một model ứng viên với đủ trường, và bộ kiểm tra lúc khởi động (ADR 0002) chạy được.
- [x] Vòng runtime ghi submission theo kiểu append + flush, mỗi câu một bản ghi log. Câu nào gặp exception thì abstain, các câu sau vẫn chạy tiếp.
- [x] Gần hết deadline thì các câu còn lại được abstain, không bỏ trống.
- [x] Decoding greedy, seed cố định. Tham số mặc định (model, trần `reasoning`, k, ngân sách token) đặt trong `predict.sh`.
- [x] Chạy offline hoàn toàn, không truy cập mạng.
- [x] Chạy được trên một SME train ở máy dev, có ghi lại số giây/câu đo được.

## Comments

- 2026-11-12: code xong, **chưa chạy** (chưa có weights trên máy dev, chưa test theo yêu cầu của user).
  - `src/datamate/engines/`: `manifest.py` (nạp `models/manifest.toml`, `verify_selection`: model tồn tại, `path` dưới `models/`, `sha256` của thư mục weights, `release_date` < 2026-10-26, licence permissive, tổng ≤ 15B; sai thì dừng) và `vllm_engine.py` (`VllmJsonModel`: greedy, seed cố định, guided decoding JSON schema, non-thinking, `generate`/`generate_many`/`count_tokens`; `vllm` import lazy vì nằm trong base image).
  - `models/manifest.toml`: `qwen3-14b` (chọn mặc định) và `qwen3-8b`, đều `candidate`. `revision` và `sha256` để trống nên start-up check **sẽ từ chối chạy** cho tới khi tải weights và điền hai trường đó.
  - `src/datamate/runtime/`: `build_sme_gold`, `run` (gom câu theo shop, dựng gold một lần, append + flush submission và `logs/question_logs.jsonl`, exception thì abstain, shop dựng gold lỗi thì abstain cả shop, còn dưới `reserve_s` thì abstain phần còn lại, `logs/run.json` có model và tham số). Thời gian dựng gold cộng vào `elapsed_ms` của câu đầu tiên của shop.
  - `__main__.py` + `predict.sh`: mọi tham số mặc định ghi tường minh trong `predict.sh` (k=1, budget 4000, deadline 20400 s, reserve 90 s, seed 0...). Few-shot pool và calibrator đọc từ `src/datamate/resources/answer_path/` nếu có, không có thì tắt.
  - Còn mở: điền revision/sha256, chạy trên một SME train ở máy GPU và ghi giây/câu; kiểm tra tham số `GuidedDecodingParams` với đúng bản vLLM của image (v0.10.1.1); test với model giả cho vòng runtime.
- 2026-11-13: tick 2 mục đã kiểm chứng. Append + flush, một log mỗi câu: harness oracle trên biz_130 ra 118 dòng submission = 118 log. Greedy/seed và mọi mặc định nằm trong `predict.sh`. Nhánh exception → abstain và nhánh deadline mới có code, chưa có test riêng. Manifest thiếu revision/sha256, chưa chạy offline với model thật, chưa đo giây/câu trên GPU: chưa tick.
- 2026-11-13 (sau): `tests/test_runtime_loop.py` với model giả và gold tổng hợp: một dòng submission + một log mỗi câu, đúng thứ tự shop; câu có exception thì abstain, câu sau vẫn chạy; shop dựng gold lỗi thì abstain cả shop; đồng hồ giả chứng minh gần deadline thì các câu còn lại abstain. Tick mục deadline. Còn mở: manifest, chạy offline thật, giây/câu trên GPU.
- 2026-11-16: manifest chọn `qwen3-8b` (`status = "selected"`), revision `b968826d9c46dd6066d109eabc6255188de91218` (HF, 2025-07-26), weights tải đủ 15 file, kích thước khớp HF; sha256 thư mục `491148d7…` (sau khi sửa thứ tự hash, xem ticket 17). `verify_selection` qua trên Windows và trong image. Tick mục manifest. Còn mở: chạy trên GPU, giây/câu.
- 2026-11-16: chạy thật trên RTX 5090 trong image với `--network none` (chi tiết ở ticket 17): `biz_101` 40 câu, trung vị 2,5 s/câu, load model 79 s. Tick: adapter structured output (vLLM guided decoding chạy thật), chạy offline, giây/câu. Hai lỗi chỉ lộ ra trên GPU đã sửa: numpy 2.5 làm hỏng numba của vLLM; `RunSettings.record()` deep-copy model.
