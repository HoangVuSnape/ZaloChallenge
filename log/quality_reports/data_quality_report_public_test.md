# Data Quality & Invariant Auditing Report

- **Audit Timestamp:** `2026-11-09T14:21:27.821747+00:00`
- **Overall Status:** ✅ PASS (100% Invariants Satisfied)
- **Execution Time:** `331.07s`

## 1. Executive Quality Gates Summary

| Quality Invariant Gate | Target Threshold | Observed Metric | Status |
|:---|:---|:---|:---|
| **Zero Unexpected NaN Invariant** | 0% NaNs on extractable patterns | 0 NaNs | ✅ PASS |
| **Zero False-Positive Drop Invariant** | 0 valid business rows pruned | 0 dropped | ✅ PASS |
| **Summary Pruning Recall** | 100% genuine summary rows | 3,349 rows pruned | ✅ PASS |
| **Mass Balance Discrepancy** | < 0.001 VND floating tolerance | 0.000 VND discrepancy | ✅ PASS |
| **Relational & Schema Integrity** | 0 type corruptions / dirty units | 0 violations | ✅ PASS |

## 2. Ingestion & Transformation Metrics

| Metric Name | Value |
|:---|:---|
| Total SMEs Audited | 14 |
| Passed SMEs | 14 |
| Failed SMEs | 0 |
| Total Tables Ingested | 162 |
| Total Raw Rows | 1,327,334 |
| Total Cleaned Rows | 1,323,985 |
| Total Pruned Summary Rows | 3,349 |

## 3. SME-by-SME Audit Results

| SME ID | Tables | Raw Rows | Clean Rows | Pruned | NaNs | FPs | Time | Status |
|:---|:---|:---|:---|:---|:---|:---|:---|:---|
| `dev_001` | 2 | 90,911 | 90,357 | 554 | 0 | 0 | 20.83s | ✅ PASS |
| `dev_002` | 18 | 85,094 | 84,568 | 526 | 0 | 0 | 16.79s | ✅ PASS |
| `dev_003` | 11 | 167,824 | 167,824 | 0 | 0 | 0 | 75.09s | ✅ PASS |
| `dev_004` | 24 | 65,684 | 65,684 | 0 | 0 | 0 | 10.50s | ✅ PASS |
| `dev_005` | 23 | 157,670 | 157,670 | 0 | 0 | 0 | 13.92s | ✅ PASS |
| `dev_006` | 16 | 302,480 | 302,480 | 0 | 0 | 0 | 11.29s | ✅ PASS |
| `dev_007` | 3 | 122,859 | 122,243 | 616 | 0 | 0 | 49.93s | ✅ PASS |
| `dev_008` | 4 | 155,223 | 154,636 | 587 | 0 | 0 | 95.43s | ✅ PASS |
| `dev_009` | 1 | 23,338 | 22,798 | 540 | 0 | 0 | 5.56s | ✅ PASS |
| `dev_010` | 5 | 97,519 | 97,008 | 511 | 0 | 0 | 18.92s | ✅ PASS |
| `dev_011` | 2 | 6,102 | 6,102 | 0 | 0 | 0 | 0.31s | ✅ PASS |
| `dev_012` | 15 | 6,082 | 6,082 | 0 | 0 | 0 | 1.07s | ✅ PASS |
| `dev_013` | 18 | 34,184 | 34,184 | 0 | 0 | 0 | 6.40s | ✅ PASS |
| `dev_014` | 20 | 12,364 | 12,349 | 15 | 0 | 0 | 4.97s | ✅ PASS |

## 4. Detailed Table-Level Audits

### SME: `dev_001`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `danh_sách_hàng_hóa__sheet1` | `Danh sách hàng hóa.xlsx` | 60 | 60 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__sheet1` | `So_chi_tiet_ban_hang.xlsx` | 90,851 | 90,297 | 554 | ✅ PASS |

