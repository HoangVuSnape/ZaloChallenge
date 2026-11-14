# 32: Giảm câu sai: chặn `unanswerable` yếu và đóng gói calibrator

**What to build:** Public test được PA 0.211, ước tính khoảng 487 câu đúng và 276 câu sai. Trên train, cùng pipeline được 0.522. Hai nguồn mất điểm có thể sửa mà không cần đổi gold:

1. `unanswerable` gần như luôn sai. Trên train chỉ đúng 4/21 lần. Trên public, pipeline trả 54 lần, riêng dev_012 (sổ sửa xe) có 29/50 câu.
2. Lần chạy public không có calibrator (`calibrator: null`), nên mọi đáp án đều được nộp. Code calibrator và `fit_calibrator.py` đã có (ticket 13) nhưng chưa fit trên output model thật.

Việc cần làm:
- Fit calibrator trên run train dùng qwen3-8b thật, chia validation theo business (holdout).
- Đóng gói `src/datamate/resources/answer_path/calibrator.json` nếu PA trên holdout tăng.
- `unanswerable` chỉ được trả khi calibrator giữ lại. Nếu không đủ chắc thì chuyển thành abstain.

**Phạm vi:** fit chỉ trên train. Không đọc đáp án public. Không đổi gold hay metric.

**Blocked by:** None

**Status:** resolved

- [x] Re-score offline trên run train `20261113T133915Z-2a2b76ec-full-test-debt`: PA trước và sau khi chuyển `unanswerable` thành abstain, và khi bật calibrator.
- [x] Đóng gói calibrator.json (kèm `fitted_on`), có test load.
- [x] Báo PA trên holdout trước và sau.

## Comments

- 2026-11-14: mở ticket sau khi nộp public được 0.211.
- 2026-11-14: fit `fit_calibrator.py` trên run train qwen3-8b thật. Tập fit là 305 câu đã trả lời của các business non-holdout.
  - Holdout: PA 0.4731 → 0.5376 (giữ 72/78 câu).
  - Cả train: base 0.522; chuyển unanswerable thành abstain được 0.5507; bật calibrator cũng được 0.5507.
  - Calibrator thực tế chỉ loại `unanswerable`: mọi câu unanswerable có p khoảng 0.37–0.41, các câu còn lại đều > 0.5.
  - Hệ quả: các tín hiệu hiện có (link_score, mean_logprob, regex) không tách được đáp án number/percent sai khỏi đáp án đúng. Muốn giảm câu sai thường thì cần tín hiệu mới (vd. gold có bind đủ nguồn không, k>1 đồng thuận).
- 2026-11-14: đóng gói `src/datamate/resources/answer_path/calibrator.json` (predict.sh tự load qua `--calibrator`). Test: `tests/test_packaged_calibrator.py`.
  - `public_shards calibrate`: áp calibrator offline lên `merged/` → `merged_calibrated/`. Không gọi model.
  - Public: 54 unanswerable chuyển thành abstain (291 abstain). Chưa nộp nên chưa có điểm public.
- 2026-11-14: nộp `merged_calibrated`, được public PA **0.251** (trước đó 0.211, tăng 0.040). Suy ra trong 54 câu unanswerable có khoảng 47 sai và 7 đúng (13% đúng, train là 19%). Chỉ dùng để xác nhận, không fit gì theo điểm này.
