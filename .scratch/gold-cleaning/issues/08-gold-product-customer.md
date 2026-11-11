# 08: gold_product và gold_customer

Type: task
Status: ready-for-agent
Blocked by: —

**What to build:** Binding và builder cho `gold_product`, `gold_customer` theo `gold.yaml`, rồi `cube_products`, `cube_customers` dựng trên gold để `so_san_pham`, `so_khach_hang`, `nhom_hang` hết abstain.

- [ ] Grain `product`, `customer` trong binding; lấy từ bảng danh mục, hoặc suy từ dòng hàng / đơn khi không có danh mục.
- [ ] `cube_products`, `cube_customers` trong `gold_cubes.py`, cột khớp `metrics.yaml`.
- [ ] Test tổng hợp; train 340/340.
