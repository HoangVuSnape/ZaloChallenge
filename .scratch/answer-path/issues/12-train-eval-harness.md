# 12: Harness đánh giá trên train

**What to build:** Một lệnh dev chạy đường trả lời trên tập train. Lệnh báo PA và các chỉ số tách theo tầng, để biết lỗi nằm ở LLM, linking, compiler hay abstain.

**Blocked by:** 11

**Status:** resolved

- [x] Báo PA, tỉ lệ trả lời, số abstain theo từng lý do, số câu `unanswerable` đúng và sai.
- [x] Báo hai accuracy riêng:
  - accuracy của metric query, so với nhãn của ticket 09;
  - accuracy của compiler khi được đưa metric query đúng.
- [x] Báo số giây/câu (p50, p95, max) và thời gian load model.
- [x] Báo riêng kết quả trên holdout theo business.
- [x] Ghi kết quả vào vùng data không commit, kèm fingerprint gồm model, tham số và phiên bản catalog.

## Comments

- 2026-11-12: code xong, **chưa chạy**. `scripts/experiments/answer_path/eval_train.py` gọi đúng `datamate.runtime.run` của predict.sh trên train.
  - `--model oracle`: trả nhãn metric query của ticket 09 (không cần GPU) để cô lập linking, compiler, formatter; `--model <tên manifest>`: nạp model thật.
  - Báo PA, tỉ lệ trả lời, abstain theo lý do, `unanswerable` đúng/sai, PA trước calibrator, accuracy metric query so với nhãn (bỏ `reasoning`), accuracy compiler (chạy lại nhãn trên gold hiện tại), giây/câu p50/p95/max, thời gian load model; tách all / non-holdout / holdout.
  - Output `data/derived/answer_path_eval/<run>/`: `result/`, `metrics.json`, `questions.jsonl` (đầu vào của fit calibrator), `fingerprint.json` (model, tham số, sha256 catalog).
- 2026-11-13: đã chạy `--model oracle` trên biz_130 (118 câu: 10 đúng, 0 sai, accuracy compiler và metric query 1.0); `metrics.json`, `questions.jsonl`, `fingerprint.json` sinh đúng. Đủ cả 5 tiêu chí. Thời gian load model thật sẽ có ở lần chạy GPU đầu tiên.
