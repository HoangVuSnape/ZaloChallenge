# Báo Cáo Khảo Sát Toàn Diện 21 Tệp CSV & Cơ Sở Dữ Liệu SQLite (data/train)

> **Thời điểm rà soát:** 2026-11-07 16:37:02  
> **Phạm vi khảo sát:** 100% tệp tin `.csv` (21 tệp) và `.sqlite` (1 tệp) bên trong `data/train`.  
> **Mục tiêu:** Đi sâu vào từng cột, từng giá trị, phát hiện mọi bẫy dữ liệu (dòng rác, định dạng số, ngày tháng, khóa liên kết) để lập kế hoạch cleaning chuẩn xác.

---

## 1. Bảng Tổng Hợp 21 Tệp CSV

| STT | Thư Mục / Doanh Nghiệp | Tên Tệp CSV | Dung Lượng | Số Dòng | Số Cột | Bẫy Dữ Liệu / Điểm Lưu Ý |
|---|---|---|---:|---:|---:|---|
| 1 | `train` | `calendar.csv` | 43.0 KB | **1,461** | **7** | ✓ Cấu trúc chuẩn |
| 2 | `biz_101` | `ban_hang.csv` | 5231.4 KB | **56,501** | **10** | Phân loại: Kết quả |
| 3 | `biz_110` | `danh_sach_hoa_don.csv` | 2210.2 KB | **29,317** | **8** | ⚠️ Có 1 cột dính từ khóa tổng/cộng; Phân loại: Status |
| 4 | `biz_111` | `chi_tiet_don.csv` | 4162.9 KB | **106,585** | **8** | Phân loại: Giá đơn vị |
| 5 | `biz_111` | `don_hang.csv` | 4051.8 KB | **66,469** | **9** | Phân loại: Xử lý |
| 6 | `biz_111` | `khach_hang.csv` | 23.1 KB | **200** | **15** | ⚠️ Có 1 cột dính từ khóa tổng/cộng; Phân loại: Nhóm |
| 7 | `biz_111` | `san_pham.csv` | 3.9 KB | **50** | **18** | Phân loại: Đơn vị |
| 8 | `biz_111` | `thanh_toan.csv` | 3436.8 KB | **66,195** | **5** | Phân loại: Phương thức |
| 9 | `biz_114` | `ban_hang.csv` | 2609.4 KB | **26,119** | **10** | Phân loại: Đơn vị tính |
| 10 | `biz_124` | `ton_kho.csv` | 4.4 KB | **80** | **4** | Phân loại: Đơn vị |
| 11 | `biz_125` | `ban_hang.csv` | 7830.6 KB | **79,052** | **10** | Phân loại: Trạng thái xử lý |
| 12 | `biz_127` | `chi_tiet_don.csv` | 5669.2 KB | **131,192** | **8** | ✓ Cấu trúc chuẩn |
| 13 | `biz_127` | `don_hang.csv` | 2169.0 KB | **33,874** | **10** | Phân loại: Loại bán |
| 14 | `biz_127` | `khach_hang.csv` | 16.8 KB | **200** | **14** | Phân loại: Loại hình khách |
| 15 | `biz_127` | `san_pham.csv` | 5.4 KB | **61** | **17** | Phân loại: Loại hàng hóa |
| 16 | `biz_127` | `thanh_toan.csv` | 1761.8 KB | **33,473** | **5** | ✓ Cấu trúc chuẩn |
| 17 | `biz_129` | `chi_tiet_don.csv` | 6580.3 KB | **145,479** | **9** | ✓ Cấu trúc chuẩn |
| 18 | `biz_129` | `don_hang.csv` | 2199.1 KB | **38,499** | **8** | ✓ Cấu trúc chuẩn |
| 19 | `biz_129` | `khach_hang.csv` | 20.0 KB | **220** | **15** | Phân loại: Nhóm |
| 20 | `biz_129` | `san_pham.csv` | 5.9 KB | **61** | **18** | Phân loại: Đơn vị tính |
| 21 | `biz_129` | `thanh_toan.csv` | 2004.4 KB | **38,072** | **5** | Phân loại: PTTT |

---

## 2. Khảo Sát Chi Tiết Từng Tệp CSV

### Tệp: `data/train/train/calendar.csv` (43.0 KB)

- **Quy mô:** **1,461** dòng x **7** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `date`: 0 null (0.0%)
  - `weekday`: 0 null (0.0%)
  - `lunar_day`: 0 null (0.0%)
  - `lunar_month`: 0 null (0.0%)
  - `lunar_year`: 0 null (0.0%)
  - `lunar_leap`: 0 null (0.0%)
  - `holiday`: 1,425 null (97.5%)

- **Đặc điểm cột Ngày tháng:**
  - **date:** 1,461 ngày khác nhau | Mẫu: ['2024-07-22', '2026-12-27', '2026-11-19', '2027-11-21', '2026-11-09']

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "date": "2024-01-01",
    "weekday": "1",
    "lunar_day": "20",
    "lunar_month": "11",
    "lunar_year": "2023",
    "lunar_leap": "false",
    "holiday": "Tết Dương lịch"
  },
  {
    "date": "2024-01-02",
    "weekday": "2",
    "lunar_day": "21",
    "lunar_month": "11",
    "lunar_year": "2023",
    "lunar_leap": "false",
    "holiday": null
  }
]
```

---

### Tệp: `data/train/train/data/biz_101/ban_hang.csv` (5231.4 KB)

- **Quy mô:** **56,501** dòng x **10** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `Giá bán`: 0 null (0.0%)
  - `Kết quả`: 0 null (0.0%)
  - `Nội dung`: 0 null (0.0%)
  - `Ngày tháng`: 0 null (0.0%)
  - `Đơn vị (tính)`: 0 null (0.0%)
  - `so_luong`: 0 null (0.0%)
  - `Thanh tien`: 0 null (0.0%)
  - `Quy ra ĐV lẻ`: 0 null (0.0%)
  - `Mã hóa đơn`: 0 null (0.0%)
  - `Đối tác`: 0 null (0.0%)

- **Phân bố giá trị các cột phân loại (Categorical Distributions):**
  - **Kết quả:** `Xong` (53,893), `Đã hủy` (1,714), `Đổi trả` (863), `Đang giao` (31)
  - **Đơn vị (tính):** `gói` (18,869), `chai` (12,561), `lon` (6,921), `hộp` (6,788), `kg` (2,762), `lốc` (1,990)

- **Đặc điểm cột Ngày tháng:**
  - **Ngày tháng:** 450 ngày khác nhau | Mẫu: ['13 thg 6 2025', '28 thg 2 2026', '20 thg 10 2025', '7 thg 7 2026', '4 thg 3 2026']

- **Thống kê các cột Số / Tiền (Numeric Profile):**
  - **Giá bán:** Min = `4,000`, Max = `1,200,000`, Avg = `39,908` | Dạng chuỗi gốc: `['9,000', '12,000', '126,000']`
  - **so_luong:** Min = `1`, Max = `10`, Avg = `2` | Dạng chuỗi gốc: `['6', '5', '1']`
  - **Quy ra ĐV lẻ:** Min = `1`, Max = `150`, Avg = `3` | Dạng chuỗi gốc: `['16', '36', '80']`

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "Giá bán": "560,000",
    "Kết quả": "Xong",
    "Nội dung": "Bột ngọt Ajinomoto 400g",
    "Ngày tháng": "1 thg 6 2025",
    "Đơn vị (tính)": "thùng",
    "so_luong": "1",
    "Thanh tien": "560,000",
    "Quy ra ĐV lẻ": "20",
    "Mã hóa đơn": "ORD000001",
    "Đối tác": "Khách lẻ"
  },
  {
    "Giá bán": "4,000",
    "Kết quả": "Xong",
    "Nội dung": "Mì 3 Miền tôm hùm",
    "Ngày tháng": "1 thg 6 2025",
    "Đơn vị (tính)": "gói",
    "so_luong": "1",
    "Thanh tien": "4,000",
    "Quy ra ĐV lẻ": "1",
    "Mã hóa đơn": "ORD000002",
    "Đối tác": "Khách lẻ"
  }
]
```

---

### Tệp: `data/train/train/data/biz_110/danh_sach_hoa_don.csv` (2210.2 KB)

- **Quy mô:** **29,317** dòng x **8** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `Tien hang`: 0 null (0.0%)
  - `TongTien`: 0 null (0.0%)
  - `Mã bill`: 429 null (1.5%)
  - `Bên mua`: 0 null (0.0%)
  - `Ngày giao dịch`: 429 null (1.5%)
  - `Status`: 429 null (1.5%)
  - `Da tra`: 0 null (0.0%)
  - `Chưa trả`: 0 null (0.0%)

- **Phân bố giá trị các cột phân loại (Categorical Distributions):**
  - **Status:** `Hoàn thành` (28,191), `khách hủy` (545), `None` (429), `Hoàn trả` (137), `Chờ giao` (15)

- **Đặc điểm cột Ngày tháng:**
  - **Ngày giao dịch:** 429 ngày khác nhau | Mẫu: ['24/02/2026', '22/08/2025', '02/08/2025', '03/02/2026', '09/02/2026']

