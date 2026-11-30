---
id: "cube_spec_03_customer_and_debt_cube"
title: "Đặc Tả Kỹ Thuật: Khối Khách Hàng & Công Nợ (Customer & Debt Cube)"
category: "architecture"
status: "approved"
last_updated: "2026-11-08"
author: "Antigravity & Pair Architect"
model: "Gemini 3.8 Flash"
role: "Lead Assistant / System Architect"
source_ref: "Zalo Rulebook §4; EntSQL 2606.03363; DuckDB Date Operations; 00_documentation_guidelines.md"
tags:
  - semantic-cube
  - customer-cube
  - debt-cube
  - receivables
  - debt-aging
  - business-rules
---

# Đặc Tả Kỹ Thuật: Khối Khách Hàng & Công Nợ (`cube_debt` & `cube_customers`)

## 1. Mục Tiêu (Objective)
Đặc tả chi tiết khối quản lý hồ sơ đối tác/khách hàng và theo dõi công nợ phải thu. Tích hợp chặt chẽ quy định cốt lõi tại **Zalo Rulebook §4**: Phân biệt rạch ròi giữa nợ khách hàng thực tế và các đơn giao qua **Sàn Thương Mại Điện Tử (TMĐT)** hoặc **Giao Hàng Thu Hộ (COD)** (tuyệt đối không tính COD/sàn TMĐT vào công nợ khách hàng). Cung cấp cơ chế tính toán tuổi nợ động theo mốc thời gian `as_of_date`.

---

## 2. Bối Cảnh Thực Tế Dữ Liệu Công Nợ Tại 30 Doanh Nghiệp

### 2.1. Các hình thức lưu trữ công nợ trong tập dataset
1. **Sổ theo dõi hạn nợ riêng biệt (`SoHanNo.xlsx`, `SoNo.xlsx`):**
   - Xuất hiện ở `biz_115`, `biz_117`, `biz_118`, `dev_004`, `dev_014`.
   - Có cột ngày đến hạn, số ngày quá hạn, tiền còn nợ.
2. **Theo dõi nợ qua Trạng thái thanh toán của đơn hàng:**
   - Xuất hiện ở `biz_111`, `biz_123`, `biz_127`: Các bảng `thanh_toan` hoặc cột `con_no = tong_tien - da_tra`.
3. **Phiếu thu tiền nợ (`BanHang_PhieuThu.xlsx`):**
   - Xuất hiện ở `biz_124`, `dev_003`: Ghi nhận khách trả nợ thành nhiều đợt.
4. **Cửa hàng bán lẻ tiền mặt thuần túy (`biz_101`, `biz_107`, `biz_110`):**
   - Không phát sinh công nợ (`has_debt_cube = FALSE`). Mọi câu hỏi về nợ khách hàng trên các SME này phải được **Abstain** (từ chối).

---

## 3. Quy Tắc Nghiệp Vụ Công Nợ (Zalo Rulebook §4)

```mermaid
flowchart TD
    Order["Giao dịch bán hàng"] --> CheckChannel{"Kênh bán & Hình thức thanh toán?"}
    
    CheckChannel -->|Sàn Shopee, Lazada, TikTok| NoDebt1["KHÔNG TÍNH CÔNG NỢ<br/>(Tiền do sàn giữ, không phải nợ của khách lẻ)"]
    CheckChannel -->|Giao hàng COD thu hộ qua Shipper| NoDebt2["KHÔNG TÍNH CÔNG NỢ<br/>(Tiền do đơn vị vận chuyển đối soát)"]
    CheckChannel -->|Tiền mặt / Chuyển khoản đủ| Paid["ĐÃ THANH TOÁN (Nợ = 0)"]
    CheckChannel -->|Ghi sổ / Nợ đại lý / Trả góp| ValidDebt["GHI NHẬN CÔNG NỢ KHÁCH HÀNG<br/>tien_con_no = tong_tien - da_thanh_toan"]
    
    ValidDebt --> Aging["Tính Tuổi Nợ (Debt Aging):<br/>tuoi_no = as_of_date - ngay_dat"]
    Aging --> Buckets["Phân đoạn Tuổi Nợ:<br/>• <= 30 ngày: Trong hạn<br/>• 31 - 60 ngày: Quá hạn nhẹ<br/>• 61 - 90 ngày: Quá hạn vừa<br/>• > 90 ngày: Nợ xấu / Khó đòi"]
```

> [!IMPORTANT]
> **Điều Khoản Rulebook §4 Bắt Buộc:**
> - Các đơn có phương thức thanh toán là `COD`, `Giao hàng thu hộ`, `Shopee`, `Lazada`, `TikTok Shop` **tuyệt đối không được tính vào công nợ phải thu của khách hàng**, kể cả khi trên hệ thống trạng thái đang ghi nhận là "chưa thanh toán" (vì đây là chu kỳ đối soát công nợ vận chuyển của sàn/đơn vị ship, không phải khách hàng nợ tiền quán).

---

## 4. Danh Mục Chiều Phân Tích (Dimensions)

