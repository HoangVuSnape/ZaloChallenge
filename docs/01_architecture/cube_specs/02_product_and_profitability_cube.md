---
id: "cube_spec_02_product_and_profitability_cube"
title: "Đặc Tả Kỹ Thuật: Khối Sản Phẩm, Giá Vốn & Lãi Gộp (Product & Profitability Cube)"
category: "architecture"
status: "approved"
last_updated: "2026-11-08"
author: "Antigravity & Pair Architect"
model: "Gemini 3.8 Flash"
role: "Lead Assistant / System Architect"
source_ref: "Zalo Rulebook §3, §10; EntSQL 2606.03363; DuckDB Analytical Functions; 00_documentation_guidelines.md"
tags:
  - semantic-cube
  - product-cube
  - gross-profit
  - unit-conversion
  - pharmacy
  - cost-price
---

# Đặc Tả Kỹ Thuật: Khối Sản Phẩm, Giá Vốn & Lãi Gộp (`cube_products` & `cube_profit`)

## 1. Mục Tiêu (Objective)
Đặc tả chi tiết khối mô hình hoá danh mục hàng hóa, cây phân cấp quy đổi đơn vị tính (Rulebook §3, §10), và cơ chế tính toán **Lợi Nhuận Gộp (Gross Profit)** cùng **Tỷ Suất Sinh Lời**. Khối này đảm bảo toàn bộ số lượng sản phẩm bán ra từ các đơn vị lẻ (thùng, lốc, lon, vỉ, viên, kg, gói) được đồng nhất về **Đơn Vị Nhỏ Nhất (Đơn vị cơ bản)** trước khi nhân với giá vốn chuẩn.

---

## 2. Bối Cảnh Thực Tế Dữ Liệu Sản Phẩm Tại 30 Doanh Nghiệp

### 2.1. Phân loại cấu trúc danh mục
1. **Tiệm thuốc / Dược phẩm (`biz_119`, `biz_120`, `biz_122`, `biz_124`):**
   - Chứa thông tin đa tầng phức tạp: `Hoạt chất`, `Hàm lượng`, `Số đăng ký`, `Hạn dùng theo lô`.
   - Đơn vị tính đa cấp: `1 Thùng = 20 Hộp; 1 Hộp = 10 Vỉ; 1 Vỉ = 10 Viên`.
2. **Siêu thị mini / Tạp hóa (`biz_101`, `biz_105`, `biz_107`, `biz_112`):**
   - Đơn vị bán buôn vs bán lẻ: `Thùng` vs `Lon/Chai`, `Gói` vs `Cây`.
   - Có cột `Số lượng lẻ` và `Số lượng chẵn`.
3. **F&B / Nhà hàng (`biz_104`, `biz_128`):**
   - Món ăn theo Size: `Trà đào cam sả (M)`, `Lẩu Thái (nhỏ/lớn)`.
   - Thường không có bảng quy đổi đơn vị phức tạp.
4. **Cơ sở dữ liệu SQLite quan hệ (`biz_123`):**
   - Có sẵn bảng `san_pham` lưu giá vốn (`GiaVon`), liên kết với `chi_tiet_don` qua `MaHangHoa`.

---

## 3. Đồ Thị Quy Đổi Đơn Vị Tính (Unit Conversion DAG — Rulebook §3 & §10)

```mermaid
flowchart LR
    Thung["Thùng / Thung"] -->|x 24| Lon["Lon / Chai<br/>(Đơn vị cơ bản)"]
    Hop["Hộp / Hop"] -->|x 10| Vi["Vỉ / Vi"]
    Vi -->|x 10| Vien["Viên / Vien<br/>(Đơn vị cơ bản)"]
    Kg["Kilogram (Kg)"] -->|x 1000| Gram["Gram (g)<br/>(Đơn vị cơ bản)"]
```

