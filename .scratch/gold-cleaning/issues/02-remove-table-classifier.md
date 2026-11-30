# 02: Bỏ TableClassifier và engine cube cũ

Type: task
Status: resolved
Blocked by: 01

**What to build:** Xoá đường cũ (phân loại bảng theo tên, nhánh A/B/C) để `cube_sales` chỉ còn dựng trên gold (ADR 0003, bước 2).

- [x] Xoá `table_classifier.py`, `cube_builder.py`, `cube_catalog.py`, `cube_config.py`, `scripts/build_semantic_cubes.py` và các test chỉ phục vụ đường cũ.
- [x] Luật doanh thu §1 của `cube_sales` đọc từ predicate `counts_as_revenue` trong `metrics.yaml`.
- [x] Audit chỉ còn engine gold.

## Answer

Commit `f07891b` (ticket ghi bù sau khi làm). Train 340/340 qua gold và `cube_sales`; 139 test pass. Hệ quả: `cube_products`, `cube_customers` không còn được dựng; `so_san_pham`, `so_khach_hang`, `nhom_hang` abstain cho tới 08.
