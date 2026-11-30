# 38: Đặt ngưỡng calibrator thận trọng hơn, chọn theo shop bị giữ lại

**Type:** task
**Status:** done
**Blocked by:** 36 (đã resolved)
**Effort:** S (chỉ chạy script trên log có sẵn, không cần GPU)

## Vì sao

Calibrator hiện tại (`src/datamate/resources/answer_path/calibrator.json`) dùng `threshold: 0.5` cố định. Fit trên lượt chạy `20261113T133915Z-2a2b76ec-full-test-debt`, gồm 454 câu mẫu của 30 shop. Phần fit chỉ có 305 câu đã trả lời; holdout có 93 câu của vài shop. Con số "PA holdout 0.4731 → 0.5376" ở ticket 36 vì vậy có sai số lớn (cỡ ±0.1).

Bằng chứng ngưỡng 0.5 quá lạc quan khi đổi miền:

- Lượt train cho PA 0.52, public test chỉ 0.251 (map, ticket 32). Private có ngành và luật mới. Rulebook public đã dài hơn train 34 dòng (`docs/research/07_paper_research.md` §9.1, D7).
- Li ([2610.02267](https://arxiv.org/abs/2610.02267v1), dẫn ở `01_model_decision.md` §5.2): ngưỡng chọn trong mẫu nhắm tới tỉ lệ sai 5%, nhưng ra ngoài mẫu thì sai tới 17%.
- Deußer ([2609.37647](https://arxiv.org/abs/2609.37647)): ngưỡng 0.5 đặt sai chỗ, chỉnh lại ngưỡng cải thiện rõ.
- 07 §10.2 D7: ngưỡng nên chọn theo PA trên split theo shop, và có thể cao hơn 0.5.

## Cần làm

1. **Xác suất out-of-fold theo shop.** Trong `scripts/experiments/answer_path/fit_calibrator.py`, thêm leave-one-business-out (hoặc GroupKFold theo `business_id`) để mỗi câu train có một xác suất từ mô hình không thấy shop của nó. Giữ nguyên L2 và bộ đặc trưng của ticket 36.
2. **Quét ngưỡng 0.50 → 0.80, bước 0.025**, trên xác suất out-of-fold. Mỗi ngưỡng in ra: PA chung, tỉ lệ trả lời, số câu sai, và **PA theo từng shop**.
3. **Chọn ngưỡng theo luật chốt trước khi nhìn kết quả:** lấy ngưỡng làm cực đại **phân vị 25% của PA theo shop**, không dùng PA trung bình. Nếu hai ngưỡng hơn kém nhau dưới 0.01 thì lấy ngưỡng cao hơn. Ghi luật này vào `fitted_on.threshold_rule` trong `calibrator.json`.
4. **Sửa giá trị mặc định của `mean_logprob`.** Hiện `default: 0.0` mà log-prob luôn ≤ 0 với trọng số +1.21, nên câu **thiếu** log-prob lại được tính là tự tin nhất. Đặt default bằng trung bình log-prob trên tập fit, hoặc thêm đặc trưng `has_logprob` (`runtime/calibrator.py` đã hỗ trợ).
5. **Kiểm có log-prob trên đường nộp thật.** Lượt fit có log-prob đủ 454/454 câu. Cần xác nhận log của public shards (endpoint Kaggle) và của image vLLM 0.10.1.1 cũng có `mean_logprob` khác `None`.
6. (Nếu còn giờ) **Thử mô phỏng ngành mới:** giữ lại toàn bộ shop của một ngành, fit trên phần còn lại, rồi xem ngưỡng đã chọn còn giữ PA không. Đây là bản nhỏ của ticket 22.

## Không được làm

- Không dùng điểm public leaderboard (0.251) hay đáp án public để chọn **giá trị** ngưỡng. Con số đó chỉ là lý do để cần biên an toàn; giá trị ngưỡng phải ra từ luật ở bước 3 trên train.
- Không xem output public theo từng shop rồi chỉnh ngưỡng hay gate cho khớp (AGENTS.md: không tune trên public test).

## Tiêu chí xong

- [ ] Script in bảng quét ngưỡng (PA, tỉ lệ trả lời, số câu sai, P25 PA theo shop) và lưu vào `report` cạnh lượt fit.
- [ ] `calibrator.json` có ngưỡng mới, `fitted_on.threshold_rule` và `fitted_on.cv: "leave-one-business-out"`.
- [ ] Đã sửa default `mean_logprob` (hoặc thêm `has_logprob`), có test trong `tests/test_packaged_calibrator.py`: thiếu log-prob thì xác suất không được cao hơn khi có log-prob trung bình.
- [ ] Đã xác nhận `mean_logprob` có mặt trong log public shards; ghi kết quả vào Comments.
- [ ] `python -m unittest discover -s tests -t .` pass.
- [ ] Ghi vào Comments: ngưỡng cũ và mới, PA và tỉ lệ trả lời out-of-fold ở cả hai ngưỡng.

## Comments

- 2026-11-14: Mở ticket từ việc đọc lại `docs/research/` (07 §10.2 D7, 01 §5.2) và `calibrator.json` hiện tại.

- 2026-11-15: **thêm tín hiệu độ lạ của câu hỏi.**
  - `few_shot_top` là độ giống của few-shot gần nhất trong prompt. Trên 3.000 câu train: dưới 0,2 thì PA 0,36 và 19–22% câu đã trả lời bị sai; trên 0,6 thì PA 0,92–0,97 và chỉ 1–3% sai.
  - Calibrator cũ không có tín hiệu này. Private có ngành mới nên sẽ rơi vào vùng câu lạ nhiều hơn.
  - Làm:
    - ghi `signals.few_shot_top` trong `answer_question`;
    - fit lại trên lượt train 3.000 câu, xác suất out-of-fold theo shop (bước 1–3 ở trên);
    - so với calibrator cũ trên cùng các fold.

- 2026-11-15: **đã làm.**
  - `refit_calibrator.py`: xác suất out-of-fold theo shop, quét ngưỡng 0,50–0,80, chọn theo luật P25 PA từng shop.
  - Ngưỡng chọn được: **0,75**. Có `few_shot_top`; mặc định `mean_logprob` = −0,021.
  - Train OOF: PA 0,7493 so với 0,7487 của calibrator cũ; câu sai 140 so với 149.
  - Vùng câu lạ (`few_shot_top` < 0,2): câu sai 62 → 37.
  - Calibrator cũ chặn mọi đáp án `unanswerable`; calibrator mới giữ lại 15/69 câu, cả 15 đều đúng.
  - Đã đóng gói vào `src/datamate/resources/answer_path/calibrator.json`; test ở `tests/test_packaged_calibrator.py`.
- Đo bằng Qwen3-14B (OpenRouter) với pipeline mới trên 239 câu train (`data/derived/ticket42_44_probe`, các run `answer_path_eval/*-t42-44-s*`), so với lượt 8B cũ trên cùng câu. Nhóm gold `unanswerable` (70 câu): PA −0,20 → **+0,20** (đúng 15, sai 1).

- 2026-11-15: **đo hồi quy trên Kaggle** (Qwen3-8B, code mới, `data/derived/regression_sets/`).
  - 199 câu từng sai: đúng 29 / sai 104 / abstain 66 → +124 điểm.
  - Mẫu 200 câu từng đúng: đúng 194 / sai 0 / abstain 6 → ngoại suy −72 trên 2.396 câu.
  - **Ròng ước tính +52 điểm, PA 0,7323 → khoảng 0,750** (chưa tính 405 câu abstain cũ).
  - Ngưỡng calibrator: hạ 0,75 → 0,6 thì ở 199 câu từng sai thêm 6 câu được trả lời (−2 điểm), ở 200 câu từng đúng lấy lại 2 câu (khoảng +24 khi quy ra 2.396 câu). Ngoại suy từ 2 câu nên nhiễu lớn. Giữ 0,75 theo luật đã chốt, vì mục đích là chống lệch miền ở private; chỉ đổi khi người dùng quyết.

- 2026-11-15: **người dùng chốt giữ ngưỡng 0,75.** Không đổi `calibrator.json`.