### SME: `dev_002`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `banhang_t10_2025__donhang_chitiet` | `BanHang_T10_2025.xlsx` | 5,305 | 5,273 | 32 | ✅ PASS |
| `banhang_t11_2025__donhang_chitiet` | `BanHang_T11_2025.xlsx` | 5,040 | 5,009 | 31 | ✅ PASS |
| `banhang_t12_2025__donhang_chitiet` | `BanHang_T12_2025.xlsx` | 5,182 | 5,150 | 32 | ✅ PASS |
| `banhang_t1_2025__donhang_chitiet` | `BanHang_T1_2025.xlsx` | 4,921 | 4,889 | 32 | ✅ PASS |
| `banhang_t1_2026__donhang_chitiet` | `BanHang_T1_2026.xlsx` | 5,085 | 5,053 | 32 | ✅ PASS |
| `banhang_t2_2025__donhang_chitiet` | `BanHang_T2_2025.xlsx` | 4,590 | 4,561 | 29 | ✅ PASS |
| `banhang_t2_2026__donhang_chitiet` | `BanHang_T2_2026.xlsx` | 3,644 | 3,615 | 29 | ✅ PASS |
| `banhang_t3_2025__donhang_chitiet` | `BanHang_T3_2025.xlsx` | 5,649 | 5,617 | 32 | ✅ PASS |
| `banhang_t3_2026__donhang_chitiet` | `BanHang_T3_2026.xlsx` | 5,006 | 4,974 | 32 | ✅ PASS |
| `banhang_t4_2025__donhang_chitiet` | `BanHang_T4_2025.xlsx` | 5,366 | 5,335 | 31 | ✅ PASS |
| `banhang_t4_2026__donhang_chitiet` | `BanHang_T4_2026.xlsx` | 4,798 | 4,767 | 31 | ✅ PASS |
| `banhang_t5_2025__donhang_chitiet` | `BanHang_T5_2025.xlsx` | 5,631 | 5,599 | 32 | ✅ PASS |
| `banhang_t5_2026__donhang_chitiet` | `BanHang_T5_2026.xlsx` | 3,882 | 3,857 | 25 | ✅ PASS |
| `banhang_t6_2025__donhang_chitiet` | `BanHang_T6_2025.xlsx` | 5,198 | 5,167 | 31 | ✅ PASS |
| `banhang_t7_2025__donhang_chitiet` | `BanHang_T7_2025.xlsx` | 5,309 | 5,277 | 32 | ✅ PASS |
| `banhang_t8_2025__donhang_chitiet` | `BanHang_T8_2025.xlsx` | 5,436 | 5,404 | 32 | ✅ PASS |
| `banhang_t9_2025__donhang_chitiet` | `BanHang_T9_2025.xlsx` | 5,050 | 5,019 | 31 | ✅ PASS |
| `danhsachquydoi__sheet1` | `DanhSachQuyDoi.xlsx` | 2 | 2 | 0 | ✅ PASS |

### SME: `dev_003`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `banhang_phieuthu__sheet1` | `BanHang_PhieuThu.xlsx` | 62,580 | 62,580 | 0 | ✅ PASS |
| `banhang_tonghop_2025__banhang` | `BanHang_TongHop_2025.xlsx` | 56,061 | 56,061 | 0 | ✅ PASS |
| `banhang_tonghop_2025__banhang_hanghoa` | `BanHang_TongHop_2025.xlsx` | 50 | 50 | 0 | ✅ PASS |
| `banhang_tonghop_2025__banhang_khachhang` | `BanHang_TongHop_2025.xlsx` | 220 | 220 | 0 | ✅ PASS |
| `banhang_tonghop_2025__banhang_donviquydoi` | `BanHang_TongHop_2025.xlsx` | 2 | 2 | 0 | ✅ PASS |
| `banhang_tonghop_2025__banhang_lichsugia` | `BanHang_TongHop_2025.xlsx` | 79 | 79 | 0 | ✅ PASS |
| `banhang_tonghop_2026__banhang` | `BanHang_TongHop_2026.xlsx` | 46,143 | 46,143 | 0 | ✅ PASS |
| `baocaoca__sheet1` | `BaoCaoCa.xlsx` | 1,078 | 1,078 | 0 | ✅ PASS |
| `sotay_chiphi__sheet1` | `SoTay_ChiPhi.xlsx` | 77 | 77 | 0 | ✅ PASS |
| `sotay_nhaphang__sheet1` | `SoTay_NhapHang.xlsx` | 1,484 | 1,484 | 0 | ✅ PASS |
| `ton_kho` | `ton_kho.csv` | 50 | 50 | 0 | ✅ PASS |

