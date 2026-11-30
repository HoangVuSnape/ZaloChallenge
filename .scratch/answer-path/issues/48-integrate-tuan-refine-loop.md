
# 48: Gộp nhánh `tuan/preprocessing` vào feat (repair loop + refine loop)

**Type:** task
**Status:** claimed
**Blocked by:** —
**Effort:** M

## Vì sao

`feature/integrate-datamate-preprocessing` (feat) là nhánh đã chạy đủ public test (ticket 17). `tuan/preprocessing`
có 22 commit chưa có trong feat: vòng context-gap/refine (`query/refine.py`), ticket mới, tài liệu nghiên cứu,
gộp luật thi vào `Official_competition_rules.md`, công cụ chuẩn hoá câu hỏi. Hai nhánh cần thành một trước khi
mở PR vào `master`.

## Phạm vi

Nhánh mới `integrate/feat-tuan` tách từ feat, merge `origin/tuan/preprocessing` (2b4a4f2).

## Quyết định

- Giữ **cả hai** vòng hỏi lại: vote → repair (ticket 19, JSON bị validator từ chối) → refine (context gap) → type gate.
  Cờ `--repair-rounds` và `--refine-rounds` cùng tồn tại trong `predict.sh`, `__main__.py`, `RunSettings`, `eval_train`.
- **Giữ** 46 file Phase 0 dạng phẳng trong `scripts/experiments/` mà Tuấn đã xóa (`scripts/README.md`: frozen record).
- Không đưa `data/derived/` của Tuấn vào git (AGENTS.md: không commit `data/`).
- Ticket 23/24/25 của Tuấn trùng số với feat: đổi thành 49/50/51.
- Code của nhánh Vũ (`src/zalochallenge/`) không merge: phần lớn đã có trong `src/datamate/` từ 2026-11-10,
  `cleaner` đã viết lại theo ADR 0003.

## Cần làm

- [x] Merge, gỡ xung đột ở `answer.py`, `loop.py`, `__main__.py`, `predict.sh`, `eval_train.py`, ticket 17 và 19.
- [x] Khôi phục file Phase 0 (và `scripts/profile_*.py`, docs còn trỏ tới); bỏ `data/derived/` và `data/duckdb/` khỏi index.
- [x] Đổi số ticket 23/24/25 của Tuấn thành 49/50/51, sửa chỗ trỏ tới.
- [x] Chạy test liên quan.
- [ ] Đo trên train: `--refine-rounds 0` vs `2` (ticket 51), chỉ bật mặc định nếu điểm tăng.
- [ ] Fixture mới cho nhánh "close rival" của `relink` (fixture cũ không còn chạm tới nó với linking của feat).

## Comments

- 2026-11-30: merge xong trên `integrate/feat-tuan` (chưa commit).
  - `answer_question(refine=None)` nay **tắt** refine, giống `repair_rounds=0`; `predict.sh` bật cả hai (`--repair-rounds 1 --refine-rounds 2`). Repaired attempt không vào phiếu, nên `agreement` giữ nguyên như feat khi refine không thêm lượt (calibrator fit trên feat không lệch).
  - Một câu sai JSON có thể tốn tối đa 1 (sinh) + 1 (repair) + 2 (refine) lượt gọi model; public test hiện 3,6 s/câu nên còn xa trần 6 giờ, nhưng phải đo lại.
  - Test: `tests/test_query*.py` 141 test, `test_runtime_loop`, `test_run_settings_record`, `test_type_gate`, `test_import_boundaries`, `test_submission_layout`, `test_packaged_calibrator`: chỉ còn 1 lỗi `test_period_inside_the_data_with_no_order_is_a_true_zero`, đã đỏ sẵn trên feat trước khi merge.
  - Sửa 2 test của Tuấn: câu "khách hàng nào" bị trả số giờ bị type gate chặn thành abstain (trước là trả số sai); test close rival nới cho cả "no grounded candidate".
  - `scripts/experiments/tests`: 3 module không import được trên Windows (`fcntl`, `resource` chỉ có trên Unix); không liên quan merge.
  - `data/duckdb/*.duckdb` vẫn còn trên đĩa, chỉ thôi theo dõi trong git (AGENTS.md: không commit `data/`; Docker và `src/` không đọc chúng).
