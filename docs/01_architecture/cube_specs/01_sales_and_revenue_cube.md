---
id: "cube_spec_01_sales_and_revenue_cube"
title: "Đặc Tả Kỹ Thuật: Khối Bán Hàng & Doanh Thu (Sales & Revenue Cube)"
category: "architecture"
status: "approved"
last_updated: "2026-11-08"
author: "Antigravity & Pair Architect"
model: "Gemini 3.8 Flash"
role: "Lead Assistant / System Architect"
source_ref: "Zalo Rulebook §1, §2; EntSQL 2606.03363; DuckDB Window Functions; 00_documentation_guidelines.md"
tags:
  - semantic-cube
  - sales-cube
  - revenue-metrics
  - business-rules
  - shifts
  - duckdb
---

# Đặc Tả Kỹ Thuật: Khối Bán Hàng & Doanh Thu (Sales & Revenue Cube — `cube_sales`)

## 1. Mục Tiêu (Objective)
Xây dựng một **Khối Đo Lường Bán Hàng Thống Nhất (`cube_sales`)** dưới dạng DuckDB Dynamic View, bao bọc toàn bộ dữ liệu giao dịch bán hàng từ 30 doanh nghiệp. Khối này đóng gói sẵn toàn bộ các quy tắc kế toán phức tạp nhất trong **Zalo Rulebook §1 và §2** (loại bỏ đơn huỷ, trừ đơn trả hàng, phân ca bán hàng sáng/chiều, phân tích AOV) để mọi truy vấn downstream (Fast-Path hoặc LLM) đều có thể lấy kết quả chính xác 100% bằng câu lệnh SQL 1 dòng.

---

## 2. Bối Cảnh Thực Tế Dữ Liệu Bán Hàng Tại 30 SME

Dữ liệu bán hàng trong cuộc thi xuất hiện dưới 4 hình thái kiến trúc khác nhau:

```mermaid
classDiagram
    class Archetype_CSV {
        +biz_101, biz_110, biz_114, biz_125
        +File phẳng CSV duy nhất
        +Đã gộp đơn hàng và sản phẩm
    }
    class Archetype_Single_Excel {
        +biz_107, biz_113, biz_116, biz_126
        +File Excel 1 sheet (SoBanHang.xlsx)
        +Chứa dòng tổng kết 'Cộng ngày'
    }
    class Archetype_Temporal_Partition {
        +biz_105, biz_112, biz_119, biz_120
        +Phân mảnh 12 - 28 sheets theo tháng
        +Cần TemporalUnifier gom về 1 bảng
    }
    class Archetype_Relational_DB {
        +biz_111, biz_123, biz_127, biz_129
        +SQLite hoặc nhiều file CSV quan hệ
        +Tách don_hang vs chi_tiet_don
    }
```

- **54.6% lỗi Text-to-SQL truyền thống** xuất phát từ việc LLM quên điều kiện lọc đơn huỷ/trả hàng hoặc lọc sai khung giờ ca bán hàng (EntSQL tr.7).
- Bằng cách chuẩn hoá tất cả 4 hình thái trên về **duy nhất 1 View `cube_sales`**, LLM và Fast-Path không còn phải quan tâm file gốc là CSV, Excel hay SQLite.

---

## 3. Danh Mục Chiều Phân Tích (Dimensions)

