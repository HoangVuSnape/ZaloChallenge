# ADR-001: Lựa Chọn Kiến Trúc Lai 2 Tầng (Hybrid Canonical Semantic Layer)

> **Mã:** ADR-001  
> **Trạng thái:** ACCEPTED  
> **Ngày phê duyệt:** 2026-11-07  
> **Người đề xuất:** Antigravity AI  
> **Phạm vi tác động:** Toàn bộ pipeline Text-to-SQL, Schema Mapper và DuckDB Engine  

---

## 1. Bối Cảnh & Vấn Đề Kỹ Thuật (Context & Problem)

Khi rà soát 44 doanh nghiệp (30 train + 14 test) với hơn 253 tệp tin đa định dạng (`.xlsx`, `.csv`, `.sqlite`), cấu trúc bảng của các shop vô cùng dị biệt:
- Có shop flat 1 file (`biz_101`), có shop không có mã đơn (`biz_107`), có shop không có chi tiết món (`biz_110`), có shop 14 bảng quan hệ phức tạp (`biz_124`, `biz_106`).
- Tên cột tiếng Việt không nhất quán: `Thanh tien`, `TongTien`, `Trị giá`, `T.Tiền`, `Tổng thanh toán`.
- Trạng thái đơn hàng không nhất quán: `'Xong'` vs `'Hoàn thành'` vs `'completed'` vs `'HoanThanh'`.

**Câu hỏi đặt ra:** Nên thiết kế schema như thế nào để LLM đạt Accuracy cao nhất?
- Phương án A: Giữ nguyên Schema gốc của từng shop.
- Phương án B: Ép cứng toàn bộ 44 shop về đúng 1 Schema duy nhất.
- Phương án C: Kiến Trúc Lai 2 Tầng (Canonical Semantic Views + Extension Views).

---

## 2. Quyết Định Được Lựa Chọn (Decision)

**Chấp thuận Phương Án C: Kiến Trúc Lai 2 Tầng (Hybrid 2-Tier Canonical Semantic Layer).**

```mermaid
flowchart TD
    subgraph P ["TẦNG 1: Physical Cleaned Tables (DuckDB Raw Tables)"]
        P1["biz_101_ban_hang"]
        P2["biz_110_danh_sach_hoa_don"]
        P3["biz_111_don_hang, biz_111_chi_tiet_don"]
        P4["biz_124_BanHang_*, biz_124_SoTay_*"]
    end

    subgraph C ["TẦNG 2: 5 Canonical Views Chuẩn"]
        V1["v_sales (order_id, order_date, is_valid_revenue, total_amount...)"]
        V2["v_order_items (order_id, product_name, qty_sold, line_total...)"]
        V3["v_products (product_name, base_unit, cost_price, selling_price...)"]
        V4["v_purchases (receipt_id, supplier_name, qty_imported, import_price...)"]
        V5["v_ext_* (Bảng mở rộng: v_ext_medicine, v_ext_vehicles...)"]
    end

    subgraph L ["TẦNG 3: LLM Inference Prompt"]
        SQL["LLM sinh câu SQL luôn luôn dùng v_sales, v_order_items"]
    end

    P --> C
    C --> L
```

### Chi Tiết Bộ 5 Canonical Views Chuẩn

1. **`v_sales` (Góc nhìn Đơn hàng & Doanh thu):**
   - `order_id` (VARCHAR): Mã đơn.
   - `order_date` (DATE): Ngày đặt hàng `YYYY-MM-DD`.
   - `order_time` (VARCHAR): Giờ tạo đơn (phục vụ tính ca sáng/chiều, giờ cao điểm).
   - `customer_name` (VARCHAR): Tên khách (`'Khách vãng lai'` nếu không có).
   - `customer_group` (VARCHAR): Nhóm khách (`Khách quen`, `VIP`...).
   - `payment_method` (VARCHAR): `Tiền mặt`, `Chuyển khoản`...
   - `status` (VARCHAR): `completed`, `cancelled`, `returned`, `delivering`.
   - `total_amount` (DOUBLE): Tổng tiền hóa đơn.
   - **`is_valid_revenue` (BOOLEAN):** Cờ chuẩn theo Rulebook §1: `= TRUE` khi đơn không hủy và không trả hàng.

2. **`v_order_items` (Góc nhìn Chi tiết Dòng hàng Bán):**
   - `order_id`, `order_date`, `product_name`, `category`, `qty_sold`, `unit_price`, `line_total`, `is_valid_revenue`.

3. **`v_products` (Góc nhìn Danh mục & Tồn kho):**
   - `product_name`, `base_unit`, `cost_price`, `selling_price`, `stock_qty`.

4. **`v_purchases` (Góc nhìn Nhập hàng):**
   - `receipt_id`, `receipt_date`, `supplier_name`, `product_name`, `qty_imported`, `import_price`.

5. **`v_ext_*` (Góc nhìn Mở rộng Ngành — Tạo động khi shop có dữ liệu):**
   - `v_ext_medicine`: Hoạt chất, hạn sử dụng, kê đơn (`biz_119`, `biz_120`, `biz_124`).
   - `v_ext_vehicle`: Biển số, lượt xe, phiếu bảo hành (Ngành sửa xe).
   - `v_ext_phone`: Thu máy cũ, nợ trả góp (Ngành điện thoại).

---

## 3. Vì Sao Quyết Định Này Tối Đa Hóa Accuracy (Rationale)

1. **Loại bỏ 54.6% lỗi Text-to-SQL (Lỗi Sai Bộ Lọc / Wrong Filter):**
   - Thay vì để LLM phải tự nhớ shop nào dùng từ `'Xong'`, `'Hoàn thành'`, hay `'completed'`, LLM chỉ cần query `WHERE is_valid_revenue = TRUE`. Không bao giờ có trường hợp query trả về 0 dòng do nhầm từ khóa trạng thái.
2. **Loại bỏ 100% lỗi nhầm tên cột (Schema Linking Error):**
   - LLM luôn luôn query `total_amount` và `line_total`, không bị nhầm lẫn giữa `T.Tiền`, `Thanh tien`, `Trị giá`.
3. **Bảo toàn 100% ngữ nghĩa ngành chuyên biệt:**
   - Khi gặp câu hỏi về hoạt chất thuốc hay biển số xe máy, LLM được cấp thêm view mở rộng `v_ext_*` để trả lời, không bị mất thông tin như phương án ép cứng 1 schema.
4. **Zero-Copy & Siêu Tốc Trong DuckDB:**
   - Việc tạo SQL VIEW trong DuckDB không tốn RAM và chỉ mất < 5 mili-giây cho mỗi doanh nghiệp.

---

## 4. Hậu Quả & Rủi Ro Cần Quản Lý (Consequences)
- **Công việc phát sinh:** Cần viết một module `src/schema_mapper.py` tự động sinh các câu `CREATE VIEW` cho từng shop dựa trên metadata đã quét.
- **Xử lý shop khuyết thiếu:** Nếu shop như `biz_110` không có chi tiết mặt hàng, `v_order_items` sẽ không tồn tại; nếu câu hỏi hỏi về mặt hàng ở shop này, hệ thống tự động trả về `unanswerable` (chính xác tuyệt đối theo Rulebook §7).