### SME: `dev_004`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `banggia__sheet1` | `BangGia.xlsx` | 99 | 99 | 0 | ✅ PASS |
| `danhmuc__sheet1` | `DanhMuc.xlsx` | 14 | 14 | 0 | ✅ PASS |
| `sobanhang__t01_2025` | `SoBanHang.xlsx` | 1,746 | 1,746 | 0 | ✅ PASS |
| `sobanhang__t02_2025` | `SoBanHang.xlsx` | 1,633 | 1,633 | 0 | ✅ PASS |
| `sobanhang__t03_2025` | `SoBanHang.xlsx` | 2,090 | 2,090 | 0 | ✅ PASS |
| `sobanhang__t04_2025` | `SoBanHang.xlsx` | 2,077 | 2,077 | 0 | ✅ PASS |
| `sobanhang__t05_2025` | `SoBanHang.xlsx` | 2,168 | 2,168 | 0 | ✅ PASS |
| `sobanhang__t06_2025` | `SoBanHang.xlsx` | 1,838 | 1,838 | 0 | ✅ PASS |
| `sobanhang__t07_2025` | `SoBanHang.xlsx` | 2,078 | 2,078 | 0 | ✅ PASS |
| `sobanhang__t08_2025` | `SoBanHang.xlsx` | 2,039 | 2,039 | 0 | ✅ PASS |
| `sobanhang__t09_2025` | `SoBanHang.xlsx` | 1,978 | 1,978 | 0 | ✅ PASS |
| `sobanhang__t10_2025` | `SoBanHang.xlsx` | 1,953 | 1,953 | 0 | ✅ PASS |
| `sobanhang__t11_2025` | `SoBanHang.xlsx` | 1,870 | 1,870 | 0 | ✅ PASS |
| `sobanhang__t12_2025` | `SoBanHang.xlsx` | 2,206 | 2,206 | 0 | ✅ PASS |
| `sobanhang__t01_2026` | `SoBanHang.xlsx` | 1,963 | 1,963 | 0 | ✅ PASS |
| `sobanhang__t02_2026` | `SoBanHang.xlsx` | 1,274 | 1,274 | 0 | ✅ PASS |
| `sobanhang__t03_2026` | `SoBanHang.xlsx` | 1,879 | 1,879 | 0 | ✅ PASS |
| `sobanhang__t04_2026` | `SoBanHang.xlsx` | 2,014 | 2,014 | 0 | ✅ PASS |
| `sobanhang__t05_2026` | `SoBanHang.xlsx` | 1,973 | 1,973 | 0 | ✅ PASS |
| `sobanhang__t06_2026` | `SoBanHang.xlsx` | 696 | 696 | 0 | ✅ PASS |
| `sogiaohang__sheet1` | `SoGiaoHang.xlsx` | 28,398 | 28,398 | 0 | ✅ PASS |
| `sohanno__sheet1` | `SoHanNo.xlsx` | 2,568 | 2,568 | 0 | ✅ PASS |
| `sonhaphang__sheet1` | `SoNhapHang.xlsx` | 1,070 | 1,070 | 0 | ✅ PASS |
| `tonkho__sheet1` | `TonKho.xlsx` | 60 | 60 | 0 | ✅ PASS |