- **Thống kê các cột Số / Tiền (Numeric Profile):**
  - **Da tra:** Min = `0`, Max = `6,317,000`, Avg = `130,134` | Dạng chuỗi gốc: `['263,000', '4,443,000', '60,500']`
  - **Chưa trả:** Min = `0`, Max = `0`, Avg = `0` | Dạng chuỗi gốc: `['82,000', '45,000', '155,500']`

- **⚠️ CẢNH BÁO DÒNG RÁC / DÒNG TỔNG CỘNG PHÁT HIỆN:**
  - Cột `Bên mua` xuất hiện các giá trị: `['Cộng ngày 01/05/2025', 'Cộng ngày 02/05/2025', 'Cộng ngày 03/05/2025']`

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "Tien hang": "35,000",
    "TongTien": "35,000",
    "Mã bill": "ORD000001",
    "Bên mua": "Khách lẻ",
    "Ngày giao dịch": "01/05/2025",
    "Status": "Hoàn thành",
    "Da tra": "35,000",
    "Chưa trả": "0"
  },
  {
    "Tien hang": "81,000",
    "TongTien": "81,000",
    "Mã bill": "ORD000002",
    "Bên mua": "Mai Khoa Bình",
    "Ngày giao dịch": "01/05/2025",
    "Status": "Hoàn thành",
    "Da tra": "81,000",
    "Chưa trả": "0"
  }
]
```

---

### Tệp: `data/train/train/data/biz_111/chi_tiet_don.csv` (4162.9 KB)

- **Quy mô:** **106,585** dòng x **8** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `SL quy đổi`: 0 null (0.0%)
  - `Thứ tự`: 0 null (0.0%)
  - `Giá đơn vị`: 0 null (0.0%)
  - `SL`: 0 null (0.0%)
  - `T.Tiền`: 0 null (0.0%)
  - `ID SP`: 0 null (0.0%)
  - `Ma don`: 0 null (0.0%)
  - `Đơn vị (tính)`: 0 null (0.0%)

- **Phân bố giá trị các cột phân loại (Categorical Distributions):**
  - **Giá đơn vị:** `45000` (17,755), `41000` (9,481), `35000` (8,677), `25000` (8,224), `42000` (7,688), `39000` (7,663)
  - **Đơn vị (tính):** `ly` (95,233), `phần` (8,224), `cái` (3,052), `hộp` (76)

- **Thống kê các cột Số / Tiền (Numeric Profile):**
  - **SL quy đổi:** Min = `1`, Max = `3`, Avg = `1` | Dạng chuỗi gốc: `['3', '6', '2']`
  - **SL:** Min = `1`, Max = `3`, Avg = `1` | Dạng chuỗi gốc: `['2 phần', '3', '3 cái']`
  - **T.Tiền:** Min = `7,000`, Max = `165,000`, Avg = `45,603` | Dạng chuỗi gốc: `['75000', '83000', '117000']`

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "SL quy đổi": "1",
    "Thứ tự": "1",
    "Giá đơn vị": "7000",
    "SL": "1",
    "T.Tiền": "7000",
    "ID SP": "SP0046",
    "Ma don": "ORD000001",
    "Đơn vị (tính)": "phần"
  },
  {
    "SL quy đổi": "1",
    "Thứ tự": "1",
    "Giá đơn vị": "32000",
    "SL": "1",
    "T.Tiền": "32000",
    "ID SP": "SP0005",
    "Ma don": "ORD000002",
    "Đơn vị (tính)": "ly"
  }
]
```

---

### Tệp: `data/train/train/data/biz_111/don_hang.csv` (4051.8 KB)

- **Quy mô:** **66,469** dòng x **9** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `Số KH`: 26,734 null (40.2%)
  - `Xử lý`: 0 null (0.0%)
  - `NgayBan`: 0 null (0.0%)
  - `Bán qua`: 0 null (0.0%)
  - `Còn lại`: 0 null (0.0%)
  - `Khách trả`: 0 null (0.0%)
  - `Tổng bill`: 0 null (0.0%)
  - `Phương thức TT`: 0 null (0.0%)
  - `Mã chứng từ`: 0 null (0.0%)

- **Phân bố giá trị các cột phân loại (Categorical Distributions):**
  - **Xử lý:** `completed` (64,835), `cancelled` (1,328), `returned` (275), `shipping` (31)
  - **Phương thức TT:** `cash` (26,678), `transfer` (23,155), `ewallet` (13,026), `cod` (2,856), `debt` (754)

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "Số KH": "KH0114",
    "Xử lý": "completed",
    "NgayBan": "1 thg 1 2025",
    "Bán qua": "zalo_oa",
    "Còn lại": "0",
    "Khách trả": "22000",
    "Tổng bill": "22000",
    "Phương thức TT": "transfer",
    "Mã chứng từ": "ORD000001"
  },
  {
    "Số KH": "KH0078",
    "Xử lý": "completed",
    "NgayBan": "1 thg 1 2025",
    "Bán qua": "store",
    "Còn lại": "0",
    "Khách trả": "32000",
    "Tổng bill": "32000",
    "Phương thức TT": "ewallet",
    "Mã chứng từ": "ORD000002"
  }
]
```

---

### Tệp: `data/train/train/data/biz_111/khach_hang.csv` (23.1 KB)

- **Quy mô:** **200** dòng x **15** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `ma_kh`: 0 null (0.0%)
  - `Điểm tích lũy`: 0 null (0.0%)
  - `Nhóm`: 0 null (0.0%)
  - `Trạng thái`: 0 null (0.0%)
  - `Email`: 200 null (100.0%)
  - `Ghi chú KH`: 200 null (100.0%)
  - `Mã số thuế`: 199 null (99.5%)
  - `Loại hình khách`: 0 null (0.0%)
  - `Ngày sinh`: 179 null (89.5%)
  - `CCCD`: 200 null (100.0%)
  - `Phone`: 0 null (0.0%)
  - `Người tạo`: 0 null (0.0%)
  - `Addr`: 0 null (0.0%)
  - `Khách lẻ/sỉ`: 0 null (0.0%)
  - `Tổng điểm`: 0 null (0.0%)

- **Phân bố giá trị các cột phân loại (Categorical Distributions):**
  - **Nhóm:** `lẻ` (109), `thân thiết` (67), `sỉ` (24)
  - **Trạng thái:** `Đang hoạt động` (200)
  - **Loại hình khách:** `Cá nhân` (200)

- **Đặc điểm cột Ngày tháng:**
  - **Ngày sinh:** 21 ngày khác nhau | Mẫu: ['24/04/1998', '03/08/1992', '02/06/1994', '27/07/2000', '13/03/1981']

- **⚠️ CẢNH BÁO DÒNG RÁC / DÒNG TỔNG CỘNG PHÁT HIỆN:**
  - Cột `Addr` xuất hiện các giá trị: `['47 Cộng Hòa', '160 Cộng Hòa', '427 Cộng Hòa']`

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "ma_kh": "KH0001",
    "Điểm tích lũy": "0",
    "Nhóm": "thân thiết",
    "Trạng thái": "Đang hoạt động",
    "Email": null,
    "Ghi chú KH": null,
    "Mã số thuế": null,
    "Loại hình khách": "Cá nhân",
    "Ngày sinh": null,
    "CCCD": null,
    "Phone": "0328548455",
    "Người tạo": "admin",
    "Addr": "264 Lương Định Của",
    "Khách lẻ/sỉ": "Dương Hùng Trung - 0328 548 455",
    "Tổng điểm": "0"
  },
  {
    "ma_kh": "KH0002",
    "Điểm tích lũy": "0",
    "Nhóm": "lẻ",
    "Trạng thái": "Đang hoạt động",
    "Email": null,
    "Ghi chú KH": null,
    "Mã số thuế": null,
    "Loại hình khách": "Cá nhân",
    "Ngày sinh": null,
    "CCCD": null,
    "Phone": "0799064476",
    "Người tạo": "admin",
    "Addr": "243 Nguyễn Tất Thành",
    "Khách lẻ/sỉ": "Chung Hương Nam - 0799 064 476",
    "Tổng điểm": "0"
  }
]
```

---

### Tệp: `data/train/train/data/biz_111/san_pham.csv` (3.9 KB)

- **Quy mô:** **50** dòng x **18** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `Thuộc tính`: 50 null (100.0%)
  - `Được bán trực tiếp`: 0 null (0.0%)
  - `Mã barcode`: 30 null (60.0%)
  - `SKU`: 0 null (0.0%)
  - `Hình ảnh`: 50 null (100.0%)
  - `Giá`: 0 null (0.0%)
  - `Đơn vị`: 0 null (0.0%)
  - `Loại hàng hóa`: 0 null (0.0%)
  - `Thương hiệu`: 50 null (100.0%)
  - `Nhom hang`: 0 null (0.0%)
  - `Trọng lượng`: 50 null (100.0%)
  - `Vị trí`: 50 null (100.0%)
  - `Mẫu ghi chú`: 50 null (100.0%)
  - `Mô tả sản phẩm`: 50 null (100.0%)
  - `Bảo hành`: 50 null (100.0%)
  - `Tồn nhỏ nhất`: 0 null (0.0%)
  - `Mã HH Liên quan`: 50 null (100.0%)
  - `Sản phẩm`: 0 null (0.0%)