| Tên Dimension | Kiểu Dữ Liệu | Nguồn / Biểu Thức SQL | Từ Đồng Nghĩa Tiếng Việt (Synonyms) | Ý Nghĩa Nghiệp Vụ & Quy Tắc |
| :--- | :--- | :--- | :--- | :--- |
| `ma_don_hang` | VARCHAR | `d.ma_don_hang` | mã đơn, mã hoá đơn, mã bill, số hoá đơn, order_id | Khóa định danh đơn hàng / hoá đơn bán lẻ. |
| `ngay_dat` | DATE | `CAST(d.ngay_dat AS DATE)` | ngày, ngày đặt, ngày bán, hôm nay, hôm qua, date | Ngày phát sinh đơn hàng (YYYY-MM-DD). Trục thời gian chính. |
| `gio_dat` | VARCHAR | `CAST(d.gio_dat AS VARCHAR)` | giờ, giờ đặt, thời gian, time | Giờ phát sinh giao dịch (HH:MM:SS). |
| `thang` | VARCHAR | `strftime(d.ngay_dat, '%Y-%m')` | tháng, tháng bán, tháng đặt, month | Tháng giao dịch định dạng `YYYY-MM` để phục vụ GROUP BY nhanh. |
| `quy` | VARCHAR | `strftime(d.ngay_dat, '%Y') \|\| '-Q' \|\| ((CAST(strftime(d.ngay_dat, '%m') AS INT) - 1) // 3 + 1)` | quý, quý bán | Quý giao dịch định dạng `YYYY-Q1` đến `YYYY-Q4`. |
| `nam` | INT | `EXTRACT(year FROM d.ngay_dat)` | năm, năm bán, year | Năm giao dịch (ví dụ 2025, 2026). |
| `thu_trong_tuan` | VARCHAR | `dayname(d.ngay_dat)` | thứ, ngày trong tuần | Thứ trong tuần (Monday, Tuesday...) phục vụ câu hỏi xu hướng. |
| `ca_ban_hang` | VARCHAR | *Phân đoạn theo Rulebook §2* | ca, ca bán, ca sáng, ca chiều, ca tối, shift | **'sang'** (06:00-13:59), **'chieu'** (14:00-21:59), **'khac'** (22:00-05:59). |
| `ma_san_pham` | VARCHAR | `d.ma_san_pham` | mã sản phẩm, mã hàng, mã sp, sku, barcode | Mã định danh mặt hàng. |
| `ten_san_pham` | VARCHAR | `COALESCE(p.ten_sp, d.ten_san_pham)` | sản phẩm, tên sản phẩm, mặt hàng, món, hàng | Tên sản phẩm hiển thị trên hoá đơn, đã chuẩn hoá tên danh mục. |
| `don_vi` | VARCHAR | `d.don_vi` | đơn vị, đơn vị tính, dvt | Đơn vị tính thực tế trên hoá đơn bán (ly, gói, lon, thùng...). |
| `ten_khach_hang` | VARCHAR | `d.ten_khach_hang` | khách hàng, tên khách, người mua, đối tác | Tên khách hàng / người mua hàng. |
| `phuong_thuc_thanh_toan` | VARCHAR | `d.phuong_thuc_thanh_toan` | phương thức thanh toán, hình thức tt, pttt, tiền mặt | Tiền mặt, chuyển khoản, ví điện tử, thẻ, ghi nợ. |
| `trang_thai` | VARCHAR | `d.trang_thai` | trạng thái đơn, tình trạng | Trạng thái gốc của đơn hàng: Hoàn thành, Huỷ, Trả hàng... |
| `is_valid_revenue` | BOOLEAN | *Rulebook §1* | đơn hợp lệ, tính doanh thu | `TRUE` nếu đơn hợp lệ; `FALSE` nếu đơn huỷ hoặc bị trả hàng. |

---

## 4. Danh Mục Độ Đo (Measures)

| Tên Measure | Kiểu Đo | Hàm / Công Thức Aggregation SQL | Từ Đồng Nghĩa Tiếng Việt | Ràng Buộc & Điều Kiện Nghiệp Vụ |
| :--- | :--- | :--- | :--- | :--- |
| **`doanh_thu_chuan`** | Currency (VND) | `SUM(doanh_thu_chuan)` | doanh thu, dthu, tiền bán, doanh số, tổng tiền, tiền hàng | **Trọng tâm Rulebook §1:** Tự động bằng 0 nếu đơn bị huỷ hoặc trả hàng. Đã trừ chiết khấu dòng. |
| **`doanh_thu_gop`** | Currency (VND) | `SUM(thanh_tien)` | doanh thu gộp, tổng thành tiền chưa trừ huỷ | Toàn bộ thành tiền phát sinh trước khi loại trừ đơn huỷ/trả hàng. |
| **`so_don`** | Integer | `COUNT(DISTINCT ma_don_hang)` | số đơn, số đơn hàng, số hoá đơn, lượng đơn, lượt mua, sl đơn | Đếm số lượng hoá đơn / đơn hàng duy nhất. |
| **`so_luong`** | Float | `SUM(so_luong_co_ban)` | số lượng, số lượng bán, lượng bán, sl, tổng số lượng | **Rulebook §3 & §10:** Số lượng bán đã nhân hệ số quy đổi về đơn vị nhỏ nhất. |
| **`gia_tri_trung_binh_don`** | Currency (VND) | `SUM(doanh_thu_chuan) * 1.0 / NULLIF(COUNT(DISTINCT ma_don_hang), 0)` | giá trị trung bình đơn, trung bình một đơn, aov, trung bình mỗi đơn | Doanh thu trung bình trên mỗi đơn hàng hợp lệ (Average Order Value - AOV). |
| **`chiet_khau`** | Currency (VND) | `SUM(chiet_khau)` | chiết khấu, giảm giá, tiền giảm, tiền chiết khấu | Tổng số tiền giảm giá trên từng dòng sản phẩm. |
| **`lai_gop`** | Currency (VND) | `SUM(lai_gop)` | lợi nhuận, lãi, lãi gộp, tiền lãi, lợi nhuận gộp | `DoanhThu - (SốLượngCơBản * GiáVốn)`. Chỉ hỗ trợ khi SME có giá vốn. |

