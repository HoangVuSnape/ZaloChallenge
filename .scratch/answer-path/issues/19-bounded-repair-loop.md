# 19: Vòng sửa có giới hạn (quan sát lỗi rồi sinh lại)

**What to build:** Hiện model sinh một lần và không bao giờ thấy kết quả: query không hợp lệ, filter không chạm dòng nào, kết quả rỗng đều abstain ngay. Cân nhắc một vòng sửa 1–2 lượt theo tinh thần ReAct nhưng **không** có SQL tự do: model nhận lại lý do lỗi của validator / executor (và có thể ứng viên từ `search_entity`) rồi sinh lại một metric query. Mọi lượt vẫn greedy, vẫn bị JSON schema ràng buộc, log đủ mọi lượt.

**Blocked by:** 17 (cần số abstain theo lý do trên model thật để quyết)

**Status:** wontfix (thay bằng ticket 25)

- [ ] Từ harness ticket 12 với model thật: tỉ lệ abstain theo lý do. Chỉ làm khi `invalid_query`, `filter_unreachable`, `ambiguous_entity` chiếm phần đáng kể.
- [ ] Tối đa N lượt (tham số trong `predict.sh`), tổng thời gian vẫn trong ngân sách giây/câu.
- [ ] Lượt sửa chỉ được thấy lý do lỗi và ứng viên, không thấy dữ liệu hay đáp án.
- [ ] Harness báo PA trước và sau, cùng chi phí giây/câu; calibrator nhận số lượt sửa làm tín hiệu.

## Comments

- 2026-11-13: ghi lại từ thảo luận về agent ReAct. ReAct tự do (model tự viết SQL nhiều bước) bị loại vì sai bị −1, lỗi cộng dồn qua các bước, luật nghiệp vụ dễ bị quên và tốn thời gian (ADR 0004 "Phương án đã loại"). Ticket này chỉ giữ phần "thấy lỗi rồi sửa" trên action đóng `run_metric_query`.

- 2026-11-14: thay bằng [25: Vòng bổ sung ngữ cảnh](25-context-gap-loop.md). Ticket 25 làm đúng phần "thấy lỗi rồi sửa" trên metric query (feedback của validator, relink tên riêng, kiểm kiểu đáp án), không SQL tự do; việc đo PA trước/sau nằm trong checklist của 25.
