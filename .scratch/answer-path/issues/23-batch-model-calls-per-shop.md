# 23: Gom lời gọi model theo shop để tận dụng batch của vLLM

**What to build:** Hiện `runtime/loop.py` xử lý từng câu một: link → context → gọi model → execute, nên mỗi lần chỉ có một request tới model. Đo được khoảng 17–25 s mỗi câu cho ~165 token đầu ra (prompt ~3.900 token). Tách `answer_question` thành hai pha: (a) link + context + dựng prompt/schema cho cả shop, (b) một lần `generate_many` cho toàn bộ prompt của shop, rồi (c) execute và ghi submission theo từng câu. Giữ nguyên yêu cầu ghi ngay sau khi có đáp án (append + flush) và deadline toàn cục.

**Phạm vi code (không chỉ scripts):**
- `src/datamate/query/answer.py` — `answer_question` (tách pha, `_generate` đã có nhánh `generate_many`)
- `src/datamate/runtime/loop.py` — `run`, vòng theo shop
- `src/datamate/engines/vllm_engine.py` — `generate_many` (đã có, cần kiểm tra batch)
- `scripts/experiments/answer_path/eval_train.py` — chỉ là nơi gọi `run`, đổi theo
- Test trong `tests/` phải chạy lại (đặc biệt test ghi submission, deadline, abstain khi lỗi)

**Blocked by:** 11 (vòng runtime đang ở trạng thái claimed)

**Status:** needs-triage

- [ ] Hai pha `answer_question` cho ra cùng kết quả như đường cũ trên smoke20 (cùng `answer`, cùng `failed_at`), kiểm tra bằng `compare_runs`.
- [ ] Ghi submission theo shop vẫn append + flush; câu lỗi exception vẫn abstain, các câu sau vẫn chạy.
- [ ] Deadline: nếu batch của shop không kịp, các câu chưa xong được abstain, không bỏ trống.
- [ ] Đo giây/câu trước và sau trên cùng bộ smoke20; ghi số vào Comments.
- [ ] Kiểm tra greedy + seed có giữ determinism khi batch (chạy hai lần, so sánh output).
- [ ] `python -m unittest discover -s tests -t .` pass; `tests/test_import_boundaries.py` pass.

## Comments

- 2026-11-13: mở ticket từ khảo sát. Số đo: `stage_report.json` của run `20261113T143626Z-af50b86a-raw-fix2`, `model` ~20 s/câu trung bình.
- 2026-11-14: ưu tiên hạ xuống dưới (sau các ticket 33-36); việc tối ưu batch vLLM chỉ thực hiện sau khi độ chính xác và PA của harness đã được nâng cao.