### SME: `dev_005`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `banhang_thang01_2025__donhang_chitiet` | `BanHang_Thang01_2025.xlsx` | 4,955 | 4,955 | 0 | ✅ PASS |
| `banhang_thang01_2026__donhang_chitiet` | `BanHang_Thang01_2026.xlsx` | 4,990 | 4,990 | 0 | ✅ PASS |
| `banhang_thang02_2025__donhang_chitiet` | `BanHang_Thang02_2025.xlsx` | 4,310 | 4,310 | 0 | ✅ PASS |
| `banhang_thang02_2026__donhang_chitiet` | `BanHang_Thang02_2026.xlsx` | 4,339 | 4,339 | 0 | ✅ PASS |
| `banhang_thang03_2025__donhang_chitiet` | `BanHang_Thang03_2025.xlsx` | 4,544 | 4,544 | 0 | ✅ PASS |
| `banhang_thang03_2026__donhang_chitiet` | `BanHang_Thang03_2026.xlsx` | 4,740 | 4,740 | 0 | ✅ PASS |
| `banhang_thang04_2025__donhang_chitiet` | `BanHang_Thang04_2025.xlsx` | 4,443 | 4,443 | 0 | ✅ PASS |
| `banhang_thang04_2026__donhang_chitiet` | `BanHang_Thang04_2026.xlsx` | 4,664 | 4,664 | 0 | ✅ PASS |
| `banhang_thang05_2025__donhang_chitiet` | `BanHang_Thang05_2025.xlsx` | 4,841 | 4,841 | 0 | ✅ PASS |
| `banhang_thang05_2026__donhang_chitiet` | `BanHang_Thang05_2026.xlsx` | 1,673 | 1,673 | 0 | ✅ PASS |
| `banhang_thang06_2025__donhang_chitiet` | `BanHang_Thang06_2025.xlsx` | 4,550 | 4,550 | 0 | ✅ PASS |
| `banhang_thang07_2025__donhang_chitiet` | `BanHang_Thang07_2025.xlsx` | 4,846 | 4,846 | 0 | ✅ PASS |
| `banhang_thang08_2025__donhang_chitiet` | `BanHang_Thang08_2025.xlsx` | 4,599 | 4,599 | 0 | ✅ PASS |
| `banhang_thang09_2025__donhang_chitiet` | `BanHang_Thang09_2025.xlsx` | 4,453 | 4,453 | 0 | ✅ PASS |
| `banhang_thang10_2025__donhang_chitiet` | `BanHang_Thang10_2025.xlsx` | 4,693 | 4,693 | 0 | ✅ PASS |
| `banhang_thang11_2025__donhang_chitiet` | `BanHang_Thang11_2025.xlsx` | 4,548 | 4,548 | 0 | ✅ PASS |
| `banhang_thang12_2025__donhang_chitiet` | `BanHang_Thang12_2025.xlsx` | 4,782 | 4,782 | 0 | ✅ PASS |
| `danhsachquydoi__sheet1` | `DanhSachQuyDoi.xlsx` | 83 | 83 | 0 | ✅ PASS |
| `danhsachsanpham__sheet1` | `DanhSachSanPham.xlsx` | 80 | 80 | 0 | ✅ PASS |
| `danhsachthuoc__sheet1` | `DanhSachThuoc.xlsx` | 80 | 80 | 0 | ✅ PASS |
| `donhang_lo__sheet1` | `DonHang_Lo.xlsx` | 77,653 | 77,653 | 0 | ✅ PASS |
| `donnhaphang__sheet1` | `DonNhapHang.xlsx` | 492 | 492 | 0 | ✅ PASS |
| `donnhaphang_chitiet__sheet1` | `DonNhapHang_ChiTiet.xlsx` | 3,312 | 3,312 | 0 | ✅ PASS |

