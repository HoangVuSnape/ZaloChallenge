# 01: cube_sales là view trên gold

Type: task
Status: resolved
Blocked by: —

**What to build:** `cube_sales` giữ đúng 21 cột `metrics.yaml` khai báo nhưng đọc từ `gold_order` / `gold_order_line` (ADR 0003, bước chuyển đổi 1).

- [x] View `cube_sales` dựng trên gold; đơn không có dòng hàng vẫn có một dòng mang tiền hàng của đơn.
- [x] Test tổng hợp `tests/test_gold_cubes.py`.
- [x] Audit chấm câu mẫu qua cả gold và `cube_sales`.

## Answer

Commit `4d7c4b5` (ticket ghi bù sau khi làm). `src/datamate/semantic/gold_cubes.py`. Train 340/340 qua gold và qua `cube_sales`; public 13/14 SME có cube (dev_012 không có `gold_order`, xem 07).
