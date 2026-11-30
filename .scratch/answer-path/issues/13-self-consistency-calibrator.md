# 13: Self-consistency và calibrator (soft abstain)

**What to build:** Chỉ trả lời khi xác suất đúng đã hiệu chỉnh lớn hơn 0.5. Xác suất này đến từ hai nguồn:

- k lần sinh tất định có đa dạng hoá, bỏ phiếu theo kết quả thực thi;
- một calibrator fit trên train.

**Blocked by:** 12

**Status:** claimed

- [x] k lần sinh vẫn dùng greedy; đa dạng hoá bằng hoán vị few-shot hoặc biến thể của câu đã chuẩn hoá. Bỏ phiếu theo đáp án thực thi. k là tham số, k=1 nghĩa là tắt.
- [ ] Calibrator logistic/Platt dùng các tín hiệu: độ đồng thuận, điểm link, log-prob, và regex classifier có đồng ý hay không. Fit trên train, validation chia theo business. Hệ số đóng gói tĩnh.
- [ ] Ngưỡng P > 0.5. Có biểu đồ hoặc bảng reliability trên holdout.
- [ ] Harness của ticket 12 báo PA trước và sau khi bật, cùng chi phí giây/câu.

## Comments

- 2026-11-12: code xong, **chưa fit, chưa chạy**.
  - `answer_question(k=...)`: tối đa k lượt greedy; biến thể lẻ đọc câu thô khi có câu đã chuẩn hoá khác, few-shot xoay vòng thứ tự (`build_context(variant=)`); prompt trùng chỉ sinh một lần. Bỏ phiếu theo kết quả thực thi; `thinking` là list theo thứ tự gọi khi có nhiều lượt; `log["signals"]` = agreement, variants, link_score, mean_logprob, answer_type.
  - `src/datamate/runtime/calibrator.py`: logistic, hệ số đọc từ JSON tĩnh; không có file thì tắt (không có hệ số giả). Runtime đổi đáp án có P ≤ 0.5 thành abstain, log giữ `answer_raw` và `calibrated_p`.
  - `scripts/experiments/answer_path/fit_calibrator.py`: IRLS có L2 trên câu đã trả lời của business non-holdout; bảng reliability và PA trước/sau trên holdout.
  - Tín hiệu "regex classifier đồng ý" chưa có: repo không có bộ phân loại regex nào trong `src/`. Còn mở cùng việc fit thật.
  - Mặc định `predict.sh` là k=1 cho tới khi harness đo được lợi ích.
- 2026-11-13: test với model giả (`tests/test_runtime_loop.py`): k=1 tắt, prompt trùng chỉ sinh một lần, bỏ phiếu theo đáp án thực thi (agreement 2/3), lượt hỏng không bầu, biến thể lẻ đọc câu thô; calibrator đổi đáp án P ≤ 0.5 thành abstain và giữ `answer_raw`. Tick mục k lần sinh.
  - Thêm tín hiệu regex: `src/datamate/query/question_shape.py` đoán answer type từ cách hỏi (không phải fast path, chỉ là tín hiệu). `signals` có `regex_agrees` / `regex_disagrees`; `fit_calibrator.py` dùng cả hai. Đo trên train (chỉ đọc, không fit): phủ 91.3% câu, đúng 93.3% khi có ý kiến. Mục calibrator chưa tick vì chưa fit (cần output model thật).
- 2026-11-13 (rà hạn chế): sau khi `enum` chặn bịa cột và bịa giá trị, lỗi chính còn lại dự kiến là **chọn sai measure mà query vẫn hợp lệ** ("bán được bao nhiêu": `so_luong_ban` / `doanh_thu` / `so_don`). Validator không bắt được; chỉ calibrator chặn được. Tín hiệu regex chủ yếu bắt sai **kiểu** đáp án, không bắt sai measure cùng kiểu number. Khi fit trên output model thật, báo riêng tỉ lệ sai do nhầm measure. Mặc định k=1 nên chưa có tín hiệu đồng thuận.
- 2026-11-14: **calibrator này thay hẳn decision model** (xem `docs/research/07_paper_research.md` mục 10 (nhánh `tuan/preprocessing`), D2). Không có model gate riêng trong image, nên đây là chỗ duy nhất chặn lỗi "chọn nhầm measure mà query vẫn hợp lệ".
  - Ngưỡng chọn theo **PA** trên split theo shop (không theo accuracy), có thể cao hơn 0,5: private có ngành mới, calibrator fit trên train sẽ lạc quan.
  - Dữ liệu fit lấy từ lượt `eval_train` với model thật (ticket 17) cộng nhãn ticket 09.
  - Bật k = 3 nếu giây/câu đo ở ticket 17 cho phép (ngân sách ~43 s/câu gồm nạp model).
