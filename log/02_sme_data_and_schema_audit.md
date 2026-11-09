# Log 02: Khảo Sát Toàn Bộ 44 Doanh Nghiệp & Cấu Trúc Bảng Dữ Liệu

> **Thời điểm khảo sát:** 2026-11-08 20:18:49  
> **Phạm vi khảo sát:** 44 SME (30 train + 14 test), 253 tệp tin (~288 MB dữ liệu thực tế).  
> **Hình ảnh biểu đồ:** `log/figures/03_business_domains_and_files.png`

---

## 1. Tổng Quan Định Dạng Tệp Của 44 Doanh Nghiệp

| Định dạng | Số tệp | Tỷ lệ (%) | Nhận định kỹ thuật |
|---|---:|---:|---|
| **Excel (`.xlsx`)** | **176** | **69.8%** | Chiếm đa số tuyệt đối. Đa dạng từ 1 sheet đến nhiều sheet theo tháng/năm. |
| **CSV (`.csv`)** | **30** | **11.9%** | Thường là hệ thống POS flat hoặc xuất từ phần mềm KiotViet / Sapo. |
| **SQLite (`.sqlite`)** | **2** | **0.8%** | 2 SME (`biz_130` ở train và `dev_014` ở test) dùng cơ sở dữ liệu quan hệ hoàn chỉnh. |
| **Tài liệu (`README.md`)** | **44** | 100% SME | Mô tả ngành hàng, quy ước và danh sách bảng của từng shop. |

---

## 2. Ba Bẫy Cấu Trúc Bảng Cực Kỳ Nguy Hiểm Cần Lưu Ý

1. **Merged Cells (Ô bị gộp) & Khoảng trống dữ liệu:**
   - Xuất hiện ở **16 / 44** doanh nghiệp.
   - Khi load bảng, các ô bị merge sẽ sinh ra hàng loạt giá trị `NaN` ở các dòng phía dưới.
   - *Cách xử lý:* Phải có bước forward-fill theo Rulebook §7: *"Ô để trống ở các dòng sau của cùng một nhóm dòng giống ô đó ở dòng đầu nhóm"*.

2. **Multi-row Headers & Dòng Title Độc Lập:**
   - Xuất hiện ở **0 / 44** doanh nghiệp.
   - Dòng 1 hoặc 2 là tên cửa hàng ("CỬA HÀNG VẬT LIỆU XÂY DỰNG..."), dòng 3 là ngày in, dòng 4 mới là header thật.
   - *Cách xử lý:* Tự động quét và phát hiện dòng header có nhiều tên cột hợp lệ nhất.

3. **Dòng Tổng Kết Cuối Bảng ("Tổng cộng", "Cộng tiền"):**
   - Xuất hiện ở **7 / 44** doanh nghiệp.
   - Các dòng này chứa số liệu cộng dồn cả tháng. Nếu SQL chạy `SUM(Thanh_Tien)`, kết quả sẽ bị **nhân đôi**!
   - *Cách xử lý:* Bắt buộc lọc bỏ các dòng có mã chứng từ là "Tổng cộng", "Cộng" hoặc mã rỗng.

---

## 3. Danh Sách Chi Tiết 44 Doanh Nghiệp & Ngành Hàng