- **Phân bố giá trị các cột phân loại (Categorical Distributions):**
  - **Đơn vị:** `ly` (44), `phần` (4), `cái` (2)
  - **Loại hàng hóa:** `Hàng hóa` (50)

- **Thống kê các cột Số / Tiền (Numeric Profile):**
  - **Giá:** Min = `7,000`, Max = `64,000`, Avg = `40,598` | Dạng chuỗi gốc: `['25000', '7000', '53500']`

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "Thuộc tính": null,
    "Được bán trực tiếp": "1",
    "Mã barcode": null,
    "SKU": "SP0001",
    "Hình ảnh": null,
    "Giá": "25000",
    "Đơn vị": "ly",
    "Loại hàng hóa": "Hàng hóa",
    "Thương hiệu": null,
    "Nhom hang": "cà phê",
    "Trọng lượng": null,
    "Vị trí": null,
    "Mẫu ghi chú": null,
    "Mô tả sản phẩm": null,
    "Bảo hành": null,
    "Tồn nhỏ nhất": "0",
    "Mã HH Liên quan": null,
    "Sản phẩm": "Cà phê đen (M)"
  },
  {
    "Thuộc tính": null,
    "Được bán trực tiếp": "1",
    "Mã barcode": null,
    "SKU": "SP0002",
    "Hình ảnh": null,
    "Giá": "31000",
    "Đơn vị": "ly",
    "Loại hàng hóa": "Hàng hóa",
    "Thương hiệu": null,
    "Nhom hang": "cà phê",
    "Trọng lượng": null,
    "Vị trí": null,
    "Mẫu ghi chú": null,
    "Mô tả sản phẩm": null,
    "Bảo hành": null,
    "Tồn nhỏ nhất": "0",
    "Mã HH Liên quan": null,
    "Sản phẩm": "Cà phê đen (L)"
  }
]
```

---

### Tệp: `data/train/train/data/biz_111/thanh_toan.csv` (3436.8 KB)

- **Quy mô:** **66,195** dòng x **5** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `Thời gian thu`: 0 null (0.0%)
  - `Phương thức`: 0 null (0.0%)
  - `Tiền`: 0 null (0.0%)
  - `Mã phiếu thu`: 0 null (0.0%)
  - `Số HĐ`: 0 null (0.0%)

- **Phân bố giá trị các cột phân loại (Categorical Distributions):**
  - **Phương thức:** `cash` (26,826), `transfer` (23,381), `ewallet` (13,146), `cod` (2,842)

- **Đặc điểm cột Ngày tháng:**
  - **Thời gian thu:** 66,134 ngày khác nhau | Mẫu: ['2025-10-29 06:03:48', '2026-06-15 11:21:25', '2026-02-28 19:31:30', '2026-01-02 07:47:22', '2025-11-17 08:16:02']

- **Thống kê các cột Số / Tiền (Numeric Profile):**
  - **Tiền:** Min = `7,000`, Max = `277,000`, Avg = `74,831` | Dạng chuỗi gốc: `['325500', '238000', '7400']`

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "Thời gian thu": "2025-01-01 06:03:59",
    "Phương thức": "transfer",
    "Tiền": "22000",
    "Mã phiếu thu": "PAY000001",
    "Số HĐ": "ORD000001"
  },
  {
    "Thời gian thu": "2025-01-01 06:56:27",
    "Phương thức": "ewallet",
    "Tiền": "32000",
    "Mã phiếu thu": "PAY000002",
    "Số HĐ": "ORD000002"
  }
]
```

---

### Tệp: `data/train/train/data/biz_114/ban_hang.csv` (2609.4 KB)

- **Quy mô:** **26,119** dòng x **10** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `Giá bán lẻ`: 0 null (0.0%)
  - `Đơn vị tính`: 0 null (0.0%)
  - `Mã GD`: 0 null (0.0%)
  - `Quy ra ĐV lẻ`: 0 null (0.0%)
  - `Sluong`: 0 null (0.0%)
  - `Sản phẩm`: 0 null (0.0%)
  - `Tổng`: 0 null (0.0%)
  - `Tên khách`: 0 null (0.0%)
  - `Ngày`: 0 null (0.0%)
  - `trang_thai`: 0 null (0.0%)

- **Phân bố giá trị các cột phân loại (Categorical Distributions):**
  - **Đơn vị tính:** `cây` (3,825), `bình` (3,463), `m3` (3,017), `bao` (2,623), `kg` (2,430), `thùng` (2,105)

- **Đặc điểm cột Ngày tháng:**
  - **Ngày:** 537 ngày khác nhau | Mẫu: ['13/11/2025', '12/01/2025', '11/04/2026', '27/08/2025', '01/05/2025']

- **Thống kê các cột Số / Tiền (Numeric Profile):**
  - **Giá bán lẻ:** Min = `1,300`, Max = `2,900,000`, Avg = `372,448` | Dạng chuỗi gốc: `['45,000', '315,000', '1,520,000']`
  - **Quy ra ĐV lẻ:** Min = `1`, Max = `1,000`, Avg = `4` | Dạng chuỗi gốc: `['17', '15', '14']`
  - **Sluong:** Min = `1`, Max = `20`, Avg = `2` | Dạng chuỗi gốc: `['17', '10', '2 cây']`

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "Giá bán lẻ": "1270000",
    "Đơn vị tính": "cuộn",
    "Mã GD": "ORD000001",
    "Quy ra ĐV lẻ": "2",
    "Sluong": "2",
    "Sản phẩm": "Dây điện Cadivi CV 2.5 cuộn 100m",
    "Tổng": "2540000",
    "Tên khách": "Tăng Chi Trang",
    "Ngày": "01/01/2025",
    "trang_thai": "đã lấy"
  },
  {
    "Giá bán lẻ": "1,200,000",
    "Đơn vị tính": "xe 4m3",
    "Mã GD": "ORD000001",
    "Quy ra ĐV lẻ": "8",
    "Sluong": "2 xe 4m3",
    "Sản phẩm": "Đá mi bụi",
    "Tổng": "2,400,000",
    "Tên khách": "Tăng Chi Trang",
    "Ngày": "01/01/2025",
    "trang_thai": "đã lấy"
  }
]
```

---

### Tệp: `data/train/train/data/biz_124/ton_kho.csv` (4.4 KB)

- **Quy mô:** **80** dòng x **4** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `ID SP`: 0 null (0.0%)
  - `Đơn vị`: 0 null (0.0%)
  - `Ton kho`: 0 null (0.0%)
  - `Hàng hóa`: 0 null (0.0%)

- **Phân bố giá trị các cột phân loại (Categorical Distributions):**
  - **Đơn vị:** `viên` (37), `gói` (12), `chai` (12), `hộp` (4), `lọ` (4), `tuýp` (4)

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "ID SP": "SP0001",
    "Đơn vị": "viên",
    "Ton kho": "112",
    "Hàng hóa": "Panadol Extra hộp 15 vỉ x 12 viên"
  },
  {
    "ID SP": "SP0002",
    "Đơn vị": "gói",
    "Ton kho": "4",
    "Hàng hóa": "Hapacol 250 hộp 24 gói"
  }
]
```

---

### Tệp: `data/train/train/data/biz_125/ban_hang.csv` (7830.6 KB)

- **Quy mô:** **79,052** dòng x **10** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `dvt`: 0 null (0.0%)
  - `Hàng bán`: 0 null (0.0%)
  - `Khách hàng (tên)`: 0 null (0.0%)
  - `Số lượng lẻ`: 0 null (0.0%)
  - `Amount`: 0 null (0.0%)
  - `Trạng thái xử lý`: 0 null (0.0%)
  - `SL bán`: 0 null (0.0%)
  - `Ngày bán`: 0 null (0.0%)
  - `Số phiếu`: 0 null (0.0%)
  - `Giá 1 đv`: 0 null (0.0%)

- **Phân bố giá trị các cột phân loại (Categorical Distributions):**
  - **Trạng thái xử lý:** `Đã hoàn thành` (77,335), `Huỷ đơn` (1,537), `Đã trả hàng` (129), `Đang xử lý` (51)

- **Đặc điểm cột Ngày tháng:**
  - **Ngày bán:** 496 ngày khác nhau | Mẫu: ['10/04/2025', '06/05/2026', '27/11/2025', '17/01/2026', '26/09/2025']

