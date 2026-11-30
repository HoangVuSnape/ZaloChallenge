---
id: "cube_spec_04_inventory_and_procurement_cube"
title: "Đặc Tả Kỹ Thuật: Khối Kho Bãi, Nhập Hàng & Hạn Dùng (Inventory & Procurement Cube)"
category: "architecture"
status: "approved"
last_updated: "2026-11-08"
author: "Antigravity & Pair Architect"
model: "Gemini 3.8 Flash"
role: "Lead Assistant / System Architect"
source_ref: "Zalo Rulebook §5; EntSQL 2606.03363; DuckDB Cumulative Window Aggregates; 00_documentation_guidelines.md"
tags:
  - semantic-cube
  - inventory-cube
  - procurement
  - expiry-dates
  - batch-tracking
  - business-rules
---

# Đặc Tả Kỹ Thuật: Khối Kho Bãi, Nhập Hàng & Hạn Dùng (`cube_inventory` & `cube_purchases`)

## 1. Mục Tiêu (Objective)
Đặc tả chi tiết khối quản trị tồn kho hàng hóa, lịch sử nhập hàng từ nhà cung cấp, và theo dõi thời hạn sử dụng theo lô hàng (Batch/Lot Expiry). Tích hợp toàn diện **Zalo Rulebook §5** về việc tính toán tồn kho lũy kế đến mốc thời gian `as_of_date`, định giá tồn kho theo giá vốn và phát hiện các lô hàng cận hạn / hết hạn để cảnh báo.

---

## 2. Bối Cảnh Thực Tế Dữ Liệu Kho Tại 30 Doanh Nghiệp

### 2.1. Các dạng bảng dữ liệu kho tồn tại trong dataset
1. **Bảng Tồn kho tức thời (Snapshot Inventory):**
   - Tệp `TonKho.xlsx`, `BaoCaoTonKho.xlsx`, `ton_kho.csv` (ví dụ ở `biz_105`, `biz_106`, `biz_108`, `biz_117`, `biz_119`, `dev_003`, `dev_004`).
   - Lưu trữ số lượng tồn cuối kỳ, vị trí kệ hàng, điểm đặt hàng lại (Reorder point).
2. **Sổ theo dõi nhập hàng (Procurement Ledger):**
   - Tệp `SoNhapHang.xlsx`, `DanhSachNhapHang.xlsx`, `ChiTietNhapHang.xlsx` (ví dụ ở `biz_106`, `biz_108`, `biz_122`, `dev_007`, `dev_008`).
   - Ghi nhận ngày nhập hàng, nhà cung cấp, số lượng nhập, đơn giá nhập và tổng tiền nhập.
3. **Quản lý theo Lô & Hạn sử dụng (Batch / Expiry Tracking):**
   - Rất phổ biến ở nhóm tiệm thuốc (`biz_119`, `biz_120`, `biz_122`, `biz_124`, `dev_005`).
   - Có cột `SoLo` (Số lô sản xuất) và `HanSuDung` (Hạn sử dụng).
4. **SME không quản lý kho:**
   - Các quán ăn, tiệm nước, dịch vụ sửa xe (`biz_104`, `biz_110`, `dev_012`): Thường không có bảng kho. Mọi câu hỏi về tồn kho trên nhóm này phải được **Abstain** (từ chối).

---

## 3. Quy Tắc Nghiệp Vụ Kho Bãi & Hạn Dùng (Zalo Rulebook §5)

### 3.1. Phương Pháp Xác Định Tồn Kho Đến Mốc Thời Gian `as_of_date`

```mermaid
flowchart LR
    OpenStock["Tồn Kho Đầu Kỳ"] --> SumLogic["Cộng Nhập - Trừ Xuất"]
    InStock["+ Tổng Nhập (đến as_of_date)"] --> SumLogic
    OutStock["- Tổng Bán/Xuất (đến as_of_date)"] --> SumLogic
    SumLogic --> CurrentStock["= TỒN KHO THỰC TẾ (tại as_of_date)"]
    CurrentStock --> Valuation["x Giá Vốn Cơ Bản = GIÁ TRỊ TỒN KHO"]
```

$$\text{Tồn hiện tại} = \text{Tồn đầu} + \sum_{t \le \text{as\_of\_date}} \text{Nhập}_t - \sum_{t \le \text{as\_of\_date}} \text{Xuất}_t$$

### 3.2. Quy Tắc Phân Loại Tình Trạng Hạn Dùng (Expiry Status)
Số ngày còn lại đến hạn:
$$\text{so\_ngay\_den\_han} = \text{DATEDIFF}('day', \text{as\_of\_date}, \text{han\_su\_dung})$$

- **Đã hết hạn:** $\text{so\_ngay\_den\_han} < 0$. Hàng bắt buộc phải thu hồi hoặc tiêu hủy, không được phép bán.
- **Cận hạn nguy cấp (Near-expiry):** $0 \le \text{so\_ngay\_den\_han} \le 30$. Cần ưu tiên thanh lý hoặc xuất trước.
- **Còn hạn an toàn:** $\text{so\_ngay\_den\_han} > 30$.

---

## 4. Danh Mục Chiều Phân Tích (Dimensions)