| Split | Mã Biz | Tên / Ngành Hàng | Số File | Dung lượng (MB) | Excel | CSV | SQLite | Bẫy Cấu Trúc |
|---|---|---|---:|---:|---:|---:|---:|:---:|
| Train | `biz_101` | Dữ liệu biz_101 | 2 | 5.11 MB | 0 | 1 | 0 | Sạch |
| Train | `biz_102` | Dữ liệu biz_102 | 3 | 3.98 MB | 2 | 0 | 0 | Sạch |
| Train | `biz_103` | Dữ liệu biz_103 | 3 | 1.66 MB | 2 | 0 | 0 | Merged |
| Train | `biz_104` | Dữ liệu biz_104 | 3 | 2.59 MB | 2 | 0 | 0 | Summary |
| Train | `biz_105` | Dữ liệu biz_105 | 7 | 7.18 MB | 6 | 0 | 0 | Merged |
| Train | `biz_106` | Dữ liệu biz_106 | 11 | 12.88 MB | 10 | 0 | 0 | Sạch |
| Train | `biz_107` | Dữ liệu biz_107 | 2 | 1.62 MB | 1 | 0 | 0 | Summary |
| Train | `biz_108` | Dữ liệu biz_108 | 8 | 5.85 MB | 7 | 0 | 0 | Sạch |
| Train | `biz_109` | Dữ liệu biz_109 | 3 | 7.91 MB | 2 | 0 | 0 | Merged |
| Train | `biz_110` | Dữ liệu biz_110 | 2 | 2.16 MB | 0 | 1 | 0 | Sạch |
| Train | `biz_111` | Dữ liệu biz_111 | 6 | 11.41 MB | 0 | 5 | 0 | Sạch |
| Train | `biz_112` | Dữ liệu biz_112 | 4 | 4.1 MB | 3 | 0 | 0 | Merged |
| Train | `biz_113` | Dữ liệu biz_113 | 2 | 1.2 MB | 1 | 0 | 0 | Sạch |
| Train | `biz_114` | Dữ liệu biz_114 | 2 | 2.55 MB | 0 | 1 | 0 | Sạch |
| Train | `biz_115` | Dữ liệu biz_115 | 5 | 2.43 MB | 4 | 0 | 0 | Sạch |
| Train | `biz_116` | Dữ liệu biz_116 | 2 | 3.31 MB | 1 | 0 | 0 | Sạch |
| Train | `biz_117` | Dữ liệu biz_117 | 8 | 3.15 MB | 7 | 0 | 0 | Merged, Summary |
| Train | `biz_118` | Dữ liệu biz_118 | 5 | 3.85 MB | 4 | 0 | 0 | Sạch |
| Train | `biz_119` | Dữ liệu biz_119 | 11 | 6.63 MB | 10 | 0 | 0 | Sạch |
| Train | `biz_120` | Dữ liệu biz_120 | 11 | 8.98 MB | 10 | 0 | 0 | Sạch |
| Train | `biz_121` | Dữ liệu biz_121 | 3 | 5.27 MB | 2 | 0 | 0 | Merged |
| Train | `biz_122` | Dữ liệu biz_122 | 10 | 6.63 MB | 9 | 0 | 0 | Merged |
| Train | `biz_123` | Dữ liệu biz_123 | 2 | 17.73 MB | 0 | 0 | 1 | Sạch |
| Train | `biz_124` | Dữ liệu biz_124 | 14 | 13.4 MB | 12 | 1 | 0 | Sạch |
| Train | `biz_125` | Dữ liệu biz_125 | 2 | 7.65 MB | 0 | 1 | 0 | Sạch |
| Train | `biz_126` | Dữ liệu biz_126 | 2 | 2.38 MB | 1 | 0 | 0 | Sạch |
| Train | `biz_127` | Dữ liệu biz_127 | 6 | 9.4 MB | 0 | 5 | 0 | Sạch |
| Train | `biz_128` | Dữ liệu biz_128 | 9 | 6.09 MB | 8 | 0 | 0 | Sạch |
| Train | `biz_129` | Dữ liệu biz_129 | 6 | 10.56 MB | 0 | 5 | 0 | Sạch |
| Train | `biz_130` | Dữ liệu biz_130 | 4 | 6.84 MB | 3 | 0 | 0 | Merged |
| Public Test | `dev_001` | Dữ liệu dev_001 | 3 | 4.39 MB | 2 | 0 | 0 | Merged, Summary |
| Public Test | `dev_002` | Dữ liệu dev_002 | 19 | 3.84 MB | 18 | 0 | 0 | Summary |
| Public Test | `dev_003` | Dữ liệu dev_003 | 8 | 13.99 MB | 6 | 1 | 0 | Merged |
| Public Test | `dev_004` | Dữ liệu dev_004 | 8 | 2.99 MB | 7 | 0 | 0 | Merged, Summary |
| Public Test | `dev_005` | Dữ liệu dev_005 | 24 | 4.93 MB | 23 | 0 | 0 | Merged |
| Public Test | `dev_006` | Dữ liệu dev_006 | 2 | 20.11 MB | 0 | 0 | 1 | Sạch |
| Public Test | `dev_007` | Dữ liệu dev_007 | 4 | 23.94 MB | 0 | 3 | 0 | Sạch |
| Public Test | `dev_008` | Dữ liệu dev_008 | 5 | 20.53 MB | 4 | 0 | 0 | Merged, Summary |
| Public Test | `dev_009` | Dữ liệu dev_009 | 2 | 1.54 MB | 0 | 1 | 0 | Sạch |
| Public Test | `dev_010` | Dữ liệu dev_010 | 6 | 5.21 MB | 0 | 5 | 0 | Sạch |
| Public Test | `dev_011` | Dữ liệu dev_011 | 2 | 0.28 MB | 1 | 0 | 0 | Sạch |
| Public Test | `dev_012` | Dữ liệu dev_012 | 3 | 0.25 MB | 2 | 0 | 0 | Merged |
| Public Test | `dev_013` | Dữ liệu dev_013 | 4 | 1.39 MB | 3 | 0 | 0 | Merged |
| Public Test | `dev_014` | Dữ liệu dev_014 | 4 | 0.68 MB | 3 | 0 | 0 | Merged |