- **Thống kê các cột Số / Tiền (Numeric Profile):**
  - **Số lượng lẻ:** Min = `1`, Max = `24`, Avg = `2` | Dạng chuỗi gốc: `['4', '7', '9']`
  - **SL bán:** Min = `1`, Max = `10`, Avg = `2` | Dạng chuỗi gốc: `['9', '1', '4']`
  - **Giá 1 đv:** Min = `5,000`, Max = `720,000`, Avg = `87,114` | Dạng chuỗi gốc: `['576,000', '42,000', '82,000']`

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "dvt": "đĩa",
    "Hàng bán": "Gỏi xoài tôm nướng",
    "Khách hàng (tên)": "Hứa Hiếu Phương",
    "Số lượng lẻ": "1",
    "Amount": "125000",
    "Trạng thái xử lý": "Đã hoàn thành",
    "SL bán": "1",
    "Ngày bán": "01/01/2025",
    "Số phiếu": "ORD000001",
    "Giá 1 đv": "125,000"
  },
  {
    "dvt": "ly",
    "Hàng bán": "Trà đá",
    "Khách hàng (tên)": "Hứa Hiếu Phương",
    "Số lượng lẻ": "2",
    "Amount": "10000",
    "Trạng thái xử lý": "Đã hoàn thành",
    "SL bán": "2",
    "Ngày bán": "01/01/2025",
    "Số phiếu": "ORD000001",
    "Giá 1 đv": "5000"
  }
]
```

---

### Tệp: `data/train/train/data/biz_127/chi_tiet_don.csv` (5669.2 KB)

- **Quy mô:** **131,192** dòng x **8** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `Mã đơn hàng`: 0 null (0.0%)
  - `SoLuong`: 0 null (0.0%)
  - `No.`: 0 null (0.0%)
  - `DVT`: 0 null (0.0%)
  - `Amount`: 0 null (0.0%)
  - `Số lượng lẻ`: 0 null (0.0%)
  - `Mã mặt hàng`: 0 null (0.0%)
  - `Đơn giá (đ)`: 0 null (0.0%)

- **Thống kê các cột Số / Tiền (Numeric Profile):**
  - **Số lượng lẻ:** Min = `1`, Max = `24`, Avg = `2` | Dạng chuỗi gốc: `['10', '9', '20']`
  - **Đơn giá (đ):** Min = `5,000`, Max = `720,000`, Avg = `81,318` | Dạng chuỗi gốc: `['141000', '205000', '17000']`

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "Mã đơn hàng": "ORD000001",
    "SoLuong": "1",
    "No.": "1",
    "DVT": "phần",
    "Amount": "10.000đ",
    "Số lượng lẻ": "1",
    "Mã mặt hàng": "SP0011",
    "Đơn giá (đ)": "10000"
  },
  {
    "Mã đơn hàng": "ORD000001",
    "SoLuong": "1",
    "No.": "2",
    "DVT": "nồi",
    "Amount": "189.000đ",
    "Số lượng lẻ": "1",
    "Mã mặt hàng": "SP0004",
    "Đơn giá (đ)": "189000"
  }
]
```

---

### Tệp: `data/train/train/data/biz_127/don_hang.csv` (2169.0 KB)

- **Quy mô:** **33,874** dòng x **10** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `Còn nợ`: 0 null (0.0%)
  - `Diễn giải`: 33,874 null (100.0%)
  - `Tổng đơn`: 0 null (0.0%)
  - `Loại bán`: 0 null (0.0%)
  - `Ngày`: 0 null (0.0%)
  - `Mã chứng từ`: 0 null (0.0%)
  - `Customer ID`: 13,431 null (39.6%)
  - `Khách trả`: 0 null (0.0%)
  - `Trả bằng`: 0 null (0.0%)
  - `Tình trạng`: 0 null (0.0%)

- **Phân bố giá trị các cột phân loại (Categorical Distributions):**
  - **Loại bán:** `store` (30,435), `zalo_oa` (1,770), `phone` (1,669)

- **Đặc điểm cột Ngày tháng:**
  - **Ngày:** 515 ngày khác nhau | Mẫu: ['2026-01-28', '2026-05-11', '2026-02-19', '2026-04-18', '2026-01-20']

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "Còn nợ": "0",
    "Diễn giải": null,
    "Tổng đơn": "457000",
    "Loại bán": "store",
    "Ngày": "2025-03-01",
    "Mã chứng từ": "ORD000001",
    "Customer ID": "KH0169",
    "Khách trả": "457000",
    "Trả bằng": "cash",
    "Tình trạng": "completed"
  },
  {
    "Còn nợ": "0",
    "Diễn giải": null,
    "Tổng đơn": "347000",
    "Loại bán": "store",
    "Ngày": "2025-03-01",
    "Mã chứng từ": "ORD000002",
    "Customer ID": null,
    "Khách trả": "347000",
    "Trả bằng": "cash",
    "Tình trạng": "completed"
  }
]
```

---

### Tệp: `data/train/train/data/biz_127/khach_hang.csv` (16.8 KB)

- **Quy mô:** **200** dòng x **14** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `CCCD`: 200 null (100.0%)
  - `Tên công ty`: 200 null (100.0%)
  - `Di động`: 0 null (0.0%)
  - `Email`: 200 null (100.0%)
  - `Sinh nhật`: 155 null (77.5%)
  - `Người tạo`: 0 null (0.0%)
  - `Tổng điểm`: 0 null (0.0%)
  - `Loại hình khách`: 0 null (0.0%)
  - `Mã KH`: 0 null (0.0%)
  - `Khách hàng (tên)`: 0 null (0.0%)
  - `Điểm hiện tại`: 0 null (0.0%)
  - `MST`: 197 null (98.5%)
  - `Trạng thái`: 0 null (0.0%)
  - `Ghi chú`: 200 null (100.0%)

- **Phân bố giá trị các cột phân loại (Categorical Distributions):**
  - **Loại hình khách:** `Cá nhân` (200)
  - **Trạng thái:** `Đang hoạt động` (200)

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "CCCD": null,
    "Tên công ty": null,
    "Di động": "0912852391",
    "Email": null,
    "Sinh nhật": "28/04/1998",
    "Người tạo": "admin",
    "Tổng điểm": "0",
    "Loại hình khách": "Cá nhân",
    "Mã KH": "KH0001",
    "Khách hàng (tên)": "Hoàng Nhung Hương",
    "Điểm hiện tại": "0",
    "MST": null,
    "Trạng thái": "Đang hoạt động",
    "Ghi chú": null
  },
  {
    "CCCD": null,
    "Tên công ty": null,
    "Di động": "0354919024",
    "Email": null,
    "Sinh nhật": null,
    "Người tạo": "admin",
    "Tổng điểm": "0",
    "Loại hình khách": "Cá nhân",
    "Mã KH": "KH0002",
    "Khách hàng (tên)": "Bùi Ngọc Huy",
    "Điểm hiện tại": "0",
    "MST": null,
    "Trạng thái": "Đang hoạt động",
    "Ghi chú": null
  }
]
```

---

### Tệp: `data/train/train/data/biz_127/san_pham.csv` (5.4 KB)

- **Quy mô:** **61** dòng x **17** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `Trọng lượng`: 61 null (100.0%)
  - `Giá niêm yết`: 0 null (0.0%)
  - `Mô tả chi tiết`: 61 null (100.0%)
  - `Danh mục`: 0 null (0.0%)
  - `Ghi chú`: 61 null (100.0%)
  - `Mã sản phẩm bán`: 0 null (0.0%)
  - `Tên SP`: 0 null (0.0%)
  - `Mẫu ghi chú`: 61 null (100.0%)
  - `Mã barcode`: 45 null (73.8%)
  - `Loại hàng hóa`: 0 null (0.0%)
  - `Tồn lớn nhất`: 0 null (0.0%)
  - `Thương hiệu`: 61 null (100.0%)
  - `Thuộc tính`: 61 null (100.0%)
  - `Hình ảnh (url1,url2...)`: 61 null (100.0%)
  - `Đơn vị cơ bản`: 0 null (0.0%)
  - `Được bán trực tiếp`: 0 null (0.0%)
  - `Mã HH Liên quan`: 61 null (100.0%)

- **Phân bố giá trị các cột phân loại (Categorical Distributions):**
  - **Loại hàng hóa:** `Hàng hóa` (61)
  - **Đơn vị cơ bản:** `đĩa` (37), `nồi` (6), `lon` (6), `phần` (4), `chai` (2), `ly` (2)