| Tên Dimension | Kiểu Dữ Liệu | Nguồn Trích Xuất / Biểu Thức SQL | Từ Đồng Nghĩa Tiếng Việt | Ý Nghĩa Nghiệp Vụ |
| :--- | :--- | :--- | :--- | :--- |
| `ma_khach_hang` | VARCHAR | `c.ma_khach_hang` | mã khách hàng, mã khách, ma_kh | Mã định danh khách hàng / đại lý / đối tác. |
| `ten_khach_hang` | VARCHAR | `c.ten_khach_hang` | khách hàng, tên khách, người mua, đối tác | Tên khách hàng chuẩn hóa. |
| `nhom_khach_hang` | VARCHAR | `c.nhom_khach` | nhóm khách, loại khách, phân khúc khách | Khách sỉ, khách lẻ, thợ sửa xe, nhà thuốc liên kết. |
| `so_dien_thoai` | VARCHAR | `c.dien_thoai` | số điện thoại, sđt, phone | Số điện thoại liên hệ. |
| `ngay_ghi_no` | DATE | `d.ngay_dat` | ngày ghi nợ, ngày nợ | Ngày phát sinh khoản nợ. |
| `phan_khuc_tuoi_no` | VARCHAR | *Phân đoạn theo số ngày nợ* | phân khúc nợ, loại nợ, hạn nợ | `'<= 30 ngày'`, `'31-60 ngày'`, `'61-90 ngày'`, `'> 90 ngày'`. |

---

## 5. Danh Mục Độ Đo (Measures)

| Tên Measure | Kiểu Đo | Công Thức SQL | Từ Đồng Nghĩa Tiếng Việt | Ràng Buộc & Điều Kiện |
| :--- | :--- | :--- | :--- | :--- |
| **`tien_con_no`** | Currency | `SUM(tien_con_no)` | còn nợ, tiền nợ, nợ phải thu, tổng nợ, chưa trả | Tiền khách còn nợ tính đến mốc `as_of_date`. |
| **`da_thanh_toan`** | Currency | `SUM(da_thanh_toan)` | đã thanh toán, đã trả, tiền đã thu | Số tiền khách đã trả cho các hoá đơn nợ. |
| **`tong_tien_no`** | Currency | `SUM(tong_tien_hoa_don)` | tổng tiền hoá đơn nợ, tổng trị giá nợ | Trị giá gốc của toàn bộ hoá đơn nợ. |
| **`tuoi_no_ngay`** | Integer | `DATEDIFF('day', ngay_dat, as_of_date)` | tuổi nợ, số ngày nợ, nợ bao nhiêu ngày | Số ngày trôi qua từ lúc phát sinh đơn đến ngày báo cáo. |
| **`so_khach_no`** | Integer | `COUNT(DISTINCT ma_khach_hang)` | số khách nợ, bao nhiêu khách còn nợ | Tổng số đối tác / khách hàng đang có số dư nợ > 0. |
| **`tong_chi_tieu_khach`** | Currency | `SUM(doanh_thu_chuan)` | tổng chi tiêu, tổng tiền mua, LTV | Tổng giá trị hàng hoá khách đã mua từ trước đến nay. |
| **`so_don_khach_mua`** | Integer | `COUNT(DISTINCT ma_don_hang)` | số lần mua, số đơn đã mua | Tần suất mua hàng của khách. |

---

## 6. Mẫu Cấu Trúc View `cube_debt` Trong DuckDB

```sql
CREATE OR REPLACE VIEW cube_debt AS
SELECT 
    d.ma_don_hang,
    d.ma_khach_hang,
    COALESCE(c.ten_khach_hang, d.ten_khach_hang, 'Khách vãng lai') AS ten_khach_hang,
    c.nhom_khach,
    d.ngay_dat,
    d.phuong_thuc_thanh_toan,
    d.tong_tien AS tong_tien_don,
    COALESCE(d.da_thanh_toan, 0.0) AS da_thanh_toan,
    -- Tiền còn nợ theo Rulebook §4
    CASE 
        WHEN LOWER(d.phuong_thuc_thanh_toan) IN ('cod', 'giao hàng thu hộ', 'shopee', 'lazada', 'tiktok') THEN 0.0
        WHEN LOWER(d.trang_thai) IN ('huỷ', 'trả hàng') THEN 0.0
        ELSE GREATEST(0.0, d.tong_tien - COALESCE(d.da_thanh_toan, 0.0))
    END AS tien_con_no
FROM fact_don_hang d
LEFT JOIN dim_khach_hang c ON d.ma_khach_hang = c.ma_khach_hang;
```

---

## 7. Mẫu Truy Vấn Chuẩn Hóa Trên Khối Công Nợ & Khách Hàng

### Ví dụ 1: "Tính đến ngày 2026-06-30, tổng tiền khách còn nợ cửa hàng là bao nhiêu?"
```sql
SELECT SUM(tien_con_no) AS tong_no_phai_thu
FROM cube_debt
WHERE ngay_dat <= '2026-06-30' AND tien_con_no > 0;
```

### Ví dụ 2: "Ai là khách hàng có số tiền nợ nhiều nhất trên 90 ngày tính đến ngày 2026-07-01?"
```sql
SELECT 
    ten_khach_hang, 
    SUM(tien_con_no) AS no_kho_doi
FROM cube_debt
WHERE ngay_dat <= '2026-07-01'
  AND DATEDIFF('day', ngay_dat, DATE '2026-07-01') > 90
  AND tien_con_no > 0
GROUP BY ten_khach_hang
ORDER BY no_kho_doi DESC
LIMIT 1;
```

---

> [!INFO] **Agent Attribution**
> Tài liệu này được biên soạn bởi **Antigravity (Gemini 3.8 Flash)** theo quy chuẩn `00_documentation_guidelines.md` vào ngày 2026-11-08.
