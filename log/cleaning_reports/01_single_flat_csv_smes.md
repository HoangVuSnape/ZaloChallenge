# Báo Cáo Khảo Sát Chi Tiết & Kế Hoạch Cleaning: Nhóm Single Flat CSV

> **Nhóm:** Single Flat CSV  
> **Danh sách SME:** `biz_101`, `biz_110`, `biz_114`, `biz_125`  
> **Thời gian tạo:** 2026-11-07 16:14:09

---

## Doanh Nghiệp `biz_101`: Dữ liệu biz_101

- **Mô tả:** # Dữ liệu biz_101
- **Tổng số file:** 1 tệp tin

### Chi Tiết Từng Tệp Tin & Bảng Dữ Liệu

#### Tệp `ban_hang.csv` (5231.4 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `ban_hang`  
- **Số dòng:** **56,501** dòng | **Số cột:** **10** cột  
- **Danh sách cột:** `Giá bán`, `Kết quả`, `Nội dung`, `Ngày tháng`, `Đơn vị (tính)`, `so_luong`, `Thanh tien`, `Quy ra ĐV lẻ` *(và 2 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

### Kế Hoạch Cleaning Chuẩn Hóa Riêng Cho `biz_101`

1. **Đọc tệp & Header:** Xác định dòng tiêu đề thực của từng bảng.
2. **Lọc dòng tổng:** Thêm bộ lọc `WHERE` để loại bỏ các dòng summary có `Mã đơn` hoặc `Ngày` là null hoặc chứa từ khóa tổng.
3. **Xử lý ngày tháng:** Parse cột ngày về `YYYY-MM-DD`.
4. **Xử lý số liệu:** Chuyển các cột số lượng và thành tiền thành kiểu `BIGINT` hoặc `DOUBLE`.

---

## Doanh Nghiệp `biz_110`: Dữ liệu biz_110

- **Mô tả:** # Dữ liệu biz_110
- **Tổng số file:** 1 tệp tin

### Chi Tiết Từng Tệp Tin & Bảng Dữ Liệu

#### Tệp `danh_sach_hoa_don.csv` (2210.2 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `danh_sach_hoa_don`  
- **Số dòng:** **29,317** dòng | **Số cột:** **8** cột  
- **Danh sách cột:** `Tien hang`, `TongTien`, `Mã bill`, `Bên mua`, `Ngày giao dịch`, `Status`, `Da tra`, `Chưa trả`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

### Kế Hoạch Cleaning Chuẩn Hóa Riêng Cho `biz_110`

1. **Đọc tệp & Header:** Xác định dòng tiêu đề thực của từng bảng.
2. **Lọc dòng tổng:** Thêm bộ lọc `WHERE` để loại bỏ các dòng summary có `Mã đơn` hoặc `Ngày` là null hoặc chứa từ khóa tổng.
3. **Xử lý ngày tháng:** Parse cột ngày về `YYYY-MM-DD`.
4. **Xử lý số liệu:** Chuyển các cột số lượng và thành tiền thành kiểu `BIGINT` hoặc `DOUBLE`.

---

## Doanh Nghiệp `biz_114`: Dữ liệu biz_114

- **Mô tả:** # Dữ liệu biz_114
- **Tổng số file:** 1 tệp tin

### Chi Tiết Từng Tệp Tin & Bảng Dữ Liệu

#### Tệp `ban_hang.csv` (2609.4 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `ban_hang`  
- **Số dòng:** **26,119** dòng | **Số cột:** **10** cột  
- **Danh sách cột:** `Giá bán lẻ`, `Đơn vị tính`, `Mã GD`, `Quy ra ĐV lẻ`, `Sluong`, `Sản phẩm`, `Tổng`, `Tên khách` *(và 2 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

### Kế Hoạch Cleaning Chuẩn Hóa Riêng Cho `biz_114`

1. **Đọc tệp & Header:** Xác định dòng tiêu đề thực của từng bảng.
2. **Lọc dòng tổng:** Thêm bộ lọc `WHERE` để loại bỏ các dòng summary có `Mã đơn` hoặc `Ngày` là null hoặc chứa từ khóa tổng.
3. **Xử lý ngày tháng:** Parse cột ngày về `YYYY-MM-DD`.
4. **Xử lý số liệu:** Chuyển các cột số lượng và thành tiền thành kiểu `BIGINT` hoặc `DOUBLE`.

---

## Doanh Nghiệp `biz_125`: Dữ liệu biz_125

- **Mô tả:** # Dữ liệu biz_125
- **Tổng số file:** 1 tệp tin

### Chi Tiết Từng Tệp Tin & Bảng Dữ Liệu

#### Tệp `ban_hang.csv` (7830.6 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `ban_hang`  
- **Số dòng:** **79,052** dòng | **Số cột:** **10** cột  
- **Danh sách cột:** `dvt`, `Hàng bán`, `Khách hàng (tên)`, `Số lượng lẻ`, `Amount`, `Trạng thái xử lý`, `SL bán`, `Ngày bán` *(và 2 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

### Kế Hoạch Cleaning Chuẩn Hóa Riêng Cho `biz_125`

1. **Đọc tệp & Header:** Xác định dòng tiêu đề thực của từng bảng.
2. **Lọc dòng tổng:** Thêm bộ lọc `WHERE` để loại bỏ các dòng summary có `Mã đơn` hoặc `Ngày` là null hoặc chứa từ khóa tổng.
3. **Xử lý ngày tháng:** Parse cột ngày về `YYYY-MM-DD`.
4. **Xử lý số liệu:** Chuyển các cột số lượng và thành tiền thành kiểu `BIGINT` hoặc `DOUBLE`.

---