- **Thống kê các cột Số / Tiền (Numeric Profile):**
  - **Giá niêm yết:** Min = `0`, Max = `303,500`, Avg = `91,205` | Dạng chuỗi gốc: `['22000', '30000', '69000']`

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "Trọng lượng": null,
    "Giá niêm yết": "52500",
    "Mô tả chi tiết": null,
    "Danh mục": "rau",
    "Ghi chú": null,
    "Mã sản phẩm bán": "SP0001",
    "Tên SP": "Rau muống xào tỏi",
    "Mẫu ghi chú": null,
    "Mã barcode": "8935659370070",
    "Loại hàng hóa": "Hàng hóa",
    "Tồn lớn nhất": "999999999",
    "Thương hiệu": null,
    "Thuộc tính": null,
    "Hình ảnh (url1,url2...)": null,
    "Đơn vị cơ bản": "đĩa",
    "Được bán trực tiếp": "1",
    "Mã HH Liên quan": null
  },
  {
    "Trọng lượng": null,
    "Giá niêm yết": "22000",
    "Mô tả chi tiết": null,
    "Danh mục": "bia",
    "Ghi chú": null,
    "Mã sản phẩm bán": "SP0002",
    "Tên SP": "Bia Tiger lon",
    "Mẫu ghi chú": null,
    "Mã barcode": null,
    "Loại hàng hóa": "Hàng hóa",
    "Tồn lớn nhất": "999999999",
    "Thương hiệu": null,
    "Thuộc tính": null,
    "Hình ảnh (url1,url2...)": null,
    "Đơn vị cơ bản": "lon",
    "Được bán trực tiếp": "1",
    "Mã HH Liên quan": null
  }
]
```

---

### Tệp: `data/train/train/data/biz_127/thanh_toan.csv` (1761.8 KB)

- **Quy mô:** **33,473** dòng x **5** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `Số CT`: 0 null (0.0%)
  - `Ngày thu`: 0 null (0.0%)
  - `Mã GD`: 0 null (0.0%)
  - `Giá trị`: 0 null (0.0%)
  - `HTTT`: 0 null (0.0%)

- **Đặc điểm cột Ngày tháng:**
  - **Ngày thu:** 33,446 ngày khác nhau | Mẫu: ['2026-04-26 17:30:23', '2026-07-27 10:58:24', '2026-07-28 19:58:22', '2026-03-01 11:46:27', '2025-10-13 20:58:25']

- **Thống kê các cột Số / Tiền (Numeric Profile):**
  - **Giá trị:** Min = `10,000`, Max = `3,235,000`, Avg = `516,552` | Dạng chuỗi gốc: `['2108000', '609500', '2071000']`

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "Số CT": "ORD000001",
    "Ngày thu": "2025-03-01 07:15:59",
    "Mã GD": "PAY000001",
    "Giá trị": "457000",
    "HTTT": "cash"
  },
  {
    "Số CT": "ORD000002",
    "Ngày thu": "2025-03-01 07:22:30",
    "Mã GD": "PAY000002",
    "Giá trị": "347000",
    "HTTT": "cash"
  }
]
```

---

### Tệp: `data/train/train/data/biz_129/chi_tiet_don.csv` (6580.3 KB)

- **Quy mô:** **145,479** dòng x **9** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `Tiền bán`: 0 null (0.0%)
  - `TT dòng`: 0 null (0.0%)
  - `S.L`: 0 null (0.0%)
  - `Mã hàng bán`: 0 null (0.0%)
  - `Quy ra ĐV lẻ`: 0 null (0.0%)
  - `Số CT`: 0 null (0.0%)
  - `Giảm giá`: 0 null (0.0%)
  - `Giá 1 đv`: 0 null (0.0%)
  - `ĐV tính`: 0 null (0.0%)

- **Thống kê các cột Số / Tiền (Numeric Profile):**
  - **Tiền bán:** Min = `5,000`, Max = `990,000`, Avg = `128,688` | Dạng chuỗi gốc: `['693.000đ', '384.000đ', '356.000đ']`
  - **Quy ra ĐV lẻ:** Min = `1`, Max = `24`, Avg = `2` | Dạng chuỗi gốc: `['1', '8', '3']`
  - **Giảm giá:** Min = `0`, Max = `60,000`, Avg = `181` | Dạng chuỗi gốc: `['11000', '6000', '3000']`
  - **Giá 1 đv:** Min = `5,000`, Max = `720,000`, Avg = `84,162` | Dạng chuỗi gốc: `['91000', '97000', '96000']`

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "Tiền bán": "50.000đ",
    "TT dòng": "1",
    "S.L": "1",
    "Mã hàng bán": "SP0001",
    "Quy ra ĐV lẻ": "1",
    "Số CT": "ORD000001",
    "Giảm giá": "0",
    "Giá 1 đv": "50000",
    "ĐV tính": "đĩa"
  },
  {
    "Tiền bán": "99.000đ",
    "TT dòng": "2",
    "S.L": "1",
    "Mã hàng bán": "SP0023",
    "Quy ra ĐV lẻ": "1",
    "Số CT": "ORD000001",
    "Giảm giá": "0",
    "Giá 1 đv": "99000",
    "ĐV tính": "đĩa"
  }
]
```

---

### Tệp: `data/train/train/data/biz_129/don_hang.csv` (2199.1 KB)

- **Quy mô:** **38,499** dòng x **8** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `Hình thức thanh toán`: 0 null (0.0%)
  - `Dư nợ`: 0 null (0.0%)
  - `Thanh toán`: 0 null (0.0%)
  - `Tình trạng đơn`: 0 null (0.0%)
  - `Số phiếu`: 0 null (0.0%)
  - `Mã khách mua`: 15,190 null (39.5%)
  - `Phải thu`: 0 null (0.0%)
  - `Ngày bán`: 0 null (0.0%)

- **Đặc điểm cột Ngày tháng:**
  - **Ngày bán:** 591 ngày khác nhau | Mẫu: ['2025-01-09', '2026-03-25', '2025-08-30', '2025-11-26', '2026-03-16']

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "Hình thức thanh toán": "transfer",
    "Dư nợ": "0",
    "Thanh toán": "149000",
    "Tình trạng đơn": "completed",
    "Số phiếu": "ORD000001",
    "Mã khách mua": "KH0180",
    "Phải thu": "149000",
    "Ngày bán": "2025-01-01"
  },
  {
    "Hình thức thanh toán": "cash",
    "Dư nợ": "0",
    "Thanh toán": "20000",
    "Tình trạng đơn": "completed",
    "Số phiếu": "ORD000002",
    "Mã khách mua": null,
    "Phải thu": "20000",
    "Ngày bán": "2025-01-01"
  }
]
```

---

### Tệp: `data/train/train/data/biz_129/khach_hang.csv` (20.0 KB)

- **Quy mô:** **220** dòng x **15** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `Ghi chú KH`: 220 null (100.0%)
  - `Ngày sinh`: 188 null (85.5%)
  - `Điểm hiện tại`: 0 null (0.0%)
  - `Nhóm`: 0 null (0.0%)
  - `Tổng điểm`: 0 null (0.0%)
  - `KH`: 0 null (0.0%)
  - `Email`: 220 null (100.0%)
  - `Mã số thuế`: 216 null (98.2%)
  - `Người tạo`: 0 null (0.0%)
  - `Công ty`: 220 null (100.0%)
  - `Số điện thoại`: 0 null (0.0%)
  - `Số CMND/CCCD`: 220 null (100.0%)
  - `Đối tượng KH`: 0 null (0.0%)
  - `Trạng thái`: 0 null (0.0%)
  - `Mã khách lẻ/sỉ`: 0 null (0.0%)

- **Phân bố giá trị các cột phân loại (Categorical Distributions):**
  - **Nhóm:** `lẻ` (132), `thân thiết` (70), `sỉ` (18)
  - **Trạng thái:** `Đang hoạt động` (220)

