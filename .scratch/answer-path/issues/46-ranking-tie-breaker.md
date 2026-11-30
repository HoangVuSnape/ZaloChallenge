# 46: Bổ sung Tie-Breaker theo mã trong SQL Compiler cho câu hỏi xếp hạng

**Type:** task
**Status:** resolved
**Blocked by:** —
**Effort:** S

## Vì sao

Theo `docs/00_reviews/Evaluation.md` mục Ranking questions:
*"Rankings use the criterion stated in the question, or the rulebook default when the question gives none, in descending order of that criterion over valid orders only; elements with equal values are ordered by code, ascending."*

Trong `src/datamate/query/compiler.py`, với dimension nối từ bảng khác (`not _local`), biểu thức tie-breaker trước đó chỉ fallback về tên hiển thị (`label`), chưa ưu tiên cột mã (`dim.code`).

## Cần làm

- [x] Trong `src/datamate/query/compiler.py` hàm `group_key`:
  - Khi dimension là bảng ngoài, nếu dimension có định nghĩa `dim.code`, sinh biểu thức tie-breaker truy vấn mã `MIN(dim.cube.code)` thay vì dùng label.
- [x] Đảm bảo cấu trúc ORDER BY trong compiler: `ORDER BY value {direction}, tie ASC, label ASC LIMIT {limit}`.
- [x] Chạy kiểm thử mục tiêu: 48 test trong các bộ test liên quan đều pass 100%.

## Comments

- 2026-11-15: Đã cập nhật và kiểm thử thành công.