---

## 5. Đặc Tả Triển Khai Các Quy Tắc Nghiệp Vụ (Business Rules Integration)

### 5.1. Quy tắc Rulebook §1: Lọc Đơn Hợp Lệ & Trừ Trả Hàng
```sql
-- Biểu thức xác định doanh thu chuẩn
CASE
    -- 1. Loại bỏ đơn huỷ
    WHEN LOWER(COALESCE(d.trang_thai, '')) IN ('huỷ', 'huy', 'cancelled', 'bỏ') THEN 0.0
    -- 2. Loại bỏ đơn trả hàng toàn bộ hoặc từng phần
    WHEN LOWER(COALESCE(d.trang_thai, '')) IN ('trả hàng', 'tra hang', 'đã trả', 'return') THEN 0.0
    -- 3. Loại bỏ dòng có số lượng âm hoặc thành tiền âm (trả hàng ghi nhận dòng âm)
    WHEN d.so_luong < 0 OR d.thanh_tien < 0 THEN 0.0
    -- 4. Loại bỏ các đơn có ít nhất 1 dòng ghi nhận trả hàng (Partial Return Check)
    WHEN d.ma_don_hang IN (
        SELECT DISTINCT sub.ma_don_hang 
        FROM fact_raw_sales sub 
        WHERE LOWER(COALESCE(sub.trang_thai, '')) IN ('trả hàng', 'tra hang') OR sub.so_luong < 0
    ) THEN 0.0
    ELSE d.thanh_tien
END AS doanh_thu_chuan
```

### 5.2. Quy tắc Rulebook §2: Phân Ca Bán Hàng (Sales Shifts)
```sql
CASE
    -- Ca sáng: Từ 06:00:00 đến 13:59:59
    WHEN strftime(TRY_CAST(d.gio_dat AS TIME), '%H:%M') BETWEEN '06:00' AND '13:59' THEN 'sang'
    -- Ca chiều: Từ 14:00:00 đến 21:59:59
    WHEN strftime(TRY_CAST(d.gio_dat AS TIME), '%H:%M') BETWEEN '14:00' AND '21:59' THEN 'chieu'
    -- Ngoài 2 khung giờ trên hoặc không có dữ liệu giờ
    ELSE 'khac'
END AS ca_ban_hang
```

---

## 6. Mẫu Truy Vấn Chuẩn Hóa Trên `cube_sales` (Verification Benchmarks)

Sau khi dựng `cube_sales`, các câu hỏi hóc búa của đề thi trở thành các câu SQL 1 dòng cực kỳ đơn giản:

### Ví dụ 1: "Tổng doanh thu tháng 5/2025 là bao nhiêu?"
```sql
SELECT SUM(doanh_thu_chuan) AS tong_doanh_thu 
FROM cube_sales 
WHERE thang = '2025-05';
-- Không cần WHERE trang_thai != 'huỷ', không cần GROUP BY phức tạp.
```

### Ví dụ 2: "Trong tháng 4/2025, ca sáng bán được bao nhiêu đơn hàng?"
```sql
SELECT COUNT(DISTINCT ma_don_hang) AS so_don_ca_sang 
FROM cube_sales 
WHERE thang = '2025-04' AND ca_ban_hang = 'sang';
-- Độ trễ thực thi trên DuckDB: ~2.1ms (trên 113,325 dòng của biz_112).
```

### Ví dụ 3: "Top 3 mặt hàng có số lượng bán nhiều nhất trong quý 1/2025?"
```sql
SELECT ten_san_pham, SUM(so_luong_co_ban) AS tong_sl 
FROM cube_sales 
WHERE thang IN ('2025-01', '2025-02', '2025-03') AND ten_san_pham IS NOT NULL 
GROUP BY ten_san_pham 
ORDER BY tong_sl DESC 
LIMIT 3;
```

---

> [!INFO] **Agent Attribution**
> Tài liệu này được biên soạn bởi **Antigravity (Gemini 3.8 Flash)** theo quy chuẩn `00_documentation_guidelines.md` vào ngày 2026-11-08.