- **Đặc điểm cột Ngày tháng:**
  - **Ngày sinh:** 32 ngày khác nhau | Mẫu: ['09/06/1996', '05/04/1998', '29/07/1992', '28/08/1974', '21/04/1997']

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "Ghi chú KH": null,
    "Ngày sinh": null,
    "Điểm hiện tại": "0",
    "Nhóm": "lẻ",
    "Tổng điểm": "0",
    "KH": "Hứa Hoàng Bích",
    "Email": null,
    "Mã số thuế": null,
    "Người tạo": "admin",
    "Công ty": null,
    "Số điện thoại": "0795313385",
    "Số CMND/CCCD": null,
    "Đối tượng KH": "Cá nhân",
    "Trạng thái": "Đang hoạt động",
    "Mã khách lẻ/sỉ": "KH0001"
  },
  {
    "Ghi chú KH": null,
    "Ngày sinh": null,
    "Điểm hiện tại": "0",
    "Nhóm": "lẻ",
    "Tổng điểm": "0",
    "KH": "Bùi Bảo Khánh",
    "Email": null,
    "Mã số thuế": null,
    "Người tạo": "admin",
    "Công ty": null,
    "Số điện thoại": "0793202741",
    "Số CMND/CCCD": null,
    "Đối tượng KH": "Cá nhân",
    "Trạng thái": "Đang hoạt động",
    "Mã khách lẻ/sỉ": "KH0002"
  }
]
```

---

### Tệp: `data/train/train/data/biz_129/san_pham.csv` (5.9 KB)

- **Quy mô:** **61** dòng x **18** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `Bảo hành`: 61 null (100.0%)
  - `Giá hiện tại`: 0 null (0.0%)
  - `Mã vạch EAN`: 11 null (18.0%)
  - `Mã HH Liên quan`: 61 null (100.0%)
  - `Đơn vị tính`: 0 null (0.0%)
  - `Tên sản phẩm`: 0 null (0.0%)
  - `Vị trí kệ`: 61 null (100.0%)
  - `Nhom hang`: 0 null (0.0%)
  - `Mô tả chi tiết`: 61 null (100.0%)
  - `Ghi chú`: 61 null (100.0%)
  - `Mẫu ghi chú`: 61 null (100.0%)
  - `Được bán trực tiếp`: 0 null (0.0%)
  - `Mã HH`: 0 null (0.0%)
  - `Loại hàng hóa`: 0 null (0.0%)
  - `Thuộc tính`: 61 null (100.0%)
  - `Thương hiệu`: 61 null (100.0%)
  - `Hình ảnh`: 61 null (100.0%)
  - `Định mức tồn tối đa`: 0 null (0.0%)

- **Phân bố giá trị các cột phân loại (Categorical Distributions):**
  - **Đơn vị tính:** `đĩa` (37), `nồi` (6), `lon` (6), `phần` (4), `chai` (2), `con` (2)
  - **Loại hàng hóa:** `Hàng hóa` (61)

- **Thống kê các cột Số / Tiền (Numeric Profile):**
  - **Giá hiện tại:** Min = `0`, Max = `318,500`, Avg = `92,000` | Dạng chuỗi gốc: `['152000', '41000', '23000']`

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "Bảo hành": null,
    "Giá hiện tại": "52500",
    "Mã vạch EAN": "8937586855798",
    "Mã HH Liên quan": null,
    "Đơn vị tính": "đĩa",
    "Tên sản phẩm": "Rau muống xào tỏi",
    "Vị trí kệ": null,
    "Nhom hang": "rau",
    "Mô tả chi tiết": null,
    "Ghi chú": null,
    "Mẫu ghi chú": null,
    "Được bán trực tiếp": "1",
    "Mã HH": "SP0001",
    "Loại hàng hóa": "Hàng hóa",
    "Thuộc tính": null,
    "Thương hiệu": null,
    "Hình ảnh": null,
    "Định mức tồn tối đa": "999999999"
  },
  {
    "Bảo hành": null,
    "Giá hiện tại": "23000",
    "Mã vạch EAN": "8938254717905",
    "Mã HH Liên quan": null,
    "Đơn vị tính": "lon",
    "Tên sản phẩm": "Bia Tiger lon",
    "Vị trí kệ": null,
    "Nhom hang": "bia",
    "Mô tả chi tiết": null,
    "Ghi chú": null,
    "Mẫu ghi chú": null,
    "Được bán trực tiếp": "1",
    "Mã HH": "SP0002",
    "Loại hàng hóa": "Hàng hóa",
    "Thuộc tính": null,
    "Thương hiệu": null,
    "Hình ảnh": null,
    "Định mức tồn tối đa": "999999999"
  }
]
```

---

### Tệp: `data/train/train/data/biz_129/thanh_toan.csv` (2004.4 KB)

- **Quy mô:** **38,072** dòng x **5** cột
- **Danh sách cột & Tỷ lệ Null:**
  - `Mã GD`: 0 null (0.0%)
  - `PTTT`: 0 null (0.0%)
  - `Tiền`: 0 null (0.0%)
  - `Mã giao dịch`: 0 null (0.0%)
  - `Thời điểm`: 0 null (0.0%)

- **Phân bố giá trị các cột phân loại (Categorical Distributions):**
  - **PTTT:** `cash` (17,068), `transfer` (15,306), `ewallet` (3,834), `cod` (1,864)

- **Thống kê các cột Số / Tiền (Numeric Profile):**
  - **Tiền:** Min = `10,000`, Max = `3,852,000`, Avg = `508,669` | Dạng chuỗi gốc: `['946000', '1225500', '3406000']`

- **Mẫu 2 bản ghi đầu tiên (JSON):**
```json
[
  {
    "Mã GD": "PAY000001",
    "PTTT": "transfer",
    "Tiền": "149000",
    "Mã giao dịch": "ORD000001",
    "Thời điểm": "2025-01-01 07:22:55"
  },
  {
    "Mã GD": "PAY000002",
    "PTTT": "cash",
    "Tiền": "20000",
    "Mã giao dịch": "ORD000002",
    "Thời điểm": "2025-01-01 07:37:55"
  }
]
```

---

## 3. Khảo Sát Chi Tiết Cơ Sở Dữ Liệu SQLite (`biz_123/pos.sqlite`)

- **Đường dẫn:** `data/train/train/data/biz_123/pos.sqlite` (18156.0 KB, ~18 MB)
- **Tổng số bảng quan hệ:** **17 bảng**
- **Views:** Không có views

| Bảng SQLite | Số Dòng | Số Cột | Khóa Chính (PK) | Khóa Ngoại (Foreign Keys) |
|---|---:|---:|---|---|
| `chi_nhanh` | **1** | 5 | `—` | `—` |
| `nhan_vien` | **3** | 7 | `—` | `—` |
| `khach_hang` | **300** | 18 | `—` | `—` |
| `nha_cung_cap` | **5** | 5 | `—` | `—` |
| `san_pham` | **80** | 22 | `—` | `—` |
| `don_vi_sp` | **83** | 5 | `—` | `—` |
| `phieu_nhap` | **540** | 8 | `—` | `—` |
| `chi_tiet_nhap` | **2,953** | 9 | `—` | `—` |
| `don_hang` | **33,630** | 22 | `—` | `—` |
| `chi_tiet_don` | **64,149** | 11 | `—` | `—` |
| `thanh_toan` | **33,816** | 7 | `—` | `—` |
| `tra_hang` | **273** | 7 | `—` | `—` |
| `the_kho` | **65,514** | 10 | `—` | `—` |
| `lich_su_gia` | **109** | 4 | `—` | `—` |
| `lo_hang` | **2,953** | 7 | `—` | `—` |
| `chi_tiet_don_lo` | **64,422** | 6 | `—` | `—` |
| `thong_tin_thuoc` | **80** | 4 | `—` | `—` |

### Chi Tiết Cột & Mẫu Dữ Liệu Từng Bảng Trong SQLite

#### Bảng `chi_nhanh` (1 dòng)
- **Cột:** `IDCuaHang` (TEXT), `MaChiNhanh` (TEXT), `TenGoi` (TEXT), `DiaChiLienHe` (TEXT), `NgayKhaiTruong` (TEXT)
- **Mẫu bản ghi:**
```json
[
  {
    "IDCuaHang": "biz_123",
    "MaChiNhanh": "CN1",
    "TenGoi": "Nhà thuốc Lan",
    "DiaChiLienHe": "126 Lê Đức Thọ",
    "NgayKhaiTruong": "2021-08-15"
  }
]
```

#### Bảng `nhan_vien` (3 dòng)
- **Cột:** `IDCuaHang` (TEXT), `MaNhanVien` (TEXT), `TenGoi` (TEXT), `MaChiNhanh` (TEXT), `ChucVu` (TEXT), `NgayNhanViec` (TEXT), `NgayThoiViec` (TEXT)
- **Mẫu bản ghi:**
```json
[
  {
    "IDCuaHang": "biz_123",
    "MaNhanVien": "NV001",
    "TenGoi": "La Thu Quân",
    "MaChiNhanh": "CN1",
    "ChucVu": "owner",
    "NgayNhanViec": "2024-01-31",
    "NgayThoiViec": null
  },
  {
    "IDCuaHang": "biz_123",
    "MaNhanVien": "NV002",
    "TenGoi": "Phùng Thu Trang",
    "MaChiNhanh": "CN1",
    "ChucVu": "cashier",
    "NgayNhanViec": "2024-03-24",
    "NgayThoiViec": null
  }
]
```

#### Bảng `khach_hang` (300 dòng)
- **Cột:** `trang_thai_kh` (TEXT), `cccd` (TEXT), `IDCuaHang` (TEXT), `diem_hien_tai` (TEXT), `MaKhachHang` (TEXT), `ghi_chu_kh` (TEXT), `ngay_sinh` (TEXT), `email` (TEXT), `TenGoi` (TEXT), `SoDienThoai` (TEXT), `NamNu` (TEXT), `nguoi_tao` (TEXT), `LoaiKhachHang` (TEXT), `cong_ty` (TEXT), `tong_diem` (TEXT), `TaoLuc` (TEXT), `loai_hinh_kh` (TEXT), `DiaChiLienHe` (TEXT)
- **Mẫu bản ghi:**
```json
[
  {
    "trang_thai_kh": "Đang hoạt động",
    "cccd": null,
    "IDCuaHang": "biz_123",
    "diem_hien_tai": "0",
    "MaKhachHang": "KH0001",
    "ghi_chu_kh": null,
    "ngay_sinh": null,
    "email": null,
    "TenGoi": "Triệu Lan Đức",
    "SoDienThoai": "0790921597",
    "NamNu": null,
    "nguoi_tao": "admin",
    "LoaiKhachHang": "lẻ",
    "cong_ty": null,
    "tong_diem": "0",
    "TaoLuc": "2024-05-08",
    "loai_hinh_kh": "Cá nhân",
    "DiaChiLienHe": "199 Nguyễn Oanh"
  },
  {
    "trang_thai_kh": "Đang hoạt động",
    "cccd": null,
    "IDCuaHang": "biz_123",
    "diem_hien_tai": "0",
    "MaKhachHang": "KH0002",
    "ghi_chu_kh": null,
    "ngay_sinh": "27/06/1972",
    "email": null,
    "TenGoi": "Bùi Phương Dương",
    "SoDienThoai": "0977966909",
    "NamNu": null,
    "nguoi_tao": "admin",
    "LoaiKhachHang": "sỉ",
    "cong_ty": null,
    "tong_diem": "0",
    "TaoLuc": "2024-10-19",
    "loai_hinh_kh": "Cá nhân",
    "DiaChiLienHe": "80 Phạm Văn Đồng"
  }
]
```