### SME: `dev_006`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `sqlite__chi_nhanh` | `pos.sqlite` | 1 | 1 | 0 | ✅ PASS |
| `sqlite__nhan_vien` | `pos.sqlite` | 3 | 3 | 0 | ✅ PASS |
| `sqlite__nha_cung_cap` | `pos.sqlite` | 5 | 5 | 0 | ✅ PASS |
| `sqlite__san_pham` | `pos.sqlite` | 80 | 80 | 0 | ✅ PASS |
| `sqlite__don_vi_sp` | `pos.sqlite` | 83 | 83 | 0 | ✅ PASS |
| `sqlite__phieu_nhap` | `pos.sqlite` | 494 | 494 | 0 | ✅ PASS |
| `sqlite__chi_tiet_nhap` | `pos.sqlite` | 3,234 | 3,234 | 0 | ✅ PASS |
| `sqlite__don_hang` | `pos.sqlite` | 37,833 | 37,833 | 0 | ✅ PASS |
| `sqlite__chi_tiet_don` | `pos.sqlite` | 72,411 | 72,411 | 0 | ✅ PASS |
| `sqlite__thanh_toan` | `pos.sqlite` | 37,939 | 37,939 | 0 | ✅ PASS |
| `sqlite__tra_hang` | `pos.sqlite` | 352 | 352 | 0 | ✅ PASS |
| `sqlite__the_kho` | `pos.sqlite` | 73,901 | 73,901 | 0 | ✅ PASS |
| `sqlite__lich_su_gia` | `pos.sqlite` | 120 | 120 | 0 | ✅ PASS |
| `sqlite__lo_hang` | `pos.sqlite` | 3,234 | 3,234 | 0 | ✅ PASS |
| `sqlite__chi_tiet_don_lo` | `pos.sqlite` | 72,710 | 72,710 | 0 | ✅ PASS |
| `sqlite__thong_tin_thuoc` | `pos.sqlite` | 80 | 80 | 0 | ✅ PASS |

### SME: `dev_007`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `chi_tiet_hoa_don` | `chi_tiet_hoa_don.csv` | 121,067 | 120,451 | 616 | ✅ PASS |
| `chi_tiet_nhap_hang` | `chi_tiet_nhap_hang.csv` | 1,731 | 1,731 | 0 | ✅ PASS |
| `danh_muc_hang` | `danh_muc_hang.csv` | 61 | 61 | 0 | ✅ PASS |

### SME: `dev_008`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `chitiethoadon_1__sheet1` | `ChiTietHoaDon_1.xlsx` | 100,000 | 99,607 | 393 | ✅ PASS |
| `chitiethoadon_2__sheet1` | `ChiTietHoaDon_2.xlsx` | 53,326 | 53,132 | 194 | ✅ PASS |
| `chitietnhaphang__sheet1` | `ChiTietNhapHang.xlsx` | 1,836 | 1,836 | 0 | ✅ PASS |
| `danhmuchang__sheet1` | `DanhMucHang.xlsx` | 61 | 61 | 0 | ✅ PASS |

### SME: `dev_009`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `danh_sach_hoa_don` | `danh_sach_hoa_don.csv` | 23,338 | 22,798 | 540 | ✅ PASS |

### SME: `dev_010`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `chi_tiet_don` | `chi_tiet_don.csv` | 45,251 | 45,251 | 0 | ✅ PASS |
| `don_hang` | `don_hang.csv` | 25,702 | 25,191 | 511 | ✅ PASS |
| `khach_hang` | `khach_hang.csv` | 260 | 260 | 0 | ✅ PASS |
| `san_pham` | `san_pham.csv` | 60 | 60 | 0 | ✅ PASS |
| `thanh_toan` | `thanh_toan.csv` | 26,246 | 26,246 | 0 | ✅ PASS |

