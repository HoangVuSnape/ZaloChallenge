# Báo Cáo Khảo Sát Chi Tiết & Kế Hoạch Cleaning: Nhóm Hybrid & SQLite Database

> **Nhóm:** Hybrid & SQLite Database  
> **Danh sách SME:** `biz_123`, `biz_124`  
> **Thời gian tạo:** 2026-11-07 16:14:09

---

## Doanh Nghiệp `biz_123`: Dữ liệu biz_123

- **Mô tả:** # Dữ liệu biz_123
- **Tổng số file:** 1 tệp tin

### Chi Tiết Từng Tệp Tin & Bảng Dữ Liệu

#### Tệp `pos.sqlite` (18156.0 KB, định dạng `.sqlite`)

- **Tên bảng/Sheet:** `chi_nhanh`  
- **Số dòng:** **1** dòng | **Số cột:** **5** cột  
- **Danh sách cột:** `IDCuaHang`, `MaChiNhanh`, `TenGoi`, `DiaChiLienHe`, `NgayKhaiTruong`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

- **Tên bảng/Sheet:** `nhan_vien`  
- **Số dòng:** **3** dòng | **Số cột:** **7** cột  
- **Danh sách cột:** `IDCuaHang`, `MaNhanVien`, `TenGoi`, `MaChiNhanh`, `ChucVu`, `NgayNhanViec`, `NgayThoiViec`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