#### Bảng `nha_cung_cap` (5 dòng)
- **Cột:** `IDCuaHang` (TEXT), `MaNhaCungCap` (TEXT), `TenGoi` (TEXT), `SoDienThoai` (TEXT), `DiaChiLienHe` (TEXT)
- **Mẫu bản ghi:**
```json
[
  {
    "IDCuaHang": "biz_123",
    "MaNhaCungCap": "NCC001",
    "TenGoi": "Cty Trịnh Thắng",
    "SoDienThoai": "0351807815",
    "DiaChiLienHe": "608 Mai Chí Thọ"
  },
  {
    "IDCuaHang": "biz_123",
    "MaNhaCungCap": "NCC002",
    "TenGoi": "Cty Tăng Giang",
    "SoDienThoai": "0939278825",
    "DiaChiLienHe": "997 Tỉnh Lộ 10"
  }
]
```

#### Bảng `san_pham` (80 dòng)
- **Cột:** `hinh_anh` (TEXT), `ma_vach_ean` (TEXT), `bao_hanh` (TEXT), `ban_truc_tiep` (TEXT), `IDCuaHang` (TEXT), `MaHangHoa` (TEXT), `ghi_chu_hh` (TEXT), `vi_tri` (TEXT), `TenGoi` (TEXT), `DanhMuc` (TEXT), `loai_hang_hoa` (TEXT), `ton_nho_nhat` (TEXT), `thuong_hieu` (TEXT), `DonViCoSo` (TEXT), `GiaBanLe` (INTEGER), `GiaVonHang` (INTEGER), `mau_ghi_chu` (TEXT), `mo_ta` (TEXT), `TyLeThue` (INTEGER), `ConKinhDoanh` (INTEGER), `TaoLuc` (TEXT), `ton_lon_nhat` (TEXT)
- **Mẫu bản ghi:**
```json
[
  {
    "hinh_anh": null,
    "ma_vach_ean": "8937439774399",
    "bao_hanh": null,
    "ban_truc_tiep": "1",
    "IDCuaHang": "biz_123",
    "MaHangHoa": "SP0001",
    "ghi_chu_hh": null,
    "vi_tri": null,
    "TenGoi": "Panadol Extra hộp 15 vỉ x 12 viên",
    "DanhMuc": "giảm đau hạ sốt",
    "loai_hang_hoa": "Hàng hóa",
    "ton_nho_nhat": "0",
    "thuong_hieu": null,
    "DonViCoSo": "viên",
    "GiaBanLe": 1400,
    "GiaVonHang": 1100,
    "mau_ghi_chu": null,
    "mo_ta": null,
    "TyLeThue": 0,
    "ConKinhDoanh": 1,
    "TaoLuc": "2024-03-01",
    "ton_lon_nhat": "999999999"
  },
  {
    "hinh_anh": null,
    "ma_vach_ean": null,
    "bao_hanh": null,
    "ban_truc_tiep": "1",
    "IDCuaHang": "biz_123",
    "MaHangHoa": "SP0002",
    "ghi_chu_hh": null,
    "vi_tri": null,
    "TenGoi": "Hapacol 250 hộp 24 gói",
    "DanhMuc": "giảm đau hạ sốt",
    "loai_hang_hoa": "Hàng hóa",
    "ton_nho_nhat": "0",
    "thuong_hieu": null,
    "DonViCoSo": "gói",
    "GiaBanLe": 2000,
    "GiaVonHang": 1516,
    "mau_ghi_chu": null,
    "mo_ta": null,
    "TyLeThue": 8,
    "ConKinhDoanh": 1,
    "TaoLuc": "2023-02-21",
    "ton_lon_nhat": "999999999"
  }
]
```

#### Bảng `don_vi_sp` (83 dòng)
- **Cột:** `IDCuaHang` (TEXT), `MaHangHoa` (TEXT), `DonViTinh` (TEXT), `HeSoQuyDoi` (INTEGER), `GiaDonVi` (INTEGER)
- **Mẫu bản ghi:**
```json
[
  {
    "IDCuaHang": "biz_123",
    "MaHangHoa": "SP0001",
    "DonViTinh": "hộp",
    "HeSoQuyDoi": 180,
    "GiaDonVi": 252000
  },
  {
    "IDCuaHang": "biz_123",
    "MaHangHoa": "SP0001",
    "DonViTinh": "vỉ",
    "HeSoQuyDoi": 12,
    "GiaDonVi": 16800
  }
]
```

#### Bảng `phieu_nhap` (540 dòng)
- **Cột:** `IDCuaHang` (TEXT), `MaPhieuNhap` (TEXT), `MaNhaCungCap` (TEXT), `MaChiNhanh` (TEXT), `NgayNhapKho` (TEXT), `TinhTrang` (TEXT), `TongGiaTriNhap` (INTEGER), `DienGiai` (TEXT)
- **Mẫu bản ghi:**
```json
[
  {
    "IDCuaHang": "biz_123",
    "MaPhieuNhap": "PN00001",
    "MaNhaCungCap": "NCC003",
    "MaChiNhanh": "CN1",
    "NgayNhapKho": "2025-01-01",
    "TinhTrang": "received",
    "TongGiaTriNhap": 171276600,
    "DienGiai": "nhập đầu kỳ"
  },
  {
    "IDCuaHang": "biz_123",
    "MaPhieuNhap": "PN00002",
    "MaNhaCungCap": "NCC001",
    "MaChiNhanh": "CN1",
    "NgayNhapKho": "2025-01-02",
    "TinhTrang": "received",
    "TongGiaTriNhap": 200000,
    "DienGiai": null
  }
]
```

#### Bảng `chi_tiet_nhap` (2,953 dòng)
- **Cột:** `IDCuaHang` (TEXT), `MaPhieuNhap` (TEXT), `SoThuTu` (INTEGER), `MaHangHoa` (TEXT), `DonViTinh` (TEXT), `SL` (INTEGER), `DonGiaNhap` (INTEGER), `MaLo` (TEXT), `HanSuDung` (TEXT)
- **Mẫu bản ghi:**
```json
[
  {
    "IDCuaHang": "biz_123",
    "MaPhieuNhap": "PN00001",
    "SoThuTu": 1,
    "MaHangHoa": "SP0001",
    "DonViTinh": "hộp",
    "SL": 2,
    "DonGiaNhap": 198000,
    "MaLo": "U2501782",
    "HanSuDung": "2027-02-07"
  },
  {
    "IDCuaHang": "biz_123",
    "MaPhieuNhap": "PN00001",
    "SoThuTu": 2,
    "MaHangHoa": "SP0002",
    "DonViTinh": "hộp",
    "SL": 9,
    "DonGiaNhap": 36000,
    "MaLo": "I2501228",
    "HanSuDung": "2027-05-14"
  }
]
```

#### Bảng `don_hang` (33,630 dòng)
- **Cột:** `IDCuaHang` (TEXT), `MaHoaDon` (TEXT), `MaChiNhanh` (TEXT), `MaKhachHang` (TEXT), `MaNhanVien` (TEXT), `MaCaLam` (TEXT), `KenhBanHang` (TEXT), `ThoiGianLap` (TEXT), `NgayLap` (TEXT), `TinhTrang` (TEXT), `TongTienHang` (INTEGER), `ChietKhau` (INTEGER), `PhiVanChuyen` (INTEGER), `ThueGTGT` (INTEGER), `TongThanhToan` (INTEGER), `KhachDaTra` (INTEGER), `ConPhaiThu` (INTEGER), `PhuongThucTT` (TEXT), `SoHoaDonDienTu` (TEXT), `TinhTrangHDDT` (TEXT), `MaKhuyenMai` (TEXT), `DienGiai` (TEXT)
- **Mẫu bản ghi:**
```json
[
  {
    "IDCuaHang": "biz_123",
    "MaHoaDon": "ORD000001",
    "MaChiNhanh": "CN1",
    "MaKhachHang": "KH0109",
    "MaNhanVien": "NV002",
    "MaCaLam": "CA202501011",
    "KenhBanHang": "store",
    "ThoiGianLap": "2025-01-01 06:03:04",
    "NgayLap": "01/01/2025",
    "TinhTrang": "completed",
    "TongTienHang": 545000,
    "ChietKhau": 10000,
    "PhiVanChuyen": 0,
    "ThueGTGT": 0,
    "TongThanhToan": 535000,
    "KhachDaTra": 535000,
    "ConPhaiThu": 0,
    "PhuongThucTT": "transfer",
    "SoHoaDonDienTu": null,
    "TinhTrangHDDT": null,
    "MaKhuyenMai": "KM01",
    "DienGiai": null
  },
  {
    "IDCuaHang": "biz_123",
    "MaHoaDon": "ORD000002",
    "MaChiNhanh": "CN1",
    "MaKhachHang": "KH0045",
    "MaNhanVien": "NV002",
    "MaCaLam": "CA202501011",
    "KenhBanHang": "store",
    "ThoiGianLap": "2025-01-01 06:28:42",
    "NgayLap": "1 thg 1 2025",
    "TinhTrang": "completed",
    "TongTienHang": 65000,
    "ChietKhau": 0,
    "PhiVanChuyen": 0,
    "ThueGTGT": 0,
    "TongThanhToan": 65000,
    "KhachDaTra": 65000,
    "ConPhaiThu": 0,
    "PhuongThucTT": "cash",
    "SoHoaDonDienTu": null,
    "TinhTrangHDDT": null,
    "MaKhuyenMai": null,
    "DienGiai": null
  }
]
```

