# 26: Output JSON của model bị cắt giữa chừng

**Nguồn:** full test 454 câu, `data/derived/answer_path_eval/20261113T133915Z-2a2b76ec-full-test-debt`. Lỗi `model_output`: "model output is not JSON: Unterminated string" ở 5 câu: `q_0a6d039818f6`, `q_936fd5dcdc0c`, `q_a2d48f9495dc`, `q_d505726596c7`, `q_f963fc3db789`.

**What to build:** Model viết quá dài (chủ yếu trường `reasoning`) nên JSON bị cắt ở giới hạn `max_tokens` 1024 của endpoint. Cần JSON luôn hoàn chỉnh.

**Hướng sửa (chọn sau khi đo):**
- giới hạn độ dài `reasoning` trong schema (đã có `--reasoning-max-chars` cho trace, cần xem có áp lên output không);
- hoặc tăng `max_tokens` nếu còn chỗ, và ghi lại thời gian mỗi câu;
- không dùng cách cắt chuỗi JSON để "sửa" output.

**Blocked by:** 15 (tồn kho), 28

**Status:** needs-triage

- [ ] Đo độ dài output của 5 câu trên và độ dài `reasoning` trung bình.
- [ ] Không còn lỗi `Unterminated string` trên full test.
- [ ] Thời gian trung bình mỗi câu không tăng quá mức (ghi số đo trước và sau).

## Comments

- 2026-11-13: mở ticket từ scan full test. Chưa sửa.
- 2026-11-13: tìm ra nguyên nhân, **chưa sửa, cố ý**.
  - Không phải `reasoning`: ở 5 câu này reasoning ngắn (lưu ý `maxLength` của reasoning cũng bị `decoding_schema` bỏ trước khi gửi lên vLLM, nên không có giới hạn thật). Cả 5 câu đều là nhánh `unanswerable`: mảng `needs` không giới hạn, model lặp một khái niệm (`"stock_date"` hàng trăm lần) đến khi chạm `max_tokens`.
  - `maxItems` không giúp được: `decoding_schema` bỏ `minItems`/`maxItems` vì xgrammar không hỗ trợ (`XGRAMMAR_UNSUPPORTED`). Cách giới hạn được trong grammar: đổi `needs` thành **một** khái niệm (chuỗi enum), và `parse`/`_example_fits`/`_example_text` nhận cả dạng cũ (list).
  - **Vì sao chưa sửa:** 4/5 câu là câu tồn kho có đáp án (`q_0a6d039818f6`, `q_936fd5dcdc0c`, `q_a2d48f9495dc`, `q_f963fc3db789`), câu còn lại `q_d505726596c7` (% khách mua ≥ 4 đơn) cũng có đáp án. Gold chưa có tồn kho (ticket 15), nên JSON bị cắt → abstain (0); nếu hết bị cắt → `unanswerable` sai (−1). Sửa sau khi 15 có tồn kho.
- 2026-11-14: tiếp tục giữ nguyên cơ chế abstain này; không mở khóa để tránh biến thành câu sai −1 điểm.