### Biểu thức tính Số lượng cơ bản (`so_luong_co_ban`):
$$\text{so\_luong\_co\_ban} = \text{so\_luong} \times \text{COALESCE}(\text{he\_so\_quydoi}, 1.0)$$

- Nếu bán theo `Thùng` (hệ số 24) với số lượng 2 $\rightarrow$ $\text{so\_luong\_co\_ban} = 48$.
- Nếu bán theo `Lon` (đơn vị cơ bản, hệ số 1.0) với số lượng 5 $\rightarrow$ $\text{so\_luong\_co\_ban} = 5$.

---

## 4. Danh Mục Chiều Phân Tích (Dimensions)

| Tên Dimension | Kiểu Dữ Liệu | Nguồn Trích Xuất | Từ Đồng Nghĩa Tiếng Việt | Mô Tả & Ứng Dụng |
| :--- | :--- | :--- | :--- | :--- |
| `ma_san_pham` | VARCHAR | `p.ma_san_pham` | mã sản phẩm, mã hàng, mã sp, sku, barcode | Mã định danh duy nhất của sản phẩm. |
| `ten_san_pham` | VARCHAR | `p.ten_san_pham` | tên sản phẩm, sản phẩm, tên hàng, mặt hàng, món | Tên sản phẩm hiển thị chuẩn hóa. |
| `nhom_hang` | VARCHAR | `p.nhom_hang` | nhóm hàng, danh mục, loại hàng, ngành hàng | Phân loại danh mục (Đồ uống, Bánh kẹo, Thuốc kháng sinh...). |
| `don_vi_co_ban` | VARCHAR | `p.don_vi_co_ban` | đơn vị cơ bản, đơn vị chuẩn, dvt cơ sở | Đơn vị tính nhỏ nhất không thể chia nhỏ thêm (viên, lon, gram). |
| `hoat_chat` | VARCHAR | `p.hoat_chat` | hoạt chất, thành phần thuốc | Dành cho tiệm thuốc (Paracetamol, Amoxicillin, Ibuprofen...). |
| `nha_san_xuat` | VARCHAR | `p.nha_san_xuat` | nhà sản xuất, hãng sản xuất, thương hiệu | Đơn vị sản xuất / thương hiệu. |

---

## 5. Danh Mục Độ Đo (Measures)

| Tên Measure | Kiểu Đo | Công Thức SQL | Từ Đồng Nghĩa Tiếng Việt | Ràng Buộc Năng Lực (Capability Guard) |
| :--- | :--- | :--- | :--- | :--- |
| **`so_luong_ban`** | Float | `SUM(so_luong_co_ban)` | số lượng bán, lượng bán, sản lượng, sl bán | Luôn khả dụng khi có bảng chi tiết bán hàng. |
| **`doanh_thu_mat_hang`** | Currency | `SUM(doanh_thu_chuan)` | doanh thu sản phẩm, tiền bán món, doanh số sp | Tổng doanh thu hợp lệ thu về từ mặt hàng đó. |
| **`gia_von_co_ban`** | Currency | `p.gia_von` | giá vốn, giá nhập, giá mua vào, giá vốn đơn vị | Giá vốn tính trên 1 đơn vị cơ bản. |
| **`gia_von_hang_ban`** | Currency | `SUM(so_luong_co_ban * gia_von_co_ban)` | tổng giá vốn, tiền vốn, giá vốn hàng bán, COGS | Tổng chi phí vốn của lượng hàng đã bán ra. Yêu cầu có dữ liệu giá vốn. |
| **`lai_gop`** | Currency | `SUM(doanh_thu_chuan - (so_luong_co_ban * gia_von_co_ban))` | lợi nhuận, lãi, lãi gộp, tiền lãi, lợi nhuận gộp | **Measure trọng tâm:** Chỉ khả dụng khi `has_profit_metric = TRUE`. |
| **`ty_suat_loi_nhuan`** | Percentage | `SUM(lai_gop) * 100.0 / NULLIF(SUM(doanh_thu_chuan), 0)` | tỷ suất lợi nhuận, tỉ suất lợi nhuận, tỷ suất lãi | Phần trăm lãi gộp trên tổng doanh thu. |
| **`don_gia_trung_binh`** | Currency | `AVG(don_gia)` | đơn giá trung bình, giá bán trung bình | Mức giá bán trung bình trong kỳ. |

