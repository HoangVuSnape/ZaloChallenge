# 19: Vòng sửa có giới hạn (quan sát lỗi rồi sinh lại)

**What to build:** Hiện model sinh một lần và không bao giờ thấy kết quả: query không hợp lệ, filter không chạm dòng nào, kết quả rỗng đều abstain ngay. Cân nhắc một vòng sửa 1–2 lượt theo tinh thần ReAct nhưng **không** có SQL tự do: model nhận lại lý do lỗi của validator / executor (và có thể ứng viên từ `search_entity`) rồi sinh lại một metric query. Mọi lượt vẫn greedy, vẫn bị JSON schema ràng buộc, log đủ mọi lượt.

**Blocked by:** — (số liệu đã có, xem Comments 2026-11-14 tối)

**Status:** claimed

Phạm vi lần này (chỉ lỗi `model_output`):

1. **Sửa tất định trước khi validate**, chỉ những luật không thể đổi nghĩa câu:
   - ~~R1: bỏ `k` thừa~~: đã thử và bỏ (xem Comments).
   - R2: bỏ `group_by.dimension` khi `output` không dùng `group_by` và đã có filter trên **cùng** dimension đó.
   - R3: `having_count` nhóm theo thời gian (`group_by.time_grain`), thiếu `having`, có đúng một `value_filter` trên chính measure của query với op `>=`, `>` hoặc `=` → chuyển value filter đó thành `having` (câu "có mấy ngày doanh thu từ X trở lên").
2. **Một lượt gọi lại model** khi mọi biến thể đều hỏng ở `model_output`. Prompt cũ + JSON lần trước + lý do validator từ chối + luật trường của `output` đó. Lượt sửa không thấy dữ liệu hay đáp án.

- [x] Từ harness với model thật: tỉ lệ abstain theo lý do (1.163 câu train, xem Comments).
- [x] Sửa tất định R2–R3 (`repair_query` trong `query/metric_query.py`), test ở `tests/test_query_repair.py`.
- [x] Lượt sửa `repair_rounds` trong `answer_question`, tham số `--repair-rounds` (1 trong `predict.sh` và các script shard, 0 nếu gọi thẳng), log ở `log["repairs"]`. Cờ `--retry-model-output` cho `train_shards run` / `public_shards run` để hỏi lại các câu `model_output` cũ.
- [ ] Calibrator nhận số lượt sửa làm tín hiệu: đã ghi `signals.repaired`, `signals.repair_rounds_used`; chưa fit lại (ticket 38).
- [x] Đo luật tất định trên log train (xem Comments). Lượt gọi lại model chưa đo: cần endpoint.
- [ ] Harness báo PA trước và sau, cùng chi phí giây/câu.

## Comments

- 2026-11-14: tạm hoãn; cơ chế ReAct/repair loop làm tăng latency và rủi ro timeout trong Docker (trần 6h). Giữ nguyên cơ chế 1 lượt greedy + Type Gate (Ticket 33) để giữ tốc độ và an toàn điểm số.
- 2026-11-13: ghi lại từ thảo luận về agent ReAct. ReAct tự do (model tự viết SQL nhiều bước) bị loại vì sai bị −1, lỗi cộng dồn qua các bước, luật nghiệp vụ dễ bị quên và tốn thời gian (ADR 0004 "Phương án đã loại"). Ticket này chỉ giữ phần "thấy lỗi rồi sửa" trên action đóng `run_metric_query`.
- 2026-11-14: thay bằng [51: Vòng bổ sung ngữ cảnh](51-context-gap-loop.md) (số cũ 25 trên nhánh Tuấn). Ticket 51 làm đúng phần "thấy lỗi rồi sửa" trên metric query (feedback của validator, relink tên riêng, kiểm kiểu đáp án), không SQL tự do; việc đo PA trước/sau nằm trong checklist của 51.
- 2026-11-14 (tối): **mở lại.** Trên 1.163 câu train đã chạy (`data/derived/train_shards`, bỏ câu lỗi endpoint): PA 0,661, abstain 242. Trong đó `model_output` / `invalid_query` là **147 câu (61% abstain, 12,6% số câu)**. Public test (chỉ đếm stage, không dùng đáp án): 182/1000 câu `model_output`, cũng là nhóm lớn nhất. Phân loại 147 câu train: `takes no group_by` 34, `dimension cannot be used with measure` 21, `needs group_by` 17, `compare needs one filter` 11, `needs having` 11, JSON bị cắt 9, `value filter not additive` 14, `takes no k` 6, còn lại lẻ. Phần lớn là lỗi luật ghép giữa các trường mà JSON schema không ép được. Latency: chỉ ~15% câu cần lượt sửa, nên chi phí trung bình thêm ~15% giây/câu (hiện p50 ~16 s, trần ~40 s).
- 2026-11-14 (tối, sau khi làm): phát lại luật tất định trên các câu `model_output` của log train (chạy lại query trên gold train, đi qua type gate và calibrator hiện có, chấm với `answers.jsonl`). `drop_group_by`: 20 đúng, 1 sai ("doanh thu nhóm hàng gạo" ra 0 vì model chọn sai filter), 3 vẫn hỏng vì lỗi khác. `value_filter_to_having`: 2 đúng. `drop_k` đã thử: 2 đúng, 2 sai (câu "tháng nào" bị nhóm theo khách hàng, gate không chặn), nên bỏ. Tổng luật tất định: +22 đúng, +1 sai trên ~1.200 câu, khoảng **+0,018 PA**. Lượt gọi lại model (đa số trong 147 câu) chưa đo: chạy `train_shards run --retry-model-output` khi endpoint lên, rồi `score`.
- Khi gộp nhánh Tuấn (ticket 48): giữ ticket này (đã làm, đo được +0,018 PA từ luật tất định) **cùng** ticket 51. Thứ tự chạy: vote → repair (19) → refine (51) → type gate.