### SME: `dev_011`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `sobanhang__ghi_tắt` | `SoBanHang.xlsx` | 59 | 59 | 0 | ✅ PASS |
| `sobanhang__sổ_bán_hàng` | `SoBanHang.xlsx` | 6,043 | 6,043 | 0 | ✅ PASS |

### SME: `dev_012`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `danhsachtho__sheet1` | `DanhSachTho.xlsx` | 4 | 4 | 0 | ✅ PASS |
| `sosuaxe__t7_2025` | `SoSuaXe.xlsx` | 403 | 403 | 0 | ✅ PASS |
| `sosuaxe__t8_2025` | `SoSuaXe.xlsx` | 451 | 451 | 0 | ✅ PASS |
| `sosuaxe__t9_2025` | `SoSuaXe.xlsx` | 387 | 387 | 0 | ✅ PASS |
| `sosuaxe__t10_2025` | `SoSuaXe.xlsx` | 445 | 445 | 0 | ✅ PASS |
| `sosuaxe__t11_2025` | `SoSuaXe.xlsx` | 436 | 436 | 0 | ✅ PASS |
| `sosuaxe__t12_2025` | `SoSuaXe.xlsx` | 398 | 398 | 0 | ✅ PASS |
| `sosuaxe__t1_2026` | `SoSuaXe.xlsx` | 422 | 422 | 0 | ✅ PASS |
| `sosuaxe__t2_2026` | `SoSuaXe.xlsx` | 471 | 471 | 0 | ✅ PASS |
| `sosuaxe__t3_2026` | `SoSuaXe.xlsx` | 459 | 459 | 0 | ✅ PASS |
| `sosuaxe__t4_2026` | `SoSuaXe.xlsx` | 404 | 404 | 0 | ✅ PASS |
| `sosuaxe__t5_2026` | `SoSuaXe.xlsx` | 455 | 455 | 0 | ✅ PASS |
| `sosuaxe__t6_2026` | `SoSuaXe.xlsx` | 448 | 448 | 0 | ✅ PASS |
| `sosuaxe__t7_2026` | `SoSuaXe.xlsx` | 441 | 441 | 0 | ✅ PASS |
| `sosuaxe__t8_2026` | `SoSuaXe.xlsx` | 458 | 458 | 0 | ✅ PASS |

### SME: `dev_013`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `banhang_2025__t05_2025` | `BanHang_2025.xlsx` | 2,210 | 2,210 | 0 | ✅ PASS |
| `banhang_2025__t06_2025` | `BanHang_2025.xlsx` | 2,213 | 2,213 | 0 | ✅ PASS |
| `banhang_2025__t07_2025` | `BanHang_2025.xlsx` | 2,348 | 2,348 | 0 | ✅ PASS |
| `banhang_2025__t08_2025` | `BanHang_2025.xlsx` | 2,284 | 2,284 | 0 | ✅ PASS |
| `banhang_2025__t09_2025` | `BanHang_2025.xlsx` | 2,071 | 2,071 | 0 | ✅ PASS |
| `banhang_2025__t10_2025` | `BanHang_2025.xlsx` | 2,433 | 2,433 | 0 | ✅ PASS |
| `banhang_2025__t11_2025` | `BanHang_2025.xlsx` | 2,219 | 2,219 | 0 | ✅ PASS |
| `banhang_2025__t12_2025` | `BanHang_2025.xlsx` | 2,272 | 2,272 | 0 | ✅ PASS |
| `banhang_2026__t01_2026` | `BanHang_2026.xlsx` | 2,256 | 2,256 | 0 | ✅ PASS |
| `banhang_2026__t02_2026` | `BanHang_2026.xlsx` | 2,596 | 2,596 | 0 | ✅ PASS |
| `banhang_2026__t03_2026` | `BanHang_2026.xlsx` | 2,343 | 2,343 | 0 | ✅ PASS |
| `banhang_2026__t04_2026` | `BanHang_2026.xlsx` | 2,230 | 2,230 | 0 | ✅ PASS |
| `banhang_2026__t05_2026` | `BanHang_2026.xlsx` | 2,449 | 2,449 | 0 | ✅ PASS |
| `banhang_2026__t06_2026` | `BanHang_2026.xlsx` | 2,250 | 2,250 | 0 | ✅ PASS |
| `quanly__danhmuc` | `QuanLy.xlsx` | 77 | 77 | 0 | ✅ PASS |
| `quanly__khachhang` | `QuanLy.xlsx` | 420 | 420 | 0 | ✅ PASS |
| `quanly__nhaphang` | `QuanLy.xlsx` | 1,503 | 1,503 | 0 | ✅ PASS |
| `quanly__khuyenmai` | `QuanLy.xlsx` | 10 | 10 | 0 | ✅ PASS |