| Tên Dimension | Kiểu Dữ Liệu | Nguồn Trích Xuất | Từ Đồng Nghĩa Tiếng Việt | Mô Tả Nghiệp Vụ |
| :--- | :--- | :--- | :--- | :--- |
| `ma_san_pham` | VARCHAR | `i.ma_san_pham` | mã sản phẩm, mã hàng, sku | Mã định danh mặt hàng tồn kho. |
| `ten_san_pham` | VARCHAR | `p.ten_san_pham` | tên sản phẩm, tên hàng, món | Tên sản phẩm hiển thị chuẩn hóa. |
| `so_lo` | VARCHAR | `i.so_lo` | số lô, mã lô, lô hàng, batch | Mã lô sản xuất của nhà máy. |
| `han_su_dung` | DATE | `i.han_su_dung` | hạn dùng, hạn sử dụng, date dùng, exp | Ngày hết hạn của sản phẩm (YYYY-MM-DD). |
| `nha_cung_cap` | VARCHAR | `i.nha_cung_cap` | nhà cung cấp, ncc, nguồn nhập | Đơn vị bán buôn phân phối hàng. |
| `trang_thai_han` | VARCHAR | *Phân đoạn theo số ngày đến hạn* | tình trạng hạn, cận hạn, hết hạn | `'đã hết hạn'`, `'cận hạn (<= 30 ngày)'`, `'còn hạn'`. |
| `ngay_nhap` | DATE | `i.ngay_nhap` | ngày nhập, thời gian nhập | Ngày hàng về nhập vào kho. |

---

## 5. Danh Mục Độ Đo (Measures)

| Tên Measure | Kiểu Đo | Công Thức SQL | Từ Đồng Nghĩa Tiếng Việt | Ứng Dụng |
| :--- | :--- | :--- | :--- | :--- |
| **`so_luong_ton`** | Float | `SUM(ton_cuoi_ky)` | tồn kho, số lượng tồn, lượng tồn, còn bao nhiêu, tồn | Số lượng sản phẩm còn lại trong kho theo đơn vị cơ bản. |
| **`gia_tri_ton_kho`** | Currency | `SUM(ton_cuoi_ky * gia_von_co_ban)` | giá trị tồn kho, tiền tồn kho, tổng trị giá tồn | Tổng giá trị tài sản đang nằm trong kho hàng. |
| **`so_luong_nhap`** | Float | `SUM(so_luong_nhap)` | số lượng nhập, lượng nhập, đã nhập | Lượng hàng đã nhập về trong kỳ báo cáo. |
| **`tien_nhap_hang`** | Currency | `SUM(thanh_tien_nhap)` | tiền nhập hàng, tổng tiền nhập, chi phí nhập | Số tiền đã chi ra để mua hàng từ nhà cung cấp. |
| **`so_lo_can_han`** | Integer | `COUNT(DISTINCT so_lo) FILTER (WHERE so_ngay_den_han BETWEEN 0 AND 30)` | số lô cận hạn, bao nhiêu lô sắp hết hạn | Cảnh báo số lượng lô hàng cần đẩy bán gấp. |
| **`so_lo_het_han`** | Integer | `COUNT(DISTINCT so_lo) FILTER (WHERE so_ngay_den_han < 0)` | số lô hết hạn, bao nhiêu lô quá hạn | Số lượng lô hàng đã hỏng cần loại bỏ. |

---

## 6. Mẫu Cấu Trúc View `cube_inventory` Trong DuckDB

```sql
CREATE OR REPLACE VIEW cube_inventory AS
SELECT 
    i.ma_san_pham,
    p.ten_san_pham,
    p.nhom_hang,
    p.don_vi_co_ban,
    p.gia_von_co_ban,
    i.so_lo,
    i.han_su_dung,
    i.so_luong_ton,
    (i.so_luong_ton * COALESCE(p.gia_von_co_ban, 0.0)) AS gia_tri_ton_kho,
    i.nha_cung_cap,
    i.ngay_nhap
FROM fact_ton_kho i
LEFT JOIN dim_san_pham p ON i.ma_san_pham = p.ma_san_pham;
```

---

## 7. Mẫu Truy Vấn Chuẩn Hóa Trên Khối Kho & Nhập Hàng

### Ví dụ 1: "Tổng giá trị tồn kho của cửa hàng tính đến ngày hôm nay là bao nhiêu?"
```sql
SELECT SUM(gia_tri_ton_kho) AS tong_gia_tri_kho
FROM cube_inventory;
```

### Ví dụ 2: "Có bao nhiêu lô thuốc sắp hết hạn (trong vòng 30 ngày tới) tính đến ngày 2026-06-01?" (trên `biz_119`)
```sql
SELECT 
    ten_san_pham, 
    so_lo, 
    han_su_dung, 
    so_luong_ton,
    DATEDIFF('day', DATE '2026-06-01', han_su_dung) AS so_ngay_con_lai
FROM cube_inventory
WHERE han_su_dung IS NOT NULL 
  AND DATEDIFF('day', DATE '2026-06-01', han_su_dung) BETWEEN 0 AND 30
ORDER BY han_su_dung ASC;
```

---

> [!INFO] **Agent Attribution**
> Tài liệu này được biên soạn bởi **Antigravity (Gemini 3.8 Flash)** theo quy chuẩn `00_documentation_guidelines.md` vào ngày 2026-11-08.
