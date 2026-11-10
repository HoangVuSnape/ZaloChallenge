# Báo Cáo Khảo Sát Chi Tiết & Kế Hoạch Cleaning: Nhóm Single Excel Workbook

> **Nhóm:** Single Excel Workbook  
> **Danh sách SME:** `biz_107`, `biz_113`, `biz_116`, `biz_126`  
> **Thời gian tạo:** 2026-11-07 16:14:09

---

## Doanh Nghiệp `biz_107`: Dữ liệu biz_107

- **Mô tả:** # Dữ liệu biz_107
- **Tổng số file:** 1 tệp tin

### Chi Tiết Từng Tệp Tin & Bảng Dữ Liệu

#### Tệp `SoBanHang.xlsx` (1657.6 KB, định dạng `.xlsx`)

- **Tên bảng/Sheet:** `Sheet1`  
- **Số dòng:** **43,605** dòng | **Số cột:** **8** cột  
- **Danh sách cột:** `Trạng thái xử lý`, `Tổng tiền`, `ngay_ban`, `Số lượng`, `Nội dung`, `don_gia`, `Đơn vị (tính)`, `Số lượng lẻ`  
- **Dòng tổng kết cuối bảng:** ⚠️ Có phát hiện dòng Tổng cộng / Cộng tiền!

### Kế Hoạch Cleaning Chuẩn Hóa Riêng Cho `biz_107`

1. **Đọc tệp & Header:** Xác định dòng tiêu đề thực của từng bảng.
2. **Lọc dòng tổng:** Thêm bộ lọc `WHERE` để loại bỏ các dòng summary có `Mã đơn` hoặc `Ngày` là null hoặc chứa từ khóa tổng.
3. **Xử lý ngày tháng:** Parse cột ngày về `YYYY-MM-DD`.
4. **Xử lý số liệu:** Chuyển các cột số lượng và thành tiền thành kiểu `BIGINT` hoặc `DOUBLE`.

---

## Doanh Nghiệp `biz_113`: Dữ liệu biz_113

- **Mô tả:** # Dữ liệu biz_113
- **Tổng số file:** 1 tệp tin

### Chi Tiết Từng Tệp Tin & Bảng Dữ Liệu

#### Tệp `SoBanHang.xlsx` (1231.9 KB, định dạng `.xlsx`)

- **Tên bảng/Sheet:** `Sheet1`  
- **Số dòng:** **32,994** dòng | **Số cột:** **8** cột  
- **Danh sách cột:** `DonVi`, `Ngày mua`, `Số lượng lẻ`, `thanh_tien`, `Đơn giá bán`, `SL bán`, `Ghi chú TT`, `Mặt hàng`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

### Kế Hoạch Cleaning Chuẩn Hóa Riêng Cho `biz_113`

1. **Đọc tệp & Header:** Xác định dòng tiêu đề thực của từng bảng.
2. **Lọc dòng tổng:** Thêm bộ lọc `WHERE` để loại bỏ các dòng summary có `Mã đơn` hoặc `Ngày` là null hoặc chứa từ khóa tổng.
3. **Xử lý ngày tháng:** Parse cột ngày về `YYYY-MM-DD`.
4. **Xử lý số liệu:** Chuyển các cột số lượng và thành tiền thành kiểu `BIGINT` hoặc `DOUBLE`.

---

## Doanh Nghiệp `biz_116`: Dữ liệu biz_116

- **Mô tả:** # Dữ liệu biz_116
- **Tổng số file:** 1 tệp tin

### Chi Tiết Từng Tệp Tin & Bảng Dữ Liệu

#### Tệp `Bao_cao_ban_hang.xlsx` (3386.1 KB, định dạng `.xlsx`)

- **Tên bảng/Sheet:** `So_chi_tiet_ban_hang`  
- **Số dòng:** **39,889** dòng | **Số cột:** **10** cột  
- **Danh sách cột:** `Ngày`, `Mã đơn hàng`, `Tên hàng hóa`, `Đơn vị tính`, `Số lượng`, `Đơn giá`, `Thành tiền`, `Trạng thái` *(và 2 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

- **Tên bảng/Sheet:** `Danh sách hàng hóa`  
- **Số dòng:** **55** dòng | **Số cột:** **17** cột  
- **Danh sách cột:** `Bảo hành`, `Mã hàng hóa`, `Tên hàng hóa`, `Hình ảnh (url1,url2...)`, `Thuộc tính`, `Mẫu ghi chú`, `Mô tả sản phẩm`, `Nhóm hàng hóa` *(và 9 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng
- **Cột có nhiều ô trống (>20%):** `Bảo hành`, `Hình ảnh (url1,url2...)`, `Thuộc tính`, `Mẫu ghi chú`, `Mô tả sản phẩm`, `Trọng lượng`, `Mã HH Liên quan`, `Ghi chú` *(nguy cơ từ merged cells)*  

- **Tên bảng/Sheet:** `Bảng kê phiếu giao hàng`  
- **Số dòng:** **35,370** dòng | **Số cột:** **8** cột  
- **Danh sách cột:** `Ngày giao hàng`, `Mã đơn hàng`, `Lần giao`, `Tên hàng hóa`, `Đơn vị tính`, `Số lượng giao`, `Biển số xe`, `Người giao hàng`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

- **Tên bảng/Sheet:** `Chi tiết công nợ theo hạn`  
- **Số dòng:** **3,803** dòng | **Số cột:** **3** cột  
- **Danh sách cột:** `Mã đơn hàng`, `Số ngày được nợ`, `Hạn thanh toán`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

### Kế Hoạch Cleaning Chuẩn Hóa Riêng Cho `biz_116`

1. **Đọc tệp & Header:** Xác định dòng tiêu đề thực của từng bảng.
2. **Lọc dòng tổng:** Thêm bộ lọc `WHERE` để loại bỏ các dòng summary có `Mã đơn` hoặc `Ngày` là null hoặc chứa từ khóa tổng.
3. **Xử lý ngày tháng:** Parse cột ngày về `YYYY-MM-DD`.
4. **Xử lý số liệu:** Chuyển các cột số lượng và thành tiền thành kiểu `BIGINT` hoặc `DOUBLE`.

---

## Doanh Nghiệp `biz_126`: Dữ liệu biz_126

- **Mô tả:** # Dữ liệu biz_126
- **Tổng số file:** 1 tệp tin

### Chi Tiết Từng Tệp Tin & Bảng Dữ Liệu

#### Tệp `SoBanHang.xlsx` (2438.5 KB, định dạng `.xlsx`)

- **Tên bảng/Sheet:** `Sheet1`  
- **Số dòng:** **66,429** dòng | **Số cột:** **8** cột  
- **Danh sách cột:** `Đơn vị tính`, `Số lượng bán`, `Thành tiền (đ)`, `Ten hang`, `SL lẻ`, `Trạng thái đơn`, `Ngày tháng`, `Price`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

### Kế Hoạch Cleaning Chuẩn Hóa Riêng Cho `biz_126`

1. **Đọc tệp & Header:** Xác định dòng tiêu đề thực của từng bảng.
2. **Lọc dòng tổng:** Thêm bộ lọc `WHERE` để loại bỏ các dòng summary có `Mã đơn` hoặc `Ngày` là null hoặc chứa từ khóa tổng.
3. **Xử lý ngày tháng:** Parse cột ngày về `YYYY-MM-DD`.
4. **Xử lý số liệu:** Chuyển các cột số lượng và thành tiền thành kiểu `BIGINT` hoặc `DOUBLE`.

---