#### Bảng `chi_tiet_don` (64,149 dòng)
- **Cột:** `IDCuaHang` (TEXT), `MaHoaDon` (TEXT), `SoThuTu` (INTEGER), `MaHangHoa` (TEXT), `DonViTinh` (TEXT), `SL` (INTEGER), `SLQuyDoi` (INTEGER), `GiaDonVi` (INTEGER), `ChietKhau` (INTEGER), `TriGia` (INTEGER), `GiaVonLucBan` (INTEGER)
- **Mẫu bản ghi:**
```json
[
  {
    "IDCuaHang": "biz_123",
    "MaHoaDon": "ORD000001",
    "SoThuTu": 1,
    "MaHangHoa": "SP0080",
    "DonViTinh": "hộp",
    "SL": 1,
    "SLQuyDoi": 1,
    "GiaDonVi": 371000,
    "ChietKhau": 0,
    "TriGia": 371000,
    "GiaVonLucBan": 238000
  },
  {
    "IDCuaHang": "biz_123",
    "MaHoaDon": "ORD000001",
    "SoThuTu": 2,
    "MaHangHoa": "SP0038",
    "DonViTinh": "chai",
    "SL": 3,
    "SLQuyDoi": 3,
    "GiaDonVi": 58000,
    "ChietKhau": 0,
    "TriGia": 174000,
    "GiaVonLucBan": 47000
  }
]
```

#### Bảng `thanh_toan` (33,816 dòng)
- **Cột:** `IDCuaHang` (TEXT), `MaPhieuThu` (TEXT), `MaHoaDon` (TEXT), `NgayGioThu` (TEXT), `SoTienThu` (INTEGER), `PhuongThuc` (TEXT), `DienGiai` (TEXT)
- **Mẫu bản ghi:**
```json
[
  {
    "IDCuaHang": "biz_123",
    "MaPhieuThu": "PAY000001",
    "MaHoaDon": "ORD000001",
    "NgayGioThu": "2025-01-01 06:03:04",
    "SoTienThu": 535000,
    "PhuongThuc": "transfer",
    "DienGiai": null
  },
  {
    "IDCuaHang": "biz_123",
    "MaPhieuThu": "PAY000002",
    "MaHoaDon": "ORD000002",
    "NgayGioThu": "2025-01-01 06:28:42",
    "SoTienThu": 65000,
    "PhuongThuc": "cash",
    "DienGiai": null
  }
]
```

#### Bảng `tra_hang` (273 dòng)
- **Cột:** `IDCuaHang` (TEXT), `MaPhieuTra` (TEXT), `MaHoaDon` (TEXT), `NgayGioTra` (TEXT), `NguyenNhan` (TEXT), `TienHoanTra` (INTEGER), `CachHoanTien` (TEXT)
- **Mẫu bản ghi:**
```json
[
  {
    "IDCuaHang": "biz_123",
    "MaPhieuTra": "TH00001",
    "MaHoaDon": "ORD000047",
    "NgayGioTra": "2025-01-05 08:52:25",
    "NguyenNhan": "gần hết hạn",
    "TienHoanTra": 1200,
    "CachHoanTien": "cash"
  },
  {
    "IDCuaHang": "biz_123",
    "MaPhieuTra": "TH00002",
    "MaHoaDon": "ORD000265",
    "NgayGioTra": "2025-01-06 18:36:32",
    "NguyenNhan": "gần hết hạn",
    "TienHoanTra": 80400,
    "CachHoanTien": "cash"
  }
]
```

#### Bảng `the_kho` (65,514 dòng)
- **Cột:** `IDCuaHang` (TEXT), `MaGiaoDichKho` (TEXT), `MaHangHoa` (TEXT), `MaChiNhanh` (TEXT), `NgayGioPhatSinh` (TEXT), `LoaiGiaoDich` (TEXT), `SLQuyDoi` (INTEGER), `KieuChungTu` (TEXT), `MaChungTu` (TEXT), `TonCuoi` (INTEGER)
- **Mẫu bản ghi:**
```json
[
  {
    "IDCuaHang": "biz_123",
    "MaGiaoDichKho": "MV0000001",
    "MaHangHoa": "SP0001",
    "MaChiNhanh": "CN1",
    "NgayGioPhatSinh": "2025-01-01 06:00:00",
    "LoaiGiaoDich": "in_purchase",
    "SLQuyDoi": 360,
    "KieuChungTu": "purchase",
    "MaChungTu": "PN00001",
    "TonCuoi": 360
  },
  {
    "IDCuaHang": "biz_123",
    "MaGiaoDichKho": "MV0000002",
    "MaHangHoa": "SP0002",
    "MaChiNhanh": "CN1",
    "NgayGioPhatSinh": "2025-01-01 06:00:00",
    "LoaiGiaoDich": "in_purchase",
    "SLQuyDoi": 216,
    "KieuChungTu": "purchase",
    "MaChungTu": "PN00001",
    "TonCuoi": 216
  }
]
```

#### Bảng `lich_su_gia` (109 dòng)
- **Cột:** `IDCuaHang` (TEXT), `MaHangHoa` (TEXT), `NgayApDung` (TEXT), `GiaBanLe` (INTEGER)
- **Mẫu bản ghi:**
```json
[
  {
    "IDCuaHang": "biz_123",
    "MaHangHoa": "SP0001",
    "NgayApDung": "2025-01-01",
    "GiaBanLe": 1400
  },
  {
    "IDCuaHang": "biz_123",
    "MaHangHoa": "SP0002",
    "NgayApDung": "2025-01-01",
    "GiaBanLe": 2000
  }
]
```

#### Bảng `lo_hang` (2,953 dòng)
- **Cột:** `IDCuaHang` (TEXT), `MaHangHoa` (TEXT), `MaLo` (TEXT), `MaPhieuNhap` (TEXT), `HanSuDung` (TEXT), `SLNhapQuyDoi` (INTEGER), `DonGiaNhap` (INTEGER)
- **Mẫu bản ghi:**
```json
[
  {
    "IDCuaHang": "biz_123",
    "MaHangHoa": "SP0001",
    "MaLo": "B2506748",
    "MaPhieuNhap": "PN00164",
    "HanSuDung": "2027-04-15",
    "SLNhapQuyDoi": 360,
    "DonGiaNhap": 1000
  },
  {
    "IDCuaHang": "biz_123",
    "MaHangHoa": "SP0001",
    "MaLo": "B2601174",
    "MaPhieuNhap": "PN00365",
    "HanSuDung": "2026-06-26",
    "SLNhapQuyDoi": 360,
    "DonGiaNhap": 1000
  }
]
```

#### Bảng `chi_tiet_don_lo` (64,422 dòng)
- **Cột:** `IDCuaHang` (TEXT), `MaHoaDon` (TEXT), `SoThuTu` (INTEGER), `MaLo` (TEXT), `SLQuyDoi` (INTEGER), `SLTraQuyDoi` (INTEGER)
- **Mẫu bản ghi:**
```json
[
  {
    "IDCuaHang": "biz_123",
    "MaHoaDon": "ORD000001",
    "SoThuTu": 1,
    "MaLo": "J2501289",
    "SLQuyDoi": 1,
    "SLTraQuyDoi": 0
  },
  {
    "IDCuaHang": "biz_123",
    "MaHoaDon": "ORD000001",
    "SoThuTu": 2,
    "MaLo": "E2501445",
    "SLQuyDoi": 3,
    "SLTraQuyDoi": 0
  }
]
```

#### Bảng `thong_tin_thuoc` (80 dòng)
- **Cột:** `IDCuaHang` (TEXT), `MaHangHoa` (TEXT), `ThanhPhanChinh` (TEXT), `BanTheoDon` (INTEGER)
- **Mẫu bản ghi:**
```json
[
  {
    "IDCuaHang": "biz_123",
    "MaHangHoa": "SP0001",
    "ThanhPhanChinh": "Paracetamol + Cafein",
    "BanTheoDon": 0
  },
  {
    "IDCuaHang": "biz_123",
    "MaHangHoa": "SP0002",
    "ThanhPhanChinh": "Paracetamol",
    "BanTheoDon": 0
  }
]
```

