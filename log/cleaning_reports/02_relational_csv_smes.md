# Báo Cáo Khảo Sát Chi Tiết & Kế Hoạch Cleaning: Nhóm Relational Multi-CSV

> **Nhóm:** Relational Multi-CSV  
> **Danh sách SME:** `biz_111`, `biz_127`, `biz_129`  
> **Thời gian tạo:** 2026-11-07 16:14:09

---

## Doanh Nghiệp `biz_111`: Dữ liệu biz_111

- **Mô tả:** # Dữ liệu biz_111
- **Tổng số file:** 5 tệp tin

### Chi Tiết Từng Tệp Tin & Bảng Dữ Liệu

#### Tệp `chi_tiet_don.csv` (4162.9 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `chi_tiet_don`  
- **Số dòng:** **106,585** dòng | **Số cột:** **8** cột  
- **Danh sách cột:** `SL quy đổi`, `Thứ tự`, `Giá đơn vị`, `SL`, `T.Tiền`, `ID SP`, `Ma don`, `Đơn vị (tính)`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

#### Tệp `don_hang.csv` (4051.8 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `don_hang`  
- **Số dòng:** **66,469** dòng | **Số cột:** **9** cột  
- **Danh sách cột:** `Số KH`, `Xử lý`, `NgayBan`, `Bán qua`, `Còn lại`, `Khách trả`, `Tổng bill`, `Phương thức TT` *(và 1 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

#### Tệp `khach_hang.csv` (23.1 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `khach_hang`  
- **Số dòng:** **200** dòng | **Số cột:** **15** cột  
- **Danh sách cột:** `ma_kh`, `Điểm tích lũy`, `Nhóm`, `Trạng thái`, `Email`, `Ghi chú KH`, `Mã số thuế`, `Loại hình khách` *(và 7 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

#### Tệp `san_pham.csv` (3.9 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `san_pham`  
- **Số dòng:** **50** dòng | **Số cột:** **18** cột  
- **Danh sách cột:** `Thuộc tính`, `Được bán trực tiếp`, `Mã barcode`, `SKU`, `Hình ảnh`, `Giá`, `Đơn vị`, `Loại hàng hóa` *(và 10 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

#### Tệp `thanh_toan.csv` (3436.8 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `thanh_toan`  
- **Số dòng:** **66,195** dòng | **Số cột:** **5** cột  
- **Danh sách cột:** `Thời gian thu`, `Phương thức`, `Tiền`, `Mã phiếu thu`, `Số HĐ`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

### Kế Hoạch Cleaning Chuẩn Hóa Riêng Cho `biz_111`

1. **Đọc tệp & Header:** Xác định dòng tiêu đề thực của từng bảng.
2. **Lọc dòng tổng:** Thêm bộ lọc `WHERE` để loại bỏ các dòng summary có `Mã đơn` hoặc `Ngày` là null hoặc chứa từ khóa tổng.
3. **Xử lý ngày tháng:** Parse cột ngày về `YYYY-MM-DD`.
4. **Xử lý số liệu:** Chuyển các cột số lượng và thành tiền thành kiểu `BIGINT` hoặc `DOUBLE`.

---

## Doanh Nghiệp `biz_127`: Dữ liệu biz_127

- **Mô tả:** # Dữ liệu biz_127
- **Tổng số file:** 5 tệp tin

### Chi Tiết Từng Tệp Tin & Bảng Dữ Liệu

#### Tệp `chi_tiet_don.csv` (5669.2 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `chi_tiet_don`  
- **Số dòng:** **131,192** dòng | **Số cột:** **8** cột  
- **Danh sách cột:** `Mã đơn hàng`, `SoLuong`, `No.`, `DVT`, `Amount`, `Số lượng lẻ`, `Mã mặt hàng`, `Đơn giá (đ)`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

#### Tệp `don_hang.csv` (2169.0 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `don_hang`  
- **Số dòng:** **33,874** dòng | **Số cột:** **10** cột  
- **Danh sách cột:** `Còn nợ`, `Diễn giải`, `Tổng đơn`, `Loại bán`, `Ngày`, `Mã chứng từ`, `Customer ID`, `Khách trả` *(và 2 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

#### Tệp `khach_hang.csv` (16.8 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `khach_hang`  
- **Số dòng:** **200** dòng | **Số cột:** **14** cột  
- **Danh sách cột:** `CCCD`, `Tên công ty`, `Di động`, `Email`, `Sinh nhật`, `Người tạo`, `Tổng điểm`, `Loại hình khách` *(và 6 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

#### Tệp `san_pham.csv` (5.4 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `san_pham`  
- **Số dòng:** **61** dòng | **Số cột:** **17** cột  
- **Danh sách cột:** `Trọng lượng`, `Giá niêm yết`, `Mô tả chi tiết`, `Danh mục`, `Ghi chú`, `Mã sản phẩm bán`, `Tên SP`, `Mẫu ghi chú` *(và 9 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

#### Tệp `thanh_toan.csv` (1761.8 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `thanh_toan`  
- **Số dòng:** **33,473** dòng | **Số cột:** **5** cột  
- **Danh sách cột:** `Số CT`, `Ngày thu`, `Mã GD`, `Giá trị`, `HTTT`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

### Kế Hoạch Cleaning Chuẩn Hóa Riêng Cho `biz_127`

1. **Đọc tệp & Header:** Xác định dòng tiêu đề thực của từng bảng.
2. **Lọc dòng tổng:** Thêm bộ lọc `WHERE` để loại bỏ các dòng summary có `Mã đơn` hoặc `Ngày` là null hoặc chứa từ khóa tổng.
3. **Xử lý ngày tháng:** Parse cột ngày về `YYYY-MM-DD`.
4. **Xử lý số liệu:** Chuyển các cột số lượng và thành tiền thành kiểu `BIGINT` hoặc `DOUBLE`.

---

## Doanh Nghiệp `biz_129`: Dữ liệu biz_129

- **Mô tả:** # Dữ liệu biz_129
- **Tổng số file:** 5 tệp tin

### Chi Tiết Từng Tệp Tin & Bảng Dữ Liệu

#### Tệp `chi_tiet_don.csv` (6580.3 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `chi_tiet_don`  
- **Số dòng:** **145,479** dòng | **Số cột:** **9** cột  
- **Danh sách cột:** `Tiền bán`, `TT dòng`, `S.L`, `Mã hàng bán`, `Quy ra ĐV lẻ`, `Số CT`, `Giảm giá`, `Giá 1 đv` *(và 1 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

#### Tệp `don_hang.csv` (2199.1 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `don_hang`  
- **Số dòng:** **38,499** dòng | **Số cột:** **8** cột  
- **Danh sách cột:** `Hình thức thanh toán`, `Dư nợ`, `Thanh toán`, `Tình trạng đơn`, `Số phiếu`, `Mã khách mua`, `Phải thu`, `Ngày bán`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

#### Tệp `khach_hang.csv` (20.0 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `khach_hang`  
- **Số dòng:** **220** dòng | **Số cột:** **15** cột  
- **Danh sách cột:** `Ghi chú KH`, `Ngày sinh`, `Điểm hiện tại`, `Nhóm`, `Tổng điểm`, `KH`, `Email`, `Mã số thuế` *(và 7 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

#### Tệp `san_pham.csv` (5.9 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `san_pham`  
- **Số dòng:** **61** dòng | **Số cột:** **18** cột  
- **Danh sách cột:** `Bảo hành`, `Giá hiện tại`, `Mã vạch EAN`, `Mã HH Liên quan`, `Đơn vị tính`, `Tên sản phẩm`, `Vị trí kệ`, `Nhom hang` *(và 10 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

#### Tệp `thanh_toan.csv` (2004.4 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `thanh_toan`  
- **Số dòng:** **38,072** dòng | **Số cột:** **5** cột  
- **Danh sách cột:** `Mã GD`, `PTTT`, `Tiền`, `Mã giao dịch`, `Thời điểm`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

### Kế Hoạch Cleaning Chuẩn Hóa Riêng Cho `biz_129`

1. **Đọc tệp & Header:** Xác định dòng tiêu đề thực của từng bảng.
2. **Lọc dòng tổng:** Thêm bộ lọc `WHERE` để loại bỏ các dòng summary có `Mã đơn` hoặc `Ngày` là null hoặc chứa từ khóa tổng.
3. **Xử lý ngày tháng:** Parse cột ngày về `YYYY-MM-DD`.
4. **Xử lý số liệu:** Chuyển các cột số lượng và thành tiền thành kiểu `BIGINT` hoặc `DOUBLE`.

---