### SME: `dev_014`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `sobanhang__ghi_tắt` | `SoBanHang.xlsx` | 59 | 59 | 0 | ✅ PASS |
| `sobanhang__t7_2025` | `SoBanHang.xlsx` | 636 | 635 | 1 | ✅ PASS |
| `sobanhang__t8_2025` | `SoBanHang.xlsx` | 717 | 716 | 1 | ✅ PASS |
| `sobanhang__t9_2025` | `SoBanHang.xlsx` | 625 | 624 | 1 | ✅ PASS |
| `sobanhang__t10_2025` | `SoBanHang.xlsx` | 629 | 628 | 1 | ✅ PASS |
| `sobanhang__t11_2025` | `SoBanHang.xlsx` | 692 | 691 | 1 | ✅ PASS |
| `sobanhang__t12_2025` | `SoBanHang.xlsx` | 683 | 682 | 1 | ✅ PASS |
| `sobanhang__t1_2026` | `SoBanHang.xlsx` | 716 | 715 | 1 | ✅ PASS |
| `sobanhang__t2_2026` | `SoBanHang.xlsx` | 845 | 844 | 1 | ✅ PASS |
| `sobanhang__t3_2026` | `SoBanHang.xlsx` | 636 | 635 | 1 | ✅ PASS |
| `sobanhang__t4_2026` | `SoBanHang.xlsx` | 640 | 639 | 1 | ✅ PASS |
| `sobanhang__t5_2026` | `SoBanHang.xlsx` | 736 | 735 | 1 | ✅ PASS |
| `sobanhang__t6_2026` | `SoBanHang.xlsx` | 651 | 650 | 1 | ✅ PASS |
| `sobanhang__t7_2026` | `SoBanHang.xlsx` | 736 | 735 | 1 | ✅ PASS |
| `sobanhang__t8_2026` | `SoBanHang.xlsx` | 683 | 682 | 1 | ✅ PASS |
| `sobanhang__t9_2026` | `SoBanHang.xlsx` | 696 | 695 | 1 | ✅ PASS |
| `sono__sổ_nợ` | `SoNo.xlsx` | 337 | 337 | 0 | ✅ PASS |
| `sono__trả_góp` | `SoNo.xlsx` | 1,155 | 1,155 | 0 | ✅ PASS |
| `sono__bảo_hành` | `SoNo.xlsx` | 192 | 192 | 0 | ✅ PASS |
| `thumaycu__sheet1` | `ThuMayCu.xlsx` | 300 | 300 | 0 | ✅ PASS |

## 5. Violations & Anomalies Log

✅ **Hoàn hảo:** Không phát hiện bất kỳ vi phạm nào trên toàn bộ các bảng được kiểm định.
- Tỷ lệ mất dữ liệu bất thường (Unexpected NaN Rate): **0.00%**
- Tỷ lệ lọc dòng nhầm (False Positive Drop Rate): **0.00%**
- Tính toàn vẹn số liệu và bảo toàn khối lượng tài chính: **100.00%**

---
*Report generated automatically by DataQualityAuditor (Milestone 3 Suite).*