---

## 6. Xử Lý Trường Hợp Biên & Từ Chối Trả Lời (Edge Cases & Abstain)

> [!CAUTION]
> **Rủi ro lớn nhất:** Tính sai hoặc bịa đặt Lãi gộp khi SME không có thông tin giá vốn!

1. **Kiểm tra năng lực SME (Capability Guard):**
   - Trong 30 SME tập train, nhiều doanh nghiệp (như `biz_110`, `biz_107`, `biz_114`) chỉ có sổ bán hàng (`danh_sach_hoa_don.csv`), **hoàn toàn không có bảng giá vốn/nhập hàng**.
   - Nếu câu hỏi hỏi: *"Lợi nhuận của quán trong tháng 5 là bao nhiêu?"* trên `biz_110`:
     - Hệ thống **BẮT BUỘC KHÔNG ĐƯỢC ĐOÁN HAY BIỆA ĐẶT**.
     - Phải kích hoạt **Abstain Framework** trả về câu từ chối chuẩn mực theo quy chế thi:  
       `"Dữ liệu của cửa hàng không cung cấp thông tin giá vốn, do đó không thể xác định lợi nhuận."` $\rightarrow$ Đạt điểm tuyệt đối (+1 điểm PA).
2. **Xử lý sản phẩm chưa có hệ số quy đổi:**
   - Nếu một sản phẩm có đơn vị bán là `"lốc"` nhưng trong bảng quy đổi chưa có mặt hàng này, hệ số quy đổi mặc định gán an toàn là `1.0` (không làm crash câu truy vấn).
3. **Xử lý chiết khấu mặt hàng (Line-level Discount):**
   - Thành tiền dòng: $\text{thanh\_tien} = (\text{so\_luong} \times \text{don\_gia}) - \text{chiet\_khau\_dong}$.
   - Lãi gộp: $\text{lai\_gop} = \text{thanh\_tien} - (\text{so\_luong\_co\_ban} \times \text{gia\_von})$.

---

## 7. Mẫu Truy Vấn Chuẩn Hóa Trên Khối Sản Phẩm & Lợi Nhuận

### Ví dụ 1: "Top 3 sản phẩm mang lại lợi nhuận cao nhất năm 2025" (trên `biz_123`)
```sql
SELECT 
    ten_san_pham, 
    SUM(so_luong_co_ban) AS tong_so_luong,
    SUM(doanh_thu_chuan) AS tong_doanh_thu,
    SUM(lai_gop) AS tong_lai_gop,
    ROUND(SUM(lai_gop) * 100.0 / NULLIF(SUM(doanh_thu_chuan), 0), 2) AS ty_suat_lai_pct
FROM cube_sales
WHERE strftime(ngay_dat, '%Y') = '2025' AND ten_san_pham IS NOT NULL
GROUP BY ten_san_pham
ORDER BY tong_lai_gop DESC
LIMIT 3;
```

### Ví dụ 2: "Có bao nhiêu loại thuốc chứa hoạt chất Paracetamol?" (trên `biz_119`)
```sql
SELECT COUNT(DISTINCT ma_san_pham) AS so_loai_thuoc
FROM cube_products
WHERE LOWER(hoat_chat) LIKE '%paracetamol%';
```

---

> [!INFO] **Agent Attribution**
> Tài liệu này được biên soạn bởi **Antigravity (Gemini 3.8 Flash)** theo quy chuẩn `00_documentation_guidelines.md` vào ngày 2026-11-08.