- **Tên bảng/Sheet:** `khach_hang`  
- **Số dòng:** **300** dòng | **Số cột:** **18** cột  
- **Danh sách cột:** `trang_thai_kh`, `cccd`, `IDCuaHang`, `diem_hien_tai`, `MaKhachHang`, `ghi_chu_kh`, `ngay_sinh`, `email` *(và 10 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

- **Tên bảng/Sheet:** `nha_cung_cap`  
- **Số dòng:** **5** dòng | **Số cột:** **5** cột  
- **Danh sách cột:** `IDCuaHang`, `MaNhaCungCap`, `TenGoi`, `SoDienThoai`, `DiaChiLienHe`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

- **Tên bảng/Sheet:** `san_pham`  
- **Số dòng:** **80** dòng | **Số cột:** **22** cột  
- **Danh sách cột:** `hinh_anh`, `ma_vach_ean`, `bao_hanh`, `ban_truc_tiep`, `IDCuaHang`, `MaHangHoa`, `ghi_chu_hh`, `vi_tri` *(và 14 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

- **Tên bảng/Sheet:** `don_vi_sp`  
- **Số dòng:** **83** dòng | **Số cột:** **5** cột  
- **Danh sách cột:** `IDCuaHang`, `MaHangHoa`, `DonViTinh`, `HeSoQuyDoi`, `GiaDonVi`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

- **Tên bảng/Sheet:** `phieu_nhap`  
- **Số dòng:** **540** dòng | **Số cột:** **8** cột  
- **Danh sách cột:** `IDCuaHang`, `MaPhieuNhap`, `MaNhaCungCap`, `MaChiNhanh`, `NgayNhapKho`, `TinhTrang`, `TongGiaTriNhap`, `DienGiai`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

- **Tên bảng/Sheet:** `chi_tiet_nhap`  
- **Số dòng:** **2,953** dòng | **Số cột:** **9** cột  
- **Danh sách cột:** `IDCuaHang`, `MaPhieuNhap`, `SoThuTu`, `MaHangHoa`, `DonViTinh`, `SL`, `DonGiaNhap`, `MaLo` *(và 1 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

- **Tên bảng/Sheet:** `don_hang`  
- **Số dòng:** **33,630** dòng | **Số cột:** **22** cột  
- **Danh sách cột:** `IDCuaHang`, `MaHoaDon`, `MaChiNhanh`, `MaKhachHang`, `MaNhanVien`, `MaCaLam`, `KenhBanHang`, `ThoiGianLap` *(và 14 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

- **Tên bảng/Sheet:** `chi_tiet_don`  
- **Số dòng:** **64,149** dòng | **Số cột:** **11** cột  
- **Danh sách cột:** `IDCuaHang`, `MaHoaDon`, `SoThuTu`, `MaHangHoa`, `DonViTinh`, `SL`, `SLQuyDoi`, `GiaDonVi` *(và 3 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

- **Tên bảng/Sheet:** `thanh_toan`  
- **Số dòng:** **33,816** dòng | **Số cột:** **7** cột  
- **Danh sách cột:** `IDCuaHang`, `MaPhieuThu`, `MaHoaDon`, `NgayGioThu`, `SoTienThu`, `PhuongThuc`, `DienGiai`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

- **Tên bảng/Sheet:** `tra_hang`  
- **Số dòng:** **273** dòng | **Số cột:** **7** cột  
- **Danh sách cột:** `IDCuaHang`, `MaPhieuTra`, `MaHoaDon`, `NgayGioTra`, `NguyenNhan`, `TienHoanTra`, `CachHoanTien`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

- **Tên bảng/Sheet:** `the_kho`  
- **Số dòng:** **65,514** dòng | **Số cột:** **10** cột  
- **Danh sách cột:** `IDCuaHang`, `MaGiaoDichKho`, `MaHangHoa`, `MaChiNhanh`, `NgayGioPhatSinh`, `LoaiGiaoDich`, `SLQuyDoi`, `KieuChungTu` *(và 2 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

- **Tên bảng/Sheet:** `lich_su_gia`  
- **Số dòng:** **109** dòng | **Số cột:** **4** cột  
- **Danh sách cột:** `IDCuaHang`, `MaHangHoa`, `NgayApDung`, `GiaBanLe`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

- **Tên bảng/Sheet:** `lo_hang`  
- **Số dòng:** **2,953** dòng | **Số cột:** **7** cột  
- **Danh sách cột:** `IDCuaHang`, `MaHangHoa`, `MaLo`, `MaPhieuNhap`, `HanSuDung`, `SLNhapQuyDoi`, `DonGiaNhap`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

- **Tên bảng/Sheet:** `chi_tiet_don_lo`  
- **Số dòng:** **64,422** dòng | **Số cột:** **6** cột  
- **Danh sách cột:** `IDCuaHang`, `MaHoaDon`, `SoThuTu`, `MaLo`, `SLQuyDoi`, `SLTraQuyDoi`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

- **Tên bảng/Sheet:** `thong_tin_thuoc`  
- **Số dòng:** **80** dòng | **Số cột:** **4** cột  
- **Danh sách cột:** `IDCuaHang`, `MaHangHoa`, `ThanhPhanChinh`, `BanTheoDon`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

### Kế Hoạch Cleaning Chuẩn Hóa Riêng Cho `biz_123`

1. **Đọc tệp & Header:** Xác định dòng tiêu đề thực của từng bảng.
2. **Lọc dòng tổng:** Thêm bộ lọc `WHERE` để loại bỏ các dòng summary có `Mã đơn` hoặc `Ngày` là null hoặc chứa từ khóa tổng.
3. **Xử lý ngày tháng:** Parse cột ngày về `YYYY-MM-DD`.
4. **Xử lý số liệu:** Chuyển các cột số lượng và thành tiền thành kiểu `BIGINT` hoặc `DOUBLE`.

---

## Doanh Nghiệp `biz_124`: Dữ liệu biz_124

- **Mô tả:** # Dữ liệu biz_124
- **Tổng số file:** 13 tệp tin

### Chi Tiết Từng Tệp Tin & Bảng Dữ Liệu

#### Tệp `BanHang_BanTheoLo.xlsx` (2245.8 KB, định dạng `.xlsx`)

- **Tên bảng/Sheet:** `Sheet1`  
- **Số dòng:** **97,880** dòng | **Số cột:** **5** cột  
- **Danh sách cột:** `Lô`, `SL quy ra lẻ`, `SL trả (ĐVT cơ bản)`, `No.`, `Mã hóa đơn`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

#### Tệp `BanHang_ChiTietHoaDon.xlsx` (5782.1 KB, định dạng `.xlsx`)

- **Tên bảng/Sheet:** `Sheet1`  
- **Số dòng:** **97,033** dòng | **Số cột:** **11** cột  
- **Danh sách cột:** `Giá vốn lúc bán`, `SL cơ bản`, `Khuyến mãi`, `Giá niêm yết`, `Thanh tien`, `Mã giao dịch`, `Chi tiết hàng`, `Slg` *(và 3 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

#### Tệp `BanHang_DonViQuyDoi.xlsx` (6.5 KB, định dạng `.xlsx`)

- **Tên bảng/Sheet:** `Sheet1`  
- **Số dòng:** **83** dòng | **Số cột:** **4** cột  
- **Danh sách cột:** `Đơn vị`, `Bằng`, `Giá bán theo đơn vị quy đổi`, `Mã sp`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

#### Tệp `BanHang_HangHoa.xlsx` (9.9 KB, định dạng `.xlsx`)

- **Tên bảng/Sheet:** `Sheet1`  
- **Số dòng:** **80** dòng | **Số cột:** **16** cột  
- **Danh sách cột:** `Định mức tồn tối thiểu`, `Giá vốn hiện tại`, `Thương hiệu`, `Thuộc tính`, `Phân loại`, `Món`, `Được bán trực tiếp`, `Mã HH Liên quan` *(và 8 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng
- **Cột có nhiều ô trống (>20%):** `Thương hiệu`, `Thuộc tính`, `Mã HH Liên quan`, `Mô tả sản phẩm`, `Mẫu ghi chú`, `Ghi chú`, `Trọng lượng` *(nguy cơ từ merged cells)*  

#### Tệp `BanHang_HoaDon.xlsx` (3557.5 KB, định dạng `.xlsx`)

- **Tên bảng/Sheet:** `Sheet1`  
- **Số dòng:** **51,044** dòng | **Số cột:** **14** cột  
- **Danh sách cột:** `Đã thu`, `Tên KH`, `Trạng thái`, `Giờ tạo đơn`, `Mã NV bán`, `Phương thức TT`, `Ngày bán`, `Nguồn đơn` *(và 6 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng
- **Cột có nhiều ô trống (>20%):** `Mã KH mua` *(nguy cơ từ merged cells)*  

#### Tệp `BanHang_KhachHang.xlsx` (24.6 KB, định dạng `.xlsx`)

- **Tên bảng/Sheet:** `Sheet1`  
- **Số dòng:** **380** dòng | **Số cột:** **15** cột  
- **Danh sách cột:** `Điểm tích lũy`, `Công ty`, `Hạng`, `E-mail`, `MST`, `Ngày sinh`, `CCCD`, `Trạng thái` *(và 7 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng
- **Cột có nhiều ô trống (>20%):** `Công ty`, `E-mail`, `MST`, `Ngày sinh`, `CCCD`, `Ghi chú` *(nguy cơ từ merged cells)*  

#### Tệp `BanHang_LichSuGia.xlsx` (9.0 KB, định dạng `.xlsx`)

- **Tên bảng/Sheet:** `Sheet1`  
- **Số dòng:** **114** dòng | **Số cột:** **5** cột  
- **Danh sách cột:** `Mã sản phẩm`, `Giá mới`, `Ngày áp dụng`, `Sản phẩm`, `Giá cũ`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng
- **Cột có nhiều ô trống (>20%):** `Giá cũ` *(nguy cơ từ merged cells)*  

#### Tệp `BanHang_LoHang.xlsx` (121.9 KB, định dạng `.xlsx`)

- **Tên bảng/Sheet:** `Sheet1`  
- **Số dòng:** **3,943** dòng | **Số cột:** **5** cột  
- **Danh sách cột:** `HSD`, `Mã món`, `SL nhập (ĐVT cơ bản)`, `Mã phiếu nhập`, `Lô`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

#### Tệp `BanHang_PhieuThu.xlsx` (1688.6 KB, định dạng `.xlsx`)

- **Tên bảng/Sheet:** `Sheet1`  
- **Số dòng:** **51,238** dòng | **Số cột:** **5** cột  
- **Danh sách cột:** `Số tiền thu`, `Mã bill`, `Phiếu thu`, `Thời gian thu`, `PTTT`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

#### Tệp `BanHang_Thuoc.xlsx` (6.6 KB, định dạng `.xlsx`)

- **Tên bảng/Sheet:** `Sheet1`  
- **Số dòng:** **80** dòng | **Số cột:** **3** cột  
- **Danh sách cột:** `Mã HH`, `Hoạt chất`, `Kê đơn`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng
- **Cột có nhiều ô trống (>20%):** `Hoạt chất` *(nguy cơ từ merged cells)*  

#### Tệp `SoTay_ChiPhi.xlsx` (6.3 KB, định dạng `.xlsx`)

- **Tên bảng/Sheet:** `Sheet1`  
- **Số dòng:** **77** dòng | **Số cột:** **4** cột  
- **Danh sách cột:** `SỔ CHI PHÍ CỬA HÀNG`, `__UNNAMED__1`, `__UNNAMED__2`, `__UNNAMED__3`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng
- **Cột có nhiều ô trống (>20%):** `SỔ CHI PHÍ CỬA HÀNG` *(nguy cơ từ merged cells)*  

#### Tệp `SoTay_NhapHang.xlsx` (256.2 KB, định dạng `.xlsx`)

- **Tên bảng/Sheet:** `Sheet1`  
- **Số dòng:** **3,945** dòng | **Số cột:** **11** cột  
- **Danh sách cột:** `SỔ GHI NHẬP HÀNG`, `__UNNAMED__1`, `__UNNAMED__2`, `__UNNAMED__3`, `__UNNAMED__4`, `__UNNAMED__5`, `__UNNAMED__6`, `__UNNAMED__7` *(và 3 cột khác)*  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng
- **Cột có nhiều ô trống (>20%):** `__UNNAMED__1` *(nguy cơ từ merged cells)*  

#### Tệp `ton_kho.csv` (4.4 KB, định dạng `.csv`)

- **Tên bảng/Sheet:** `ton_kho`  
- **Số dòng:** **80** dòng | **Số cột:** **4** cột  
- **Danh sách cột:** `ID SP`, `Đơn vị`, `Ton kho`, `Hàng hóa`  
- **Dòng tổng kết cuối bảng:** ✓ Không có dòng tổng

### Kế Hoạch Cleaning Chuẩn Hóa Riêng Cho `biz_124`

1. **Đọc tệp & Header:** Xác định dòng tiêu đề thực của từng bảng.
2. **Lọc dòng tổng:** Thêm bộ lọc `WHERE` để loại bỏ các dòng summary có `Mã đơn` hoặc `Ngày` là null hoặc chứa từ khóa tổng.
3. **Xử lý ngày tháng:** Parse cột ngày về `YYYY-MM-DD`.
4. **Xử lý số liệu:** Chuyển các cột số lượng và thành tiền thành kiểu `BIGINT` hoặc `DOUBLE`.

---

