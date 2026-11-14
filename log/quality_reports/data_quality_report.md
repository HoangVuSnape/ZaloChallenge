# Data Quality & Invariant Auditing Report

- **Audit Timestamp:** `2026-11-09T12:52:47.393198+00:00`
- **Overall Status:** ✅ PASS (100% Invariants Satisfied)
- **Execution Time:** `307.73s`

## 1. Executive Quality Gates Summary

| Quality Invariant Gate | Target Threshold | Observed Metric | Status |
|:---|:---|:---|:---|
| **Zero Unexpected NaN Invariant** | 0% NaNs on extractable patterns | 0 NaNs | ✅ PASS |
| **Zero False-Positive Drop Invariant** | 0 valid business rows pruned | 0 dropped | ✅ PASS |
| **Summary Pruning Recall** | 100% genuine summary rows | 1,992 rows pruned | ✅ PASS |
| **Mass Balance Discrepancy** | < 0.001 VND floating tolerance | 0.000 VND discrepancy | ✅ PASS |
| **Relational & Schema Integrity** | 0 type corruptions / dirty units | 0 violations | ✅ PASS |

## 2. Ingestion & Transformation Metrics

| Metric Name | Value |
|:---|:---|
| Total SMEs Audited | 30 |
| Passed SMEs | 30 |
| Failed SMEs | 0 |
| Total Tables Ingested | 339 |
| Total Raw Rows | 3,997,042 |
| Total Cleaned Rows | 3,995,027 |
| Total Pruned Summary Rows | 1,992 |

## 3. SME-by-SME Audit Results

| SME ID | Tables | Raw Rows | Clean Rows | Pruned | NaNs | FPs | Time | Status |
|:---|:---|:---|:---|:---|:---|:---|:---|:---|
| `biz_101` | 1 | 56,501 | 56,501 | 0 | 0 | 0 | 2.77s | ✅ PASS |
| `biz_102` | 19 | 86,106 | 86,106 | 0 | 0 | 0 | 9.88s | ✅ PASS |
| `biz_103` | 17 | 45,611 | 45,611 | 0 | 0 | 0 | 4.13s | ✅ PASS |
| `biz_104` | 2 | 62,896 | 62,453 | 443 | 0 | 0 | 6.25s | ✅ PASS |
| `biz_105` | 21 | 141,748 | 141,748 | 0 | 0 | 0 | 11.46s | ✅ PASS |
| `biz_106` | 10 | 289,353 | 289,353 | 0 | 0 | 0 | 25.88s | ✅ PASS |
| `biz_107` | 1 | 43,605 | 43,079 | 526 | 0 | 0 | 2.54s | ✅ PASS |
| `biz_108` | 7 | 113,696 | 113,696 | 0 | 0 | 0 | 11.47s | ✅ PASS |
| `biz_109` | 9 | 156,626 | 156,626 | 0 | 0 | 0 | 11.31s | ✅ PASS |
| `biz_110` | 1 | 29,317 | 28,888 | 429 | 0 | 0 | 1.82s | ✅ PASS |
| `biz_111` | 5 | 239,499 | 239,499 | 0 | 0 | 0 | 12.33s | ✅ PASS |
| `biz_112` | 17 | 113,375 | 113,375 | 0 | 0 | 0 | 10.91s | ✅ PASS |
| `biz_113` | 1 | 32,994 | 32,994 | 0 | 0 | 0 | 1.97s | ✅ PASS |
| `biz_114` | 1 | 26,119 | 26,119 | 0 | 0 | 0 | 1.79s | ✅ PASS |
| `biz_115` | 19 | 55,962 | 55,962 | 0 | 0 | 0 | 4.27s | ✅ PASS |
| `biz_116` | 4 | 79,117 | 79,117 | 0 | 0 | 0 | 7.69s | ✅ PASS |
| `biz_117` | 23 | 66,286 | 66,263 | 0 | 0 | 0 | 5.38s | ✅ PASS |
| `biz_118` | 23 | 92,169 | 92,169 | 0 | 0 | 0 | 9.34s | ✅ PASS |
| `biz_119` | 28 | 172,569 | 172,569 | 0 | 0 | 0 | 11.11s | ✅ PASS |
| `biz_120` | 27 | 240,702 | 240,702 | 0 | 0 | 0 | 12.81s | ✅ PASS |
| `biz_121` | 7 | 172,139 | 172,139 | 0 | 0 | 0 | 7.90s | ✅ PASS |
| `biz_122` | 26 | 214,306 | 214,306 | 0 | 0 | 0 | 9.16s | ✅ PASS |
| `biz_123` | 17 | 268,911 | 268,911 | 0 | 0 | 0 | 5.05s | ✅ PASS |
| `biz_124` | 13 | 305,973 | 305,973 | 0 | 0 | 0 | 25.57s | ✅ PASS |
| `biz_125` | 1 | 79,052 | 79,052 | 0 | 0 | 0 | 9.22s | ✅ PASS |
| `biz_126` | 1 | 66,429 | 66,429 | 0 | 0 | 0 | 5.66s | ✅ PASS |
| `biz_127` | 5 | 198,800 | 198,800 | 0 | 0 | 0 | 16.36s | ✅ PASS |
| `biz_128` | 25 | 152,259 | 152,259 | 0 | 0 | 0 | 14.12s | ✅ PASS |
| `biz_129` | 5 | 222,331 | 222,331 | 0 | 0 | 0 | 22.19s | ✅ PASS |
| `biz_130` | 3 | 172,591 | 171,997 | 594 | 0 | 0 | 27.31s | ✅ PASS |

## 4. Detailed Table-Level Audits

### SME: `biz_101`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `ban_hang` | `ban_hang.csv` | 56,501 | 56,501 | 0 | ✅ PASS |

### SME: `biz_102`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `danhsachquydoi__sheet1` | `DanhSachQuyDoi.xlsx` | 77 | 77 | 0 | ✅ PASS |
| `donhang_chitiet__t01_2025` | `DonHang_ChiTiet.xlsx` | 6,674 | 6,674 | 0 | ✅ PASS |
| `donhang_chitiet__t02_2025` | `DonHang_ChiTiet.xlsx` | 5,960 | 5,960 | 0 | ✅ PASS |
| `donhang_chitiet__t03_2025` | `DonHang_ChiTiet.xlsx` | 4,785 | 4,785 | 0 | ✅ PASS |
| `donhang_chitiet__t04_2025` | `DonHang_ChiTiet.xlsx` | 4,587 | 4,587 | 0 | ✅ PASS |
| `donhang_chitiet__t05_2025` | `DonHang_ChiTiet.xlsx` | 4,575 | 4,575 | 0 | ✅ PASS |
| `donhang_chitiet__t06_2025` | `DonHang_ChiTiet.xlsx` | 4,287 | 4,287 | 0 | ✅ PASS |
| `donhang_chitiet__t07_2025` | `DonHang_ChiTiet.xlsx` | 4,568 | 4,568 | 0 | ✅ PASS |
| `donhang_chitiet__t08_2025` | `DonHang_ChiTiet.xlsx` | 4,626 | 4,626 | 0 | ✅ PASS |
| `donhang_chitiet__t09_2025` | `DonHang_ChiTiet.xlsx` | 4,410 | 4,410 | 0 | ✅ PASS |
| `donhang_chitiet__t10_2025` | `DonHang_ChiTiet.xlsx` | 4,715 | 4,715 | 0 | ✅ PASS |
| `donhang_chitiet__t11_2025` | `DonHang_ChiTiet.xlsx` | 4,605 | 4,605 | 0 | ✅ PASS |
| `donhang_chitiet__t12_2025` | `DonHang_ChiTiet.xlsx` | 4,436 | 4,436 | 0 | ✅ PASS |
| `donhang_chitiet__t01_2026` | `DonHang_ChiTiet.xlsx` | 4,730 | 4,730 | 0 | ✅ PASS |
| `donhang_chitiet__t02_2026` | `DonHang_ChiTiet.xlsx` | 7,256 | 7,256 | 0 | ✅ PASS |
| `donhang_chitiet__t03_2026` | `DonHang_ChiTiet.xlsx` | 4,743 | 4,743 | 0 | ✅ PASS |
| `donhang_chitiet__t04_2026` | `DonHang_ChiTiet.xlsx` | 4,312 | 4,312 | 0 | ✅ PASS |
| `donhang_chitiet__t05_2026` | `DonHang_ChiTiet.xlsx` | 4,395 | 4,395 | 0 | ✅ PASS |
| `donhang_chitiet__t06_2026` | `DonHang_ChiTiet.xlsx` | 2,365 | 2,365 | 0 | ✅ PASS |

### SME: `biz_103`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `danhsachquydoi__sheet1` | `DanhSachQuyDoi.xlsx` | 77 | 77 | 0 | ✅ PASS |
| `donhang_chitiet__04_2025` | `DonHang_ChiTiet.xlsx` | 2,753 | 2,753 | 0 | ✅ PASS |
| `donhang_chitiet__05_2025` | `DonHang_ChiTiet.xlsx` | 2,846 | 2,846 | 0 | ✅ PASS |
| `donhang_chitiet__06_2025` | `DonHang_ChiTiet.xlsx` | 2,635 | 2,635 | 0 | ✅ PASS |
| `donhang_chitiet__07_2025` | `DonHang_ChiTiet.xlsx` | 2,786 | 2,786 | 0 | ✅ PASS |
| `donhang_chitiet__08_2025` | `DonHang_ChiTiet.xlsx` | 2,918 | 2,918 | 0 | ✅ PASS |
| `donhang_chitiet__09_2025` | `DonHang_ChiTiet.xlsx` | 2,744 | 2,744 | 0 | ✅ PASS |
| `donhang_chitiet__10_2025` | `DonHang_ChiTiet.xlsx` | 2,940 | 2,940 | 0 | ✅ PASS |
| `donhang_chitiet__11_2025` | `DonHang_ChiTiet.xlsx` | 2,881 | 2,881 | 0 | ✅ PASS |
| `donhang_chitiet__12_2025` | `DonHang_ChiTiet.xlsx` | 2,851 | 2,851 | 0 | ✅ PASS |
| `donhang_chitiet__01_2026` | `DonHang_ChiTiet.xlsx` | 2,936 | 2,936 | 0 | ✅ PASS |
| `donhang_chitiet__02_2026` | `DonHang_ChiTiet.xlsx` | 4,734 | 4,734 | 0 | ✅ PASS |
| `donhang_chitiet__03_2026` | `DonHang_ChiTiet.xlsx` | 2,903 | 2,903 | 0 | ✅ PASS |
| `donhang_chitiet__04_2026` | `DonHang_ChiTiet.xlsx` | 3,003 | 3,003 | 0 | ✅ PASS |
| `donhang_chitiet__05_2026` | `DonHang_ChiTiet.xlsx` | 2,854 | 2,854 | 0 | ✅ PASS |
| `donhang_chitiet__06_2026` | `DonHang_ChiTiet.xlsx` | 2,758 | 2,758 | 0 | ✅ PASS |
| `donhang_chitiet__07_2026` | `DonHang_ChiTiet.xlsx` | 992 | 992 | 0 | ✅ PASS |

### SME: `biz_104`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `danhsachquydoi__sheet1` | `DanhSachQuyDoi.xlsx` | 2 | 2 | 0 | ✅ PASS |
| `donhang_chitiet__sheet1` | `DonHang_ChiTiet.xlsx` | 62,894 | 62,451 | 443 | ✅ PASS |

### SME: `biz_105`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `banggia__sheet1` | `BangGia.xlsx` | 78 | 78 | 0 | ✅ PASS |
| `danhmuc__sheet1` | `DanhMuc.xlsx` | 2 | 2 | 0 | ✅ PASS |
| `sobanhang_1__thang_02_2025` | `SoBanHang_1.xlsx` | 6,490 | 6,490 | 0 | ✅ PASS |
| `sobanhang_1__thang_03_2025` | `SoBanHang_1.xlsx` | 8,139 | 8,139 | 0 | ✅ PASS |
| `sobanhang_1__thang_04_2025` | `SoBanHang_1.xlsx` | 7,763 | 7,763 | 0 | ✅ PASS |
| `sobanhang_1__thang_05_2025` | `SoBanHang_1.xlsx` | 8,072 | 8,072 | 0 | ✅ PASS |
| `sobanhang_1__thang_06_2025` | `SoBanHang_1.xlsx` | 8,040 | 8,040 | 0 | ✅ PASS |
| `sobanhang_1__thang_07_2025` | `SoBanHang_1.xlsx` | 8,307 | 8,307 | 0 | ✅ PASS |
| `sobanhang_1__thang_08_2025` | `SoBanHang_1.xlsx` | 8,702 | 8,702 | 0 | ✅ PASS |
| `sobanhang_1__thang_09_2025` | `SoBanHang_1.xlsx` | 8,208 | 8,208 | 0 | ✅ PASS |
| `sobanhang_1__thang_10_2025` | `SoBanHang_1.xlsx` | 8,853 | 8,853 | 0 | ✅ PASS |
| `sobanhang_1__thang_11_2025` | `SoBanHang_1.xlsx` | 8,443 | 8,443 | 0 | ✅ PASS |
| `sobanhang_1__thang_12_2025` | `SoBanHang_1.xlsx` | 8,828 | 8,828 | 0 | ✅ PASS |
| `sobanhang_1__thang_01_2026` | `SoBanHang_1.xlsx` | 9,059 | 9,059 | 0 | ✅ PASS |
| `sobanhang_2026__thang_02_2026` | `SoBanHang_2026.xlsx` | 6,299 | 6,299 | 0 | ✅ PASS |
| `sobanhang_2026__thang_03_2026` | `SoBanHang_2026.xlsx` | 9,240 | 9,240 | 0 | ✅ PASS |
| `sobanhang_2026__thang_04_2026` | `SoBanHang_2026.xlsx` | 8,947 | 8,947 | 0 | ✅ PASS |
| `sobanhang_2026__thang_05_2026` | `SoBanHang_2026.xlsx` | 9,531 | 9,531 | 0 | ✅ PASS |
| `sobanhang_2026__thang_06_2026` | `SoBanHang_2026.xlsx` | 7,324 | 7,324 | 0 | ✅ PASS |
| `sonhaphang__sheet1` | `SoNhapHang.xlsx` | 1,373 | 1,373 | 0 | ✅ PASS |
| `tonkho__sheet1` | `TonKho.xlsx` | 50 | 50 | 0 | ✅ PASS |

### SME: `biz_106`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `baocaotonkho__sheet1` | `BaoCaoTonKho.xlsx` | 50 | 50 | 0 | ✅ PASS |
| `danhsachchitietnhaphang__sheet1` | `DanhSachChiTietNhapHang.xlsx` | 1,562 | 1,562 | 0 | ✅ PASS |
| `danhsachdonvitinh__sheet1` | `DanhSachDonViTinh.xlsx` | 2 | 2 | 0 | ✅ PASS |
| `danhsachhoadon__sheet1` | `DanhSachHoaDon.xlsx` | 78,847 | 78,847 | 0 | ✅ PASS |
| `danhsachhoadonchitiet_1__sheet1` | `DanhSachHoaDonChiTiet_1.xlsx` | 100,000 | 100,000 | 0 | ✅ PASS |
| `danhsachhoadonchitiet_2__sheet1` | `DanhSachHoaDonChiTiet_2.xlsx` | 29,416 | 29,416 | 0 | ✅ PASS |
| `danhsachkhachhang__sheet1` | `DanhSachKhachHang.xlsx` | 240 | 240 | 0 | ✅ PASS |
| `danhsachnhaphang__sheet1` | `DanhSachNhapHang.xlsx` | 513 | 513 | 0 | ✅ PASS |
| `danhsachsanpham__sheet1` | `DanhSachSanPham.xlsx` | 50 | 50 | 0 | ✅ PASS |
| `soquy__sheet1` | `SoQuy.xlsx` | 78,673 | 78,673 | 0 | ✅ PASS |

### SME: `biz_107`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `sobanhang__sheet1` | `SoBanHang.xlsx` | 43,605 | 43,079 | 526 | ✅ PASS |

### SME: `biz_108`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `baocaotonkho__sheet1` | `BaoCaoTonKho.xlsx` | 60 | 60 | 0 | ✅ PASS |
| `danhsachchitietnhaphang__sheet1` | `DanhSachChiTietNhapHang.xlsx` | 2,293 | 2,293 | 0 | ✅ PASS |
| `danhsachhoadon__sheet1` | `DanhSachHoaDon.xlsx` | 31,501 | 31,501 | 0 | ✅ PASS |
| `danhsachhoadonchitiet__sheet1` | `DanhSachHoaDonChiTiet.xlsx` | 78,983 | 78,983 | 0 | ✅ PASS |
| `danhsachkhachhang__sheet1` | `DanhSachKhachHang.xlsx` | 300 | 300 | 0 | ✅ PASS |
| `danhsachnhaphang__sheet1` | `DanhSachNhapHang.xlsx` | 499 | 499 | 0 | ✅ PASS |
| `danhsachsanpham__sheet1` | `DanhSachSanPham.xlsx` | 60 | 60 | 0 | ✅ PASS |

### SME: `biz_109`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `danhsachhoadonchitiet__sheet1` | `DanhSachHoaDonChiTiet.xlsx` | 83,284 | 83,284 | 0 | ✅ PASS |
| `dulieubanhang__danhsachhoadon` | `DuLieuBanHang.xlsx` | 33,065 | 33,065 | 0 | ✅ PASS |
| `dulieubanhang__danhsachsanpham` | `DuLieuBanHang.xlsx` | 60 | 60 | 0 | ✅ PASS |
| `dulieubanhang__danhsachkhachhang` | `DuLieuBanHang.xlsx` | 320 | 320 | 0 | ✅ PASS |
| `dulieubanhang__baocaotonkho` | `DuLieuBanHang.xlsx` | 60 | 60 | 0 | ✅ PASS |
| `dulieubanhang__danhsachnhaphang` | `DuLieuBanHang.xlsx` | 561 | 561 | 0 | ✅ PASS |
| `dulieubanhang__danhsachchitietnhaphang` | `DuLieuBanHang.xlsx` | 2,225 | 2,225 | 0 | ✅ PASS |
| `dulieubanhang__soquy` | `DuLieuBanHang.xlsx` | 36,974 | 36,974 | 0 | ✅ PASS |
| `dulieubanhang__danhsachdonvitinh` | `DuLieuBanHang.xlsx` | 77 | 77 | 0 | ✅ PASS |

### SME: `biz_110`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `danh_sach_hoa_don` | `danh_sach_hoa_don.csv` | 29,317 | 28,888 | 429 | ✅ PASS |

### SME: `biz_111`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `chi_tiet_don` | `chi_tiet_don.csv` | 106,585 | 106,585 | 0 | ✅ PASS |
| `don_hang` | `don_hang.csv` | 66,469 | 66,469 | 0 | ✅ PASS |
| `khach_hang` | `khach_hang.csv` | 200 | 200 | 0 | ✅ PASS |
| `san_pham` | `san_pham.csv` | 50 | 50 | 0 | ✅ PASS |
| `thanh_toan` | `thanh_toan.csv` | 66,195 | 66,195 | 0 | ✅ PASS |

### SME: `biz_112`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `danh_sách_hàng_hóa__sheet1` | `Danh sách hàng hóa.xlsx` | 50 | 50 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang_1__t04_2025` | `So_chi_tiet_ban_hang_1.xlsx` | 6,523 | 6,523 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang_1__t05_2025` | `So_chi_tiet_ban_hang_1.xlsx` | 6,902 | 6,902 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang_1__t06_2025` | `So_chi_tiet_ban_hang_1.xlsx` | 6,883 | 6,883 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang_1__t07_2025` | `So_chi_tiet_ban_hang_1.xlsx` | 6,892 | 6,892 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang_1__t08_2025` | `So_chi_tiet_ban_hang_1.xlsx` | 7,419 | 7,419 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang_1__t09_2025` | `So_chi_tiet_ban_hang_1.xlsx` | 6,953 | 6,953 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang_1__t10_2025` | `So_chi_tiet_ban_hang_1.xlsx` | 7,162 | 7,162 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang_1__t11_2025` | `So_chi_tiet_ban_hang_1.xlsx` | 7,156 | 7,156 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang_1__t12_2025` | `So_chi_tiet_ban_hang_1.xlsx` | 7,240 | 7,240 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang_1__t01_2026` | `So_chi_tiet_ban_hang_1.xlsx` | 7,478 | 7,478 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang_1__t02_2026` | `So_chi_tiet_ban_hang_1.xlsx` | 5,267 | 5,267 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang_1__t03_2026` | `So_chi_tiet_ban_hang_1.xlsx` | 7,593 | 7,593 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang_1__t04_2026` | `So_chi_tiet_ban_hang_1.xlsx` | 7,316 | 7,316 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang_1__t05_2026` | `So_chi_tiet_ban_hang_1.xlsx` | 7,802 | 7,802 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang_2026__t06_2026` | `So_chi_tiet_ban_hang_2026.xlsx` | 7,083 | 7,083 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang_2026__t07_2026` | `So_chi_tiet_ban_hang_2026.xlsx` | 7,656 | 7,656 | 0 | ✅ PASS |

### SME: `biz_113`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `sobanhang__sheet1` | `SoBanHang.xlsx` | 32,994 | 32,994 | 0 | ✅ PASS |

### SME: `biz_114`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `ban_hang` | `ban_hang.csv` | 26,119 | 26,119 | 0 | ✅ PASS |

### SME: `biz_115`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `bảng_kê_phiếu_giao_hàng__sheet1` | `Bảng kê phiếu giao hàng.xlsx` | 24,877 | 24,877 | 0 | ✅ PASS |
| `chi_tiết_công_nợ_theo_hạn__sheet1` | `Chi tiết công nợ theo hạn.xlsx` | 2,304 | 2,304 | 0 | ✅ PASS |
| `danh_sách_hàng_hóa__sheet1` | `Danh sách hàng hóa.xlsx` | 60 | 60 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__02_2025` | `So_chi_tiet_ban_hang.xlsx` | 1,538 | 1,538 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__03_2025` | `So_chi_tiet_ban_hang.xlsx` | 2,055 | 2,055 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__04_2025` | `So_chi_tiet_ban_hang.xlsx` | 1,996 | 1,996 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__05_2025` | `So_chi_tiet_ban_hang.xlsx` | 1,994 | 1,994 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__06_2025` | `So_chi_tiet_ban_hang.xlsx` | 1,924 | 1,924 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__07_2025` | `So_chi_tiet_ban_hang.xlsx` | 1,910 | 1,910 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__08_2025` | `So_chi_tiet_ban_hang.xlsx` | 1,861 | 1,861 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__09_2025` | `So_chi_tiet_ban_hang.xlsx` | 1,940 | 1,940 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__10_2025` | `So_chi_tiet_ban_hang.xlsx` | 1,889 | 1,889 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__11_2025` | `So_chi_tiet_ban_hang.xlsx` | 1,824 | 1,824 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__12_2025` | `So_chi_tiet_ban_hang.xlsx` | 1,935 | 1,935 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__01_2026` | `So_chi_tiet_ban_hang.xlsx` | 1,895 | 1,895 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__02_2026` | `So_chi_tiet_ban_hang.xlsx` | 1,252 | 1,252 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__03_2026` | `So_chi_tiet_ban_hang.xlsx` | 1,970 | 1,970 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__04_2026` | `So_chi_tiet_ban_hang.xlsx` | 1,759 | 1,759 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__05_2026` | `So_chi_tiet_ban_hang.xlsx` | 979 | 979 | 0 | ✅ PASS |

### SME: `biz_116`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `bao_cao_ban_hang__so_chi_tiet_ban_hang` | `Bao_cao_ban_hang.xlsx` | 39,889 | 39,889 | 0 | ✅ PASS |
| `bao_cao_ban_hang__danh_sách_hàng_hóa` | `Bao_cao_ban_hang.xlsx` | 55 | 55 | 0 | ✅ PASS |
| `bao_cao_ban_hang__bảng_kê_phiếu_giao_hàng` | `Bao_cao_ban_hang.xlsx` | 35,370 | 35,370 | 0 | ✅ PASS |
| `bao_cao_ban_hang__chi_tiết_công_nợ_theo_hạn` | `Bao_cao_ban_hang.xlsx` | 3,803 | 3,803 | 0 | ✅ PASS |

### SME: `biz_117`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `banggia__sheet1` | `BangGia.xlsx` | 100 | 100 | 0 | ✅ PASS |
| `danhmuc__sheet1` | `DanhMuc.xlsx` | 14 | 14 | 0 | ✅ PASS |
| `sobanhang__tháng_01_2025` | `SoBanHang.xlsx` | 1,598 | 1,597 | 0 | ✅ PASS |
| `sobanhang__tháng_02_2025` | `SoBanHang.xlsx` | 1,534 | 1,533 | 0 | ✅ PASS |
| `sobanhang__tháng_03_2025` | `SoBanHang.xlsx` | 2,073 | 2,072 | 0 | ✅ PASS |
| `sobanhang__tháng_04_2025` | `SoBanHang.xlsx` | 1,992 | 1,991 | 0 | ✅ PASS |
| `sobanhang__tháng_05_2025` | `SoBanHang.xlsx` | 2,102 | 2,101 | 0 | ✅ PASS |
| `sobanhang__tháng_06_2025` | `SoBanHang.xlsx` | 2,092 | 2,090 | 0 | ✅ PASS |
| `sobanhang__tháng_07_2025` | `SoBanHang.xlsx` | 1,973 | 1,972 | 0 | ✅ PASS |
| `sobanhang__tháng_08_2025` | `SoBanHang.xlsx` | 2,116 | 2,114 | 0 | ✅ PASS |
| `sobanhang__tháng_09_2025` | `SoBanHang.xlsx` | 2,123 | 2,122 | 0 | ✅ PASS |
| `sobanhang__tháng_10_2025` | `SoBanHang.xlsx` | 2,050 | 2,049 | 0 | ✅ PASS |
| `sobanhang__tháng_11_2025` | `SoBanHang.xlsx` | 2,015 | 2,013 | 0 | ✅ PASS |
| `sobanhang__tháng_12_2025` | `SoBanHang.xlsx` | 2,117 | 2,115 | 0 | ✅ PASS |
| `sobanhang__tháng_01_2026` | `SoBanHang.xlsx` | 2,350 | 2,349 | 0 | ✅ PASS |
| `sobanhang__tháng_02_2026` | `SoBanHang.xlsx` | 1,517 | 1,516 | 0 | ✅ PASS |
| `sobanhang__tháng_03_2026` | `SoBanHang.xlsx` | 2,340 | 2,338 | 0 | ✅ PASS |
| `sobanhang__tháng_04_2026` | `SoBanHang.xlsx` | 2,334 | 2,332 | 0 | ✅ PASS |
| `sobanhang__tháng_05_2026` | `SoBanHang.xlsx` | 1,519 | 1,518 | 0 | ✅ PASS |
| `sogiaohang__sheet1` | `SoGiaoHang.xlsx` | 28,411 | 28,411 | 0 | ✅ PASS |
| `sohanno__sheet1` | `SoHanNo.xlsx` | 2,722 | 2,722 | 0 | ✅ PASS |
| `sonhaphang__sheet1` | `SoNhapHang.xlsx` | 1,134 | 1,134 | 0 | ✅ PASS |
| `tonkho__sheet1` | `TonKho.xlsx` | 60 | 60 | 0 | ✅ PASS |

### SME: `biz_118`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `bảng_kê_phiếu_giao_hàng__sheet1` | `Bảng kê phiếu giao hàng.xlsx` | 41,198 | 41,198 | 0 | ✅ PASS |
| `chi_tiết_công_nợ_theo_hạn__sheet1` | `Chi tiết công nợ theo hạn.xlsx` | 4,915 | 4,915 | 0 | ✅ PASS |
| `danh_sách_hàng_hóa__sheet1` | `Danh sách hàng hóa.xlsx` | 55 | 55 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t02_2025` | `So_chi_tiet_ban_hang.xlsx` | 2,075 | 2,075 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t03_2025` | `So_chi_tiet_ban_hang.xlsx` | 2,529 | 2,529 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t04_2025` | `So_chi_tiet_ban_hang.xlsx` | 2,463 | 2,463 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t05_2025` | `So_chi_tiet_ban_hang.xlsx` | 2,664 | 2,664 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t06_2025` | `So_chi_tiet_ban_hang.xlsx` | 2,534 | 2,534 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t07_2025` | `So_chi_tiet_ban_hang.xlsx` | 2,454 | 2,454 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t08_2025` | `So_chi_tiet_ban_hang.xlsx` | 2,476 | 2,476 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t09_2025` | `So_chi_tiet_ban_hang.xlsx` | 2,592 | 2,592 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t10_2025` | `So_chi_tiet_ban_hang.xlsx` | 2,395 | 2,395 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t11_2025` | `So_chi_tiet_ban_hang.xlsx` | 2,454 | 2,454 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t12_2025` | `So_chi_tiet_ban_hang.xlsx` | 2,514 | 2,514 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t01_2026` | `So_chi_tiet_ban_hang.xlsx` | 2,561 | 2,561 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t02_2026` | `So_chi_tiet_ban_hang.xlsx` | 1,623 | 1,623 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t03_2026` | `So_chi_tiet_ban_hang.xlsx` | 2,437 | 2,437 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t04_2026` | `So_chi_tiet_ban_hang.xlsx` | 2,349 | 2,349 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t05_2026` | `So_chi_tiet_ban_hang.xlsx` | 2,383 | 2,383 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t06_2026` | `So_chi_tiet_ban_hang.xlsx` | 2,188 | 2,188 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t07_2026` | `So_chi_tiet_ban_hang.xlsx` | 2,263 | 2,263 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t08_2026` | `So_chi_tiet_ban_hang.xlsx` | 2,295 | 2,295 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang__t09_2026` | `So_chi_tiet_ban_hang.xlsx` | 752 | 752 | 0 | ✅ PASS |

### SME: `biz_119`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `baocaotonkho__sheet1` | `BaoCaoTonKho.xlsx` | 70 | 70 | 0 | ✅ PASS |
| `danhsachchitietnhaphang__sheet1` | `DanhSachChiTietNhapHang.xlsx` | 3,122 | 3,122 | 0 | ✅ PASS |
| `danhsachhoadon__t01_2025` | `DanhSachHoaDon.xlsx` | 2,069 | 2,069 | 0 | ✅ PASS |
| `danhsachhoadon__t02_2025` | `DanhSachHoaDon.xlsx` | 1,823 | 1,823 | 0 | ✅ PASS |
| `danhsachhoadon__t03_2025` | `DanhSachHoaDon.xlsx` | 2,032 | 2,032 | 0 | ✅ PASS |
| `danhsachhoadon__t04_2025` | `DanhSachHoaDon.xlsx` | 1,952 | 1,952 | 0 | ✅ PASS |
| `danhsachhoadon__t05_2025` | `DanhSachHoaDon.xlsx` | 2,006 | 2,006 | 0 | ✅ PASS |
| `danhsachhoadon__t06_2025` | `DanhSachHoaDon.xlsx` | 1,880 | 1,880 | 0 | ✅ PASS |
| `danhsachhoadon__t07_2025` | `DanhSachHoaDon.xlsx` | 1,912 | 1,912 | 0 | ✅ PASS |
| `danhsachhoadon__t08_2025` | `DanhSachHoaDon.xlsx` | 1,926 | 1,926 | 0 | ✅ PASS |
| `danhsachhoadon__t09_2025` | `DanhSachHoaDon.xlsx` | 1,867 | 1,867 | 0 | ✅ PASS |
| `danhsachhoadon__t10_2025` | `DanhSachHoaDon.xlsx` | 1,828 | 1,828 | 0 | ✅ PASS |
| `danhsachhoadon__t11_2025` | `DanhSachHoaDon.xlsx` | 1,764 | 1,764 | 0 | ✅ PASS |
| `danhsachhoadon__t12_2025` | `DanhSachHoaDon.xlsx` | 1,834 | 1,834 | 0 | ✅ PASS |
| `danhsachhoadon__t01_2026` | `DanhSachHoaDon.xlsx` | 1,754 | 1,754 | 0 | ✅ PASS |
| `danhsachhoadon__t02_2026` | `DanhSachHoaDon.xlsx` | 1,746 | 1,746 | 0 | ✅ PASS |
| `danhsachhoadon__t03_2026` | `DanhSachHoaDon.xlsx` | 1,728 | 1,728 | 0 | ✅ PASS |
| `danhsachhoadon__t04_2026` | `DanhSachHoaDon.xlsx` | 1,689 | 1,689 | 0 | ✅ PASS |
| `danhsachhoadon__t05_2026` | `DanhSachHoaDon.xlsx` | 1,764 | 1,764 | 0 | ✅ PASS |
| `danhsachhoadon__t06_2026` | `DanhSachHoaDon.xlsx` | 1,730 | 1,730 | 0 | ✅ PASS |
| `danhsachhoadon__t07_2026` | `DanhSachHoaDon.xlsx` | 743 | 743 | 0 | ✅ PASS |
| `danhsachhoadonchitiet__sheet1` | `DanhSachHoaDonChiTiet.xlsx` | 65,731 | 65,731 | 0 | ✅ PASS |
| `danhsachhoadonchitietlo__sheet1` | `DanhSachHoaDonChiTietLo.xlsx` | 65,483 | 65,483 | 0 | ✅ PASS |
| `danhsachkhachhang__sheet1` | `DanhSachKhachHang.xlsx` | 300 | 300 | 0 | ✅ PASS |
| `danhsachlohang__sheet1` | `DanhSachLoHang.xlsx` | 3,122 | 3,122 | 0 | ✅ PASS |
| `danhsachnhaphang__sheet1` | `DanhSachNhapHang.xlsx` | 554 | 554 | 0 | ✅ PASS |
| `danhsachsanpham__sheet1` | `DanhSachSanPham.xlsx` | 70 | 70 | 0 | ✅ PASS |
| `danhsachthuoc__sheet1` | `DanhSachThuoc.xlsx` | 70 | 70 | 0 | ✅ PASS |

### SME: `biz_120`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `baocaotonkho__sheet1` | `BaoCaoTonKho.xlsx` | 80 | 80 | 0 | ✅ PASS |
| `danhsachchitietnhaphang__sheet1` | `DanhSachChiTietNhapHang.xlsx` | 3,866 | 3,866 | 0 | ✅ PASS |
| `danhsachhoadon__01_2025` | `DanhSachHoaDon.xlsx` | 2,584 | 2,584 | 0 | ✅ PASS |
| `danhsachhoadon__02_2025` | `DanhSachHoaDon.xlsx` | 2,459 | 2,459 | 0 | ✅ PASS |
| `danhsachhoadon__03_2025` | `DanhSachHoaDon.xlsx` | 2,760 | 2,760 | 0 | ✅ PASS |
| `danhsachhoadon__04_2025` | `DanhSachHoaDon.xlsx` | 2,577 | 2,577 | 0 | ✅ PASS |
| `danhsachhoadon__05_2025` | `DanhSachHoaDon.xlsx` | 2,698 | 2,698 | 0 | ✅ PASS |
| `danhsachhoadon__06_2025` | `DanhSachHoaDon.xlsx` | 2,653 | 2,653 | 0 | ✅ PASS |
| `danhsachhoadon__07_2025` | `DanhSachHoaDon.xlsx` | 2,783 | 2,783 | 0 | ✅ PASS |
| `danhsachhoadon__08_2025` | `DanhSachHoaDon.xlsx` | 2,709 | 2,709 | 0 | ✅ PASS |
| `danhsachhoadon__09_2025` | `DanhSachHoaDon.xlsx` | 2,797 | 2,797 | 0 | ✅ PASS |
| `danhsachhoadon__10_2025` | `DanhSachHoaDon.xlsx` | 2,785 | 2,785 | 0 | ✅ PASS |
| `danhsachhoadon__11_2025` | `DanhSachHoaDon.xlsx` | 2,820 | 2,820 | 0 | ✅ PASS |
| `danhsachhoadon__12_2025` | `DanhSachHoaDon.xlsx` | 2,884 | 2,884 | 0 | ✅ PASS |
| `danhsachhoadon__01_2026` | `DanhSachHoaDon.xlsx` | 3,003 | 3,003 | 0 | ✅ PASS |
| `danhsachhoadon__02_2026` | `DanhSachHoaDon.xlsx` | 2,817 | 2,817 | 0 | ✅ PASS |
| `danhsachhoadon__03_2026` | `DanhSachHoaDon.xlsx` | 3,001 | 3,001 | 0 | ✅ PASS |
| `danhsachhoadon__04_2026` | `DanhSachHoaDon.xlsx` | 2,909 | 2,909 | 0 | ✅ PASS |
| `danhsachhoadon__05_2026` | `DanhSachHoaDon.xlsx` | 3,054 | 3,054 | 0 | ✅ PASS |
| `danhsachhoadon__06_2026` | `DanhSachHoaDon.xlsx` | 1,096 | 1,096 | 0 | ✅ PASS |
| `danhsachhoadonchitiet__sheet1` | `DanhSachHoaDonChiTiet.xlsx` | 90,706 | 90,706 | 0 | ✅ PASS |
| `danhsachhoadonchitietlo__sheet1` | `DanhSachHoaDonChiTietLo.xlsx` | 92,759 | 92,759 | 0 | ✅ PASS |
| `danhsachkhachhang__sheet1` | `DanhSachKhachHang.xlsx` | 350 | 350 | 0 | ✅ PASS |
| `danhsachlohang__sheet1` | `DanhSachLoHang.xlsx` | 3,866 | 3,866 | 0 | ✅ PASS |
| `danhsachnhaphang__sheet1` | `DanhSachNhapHang.xlsx` | 526 | 526 | 0 | ✅ PASS |
| `danhsachsanpham__sheet1` | `DanhSachSanPham.xlsx` | 80 | 80 | 0 | ✅ PASS |
| `danhsachthuoc__sheet1` | `DanhSachThuoc.xlsx` | 80 | 80 | 0 | ✅ PASS |

### SME: `biz_121`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `donhang_chitiet__sheet1` | `DonHang_ChiTiet.xlsx` | 82,920 | 82,920 | 0 | ✅ PASS |
| `dulieuxuat__danhsachquydoi` | `DuLieuXuat.xlsx` | 83 | 83 | 0 | ✅ PASS |
| `dulieuxuat__danhsachsanpham` | `DuLieuXuat.xlsx` | 80 | 80 | 0 | ✅ PASS |
| `dulieuxuat__donnhaphang` | `DuLieuXuat.xlsx` | 566 | 566 | 0 | ✅ PASS |
| `dulieuxuat__donnhaphang_chitiet` | `DuLieuXuat.xlsx` | 3,665 | 3,665 | 0 | ✅ PASS |
| `dulieuxuat__donhang_lo` | `DuLieuXuat.xlsx` | 84,745 | 84,745 | 0 | ✅ PASS |
| `dulieuxuat__danhsachthuoc` | `DuLieuXuat.xlsx` | 80 | 80 | 0 | ✅ PASS |

### SME: `biz_122`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `danhsachquydoi__sheet1` | `DanhSachQuyDoi.xlsx` | 83 | 83 | 0 | ✅ PASS |
| `danhsachsanpham__sheet1` | `DanhSachSanPham.xlsx` | 75 | 75 | 0 | ✅ PASS |
| `danhsachthuoc__sheet1` | `DanhSachThuoc.xlsx` | 75 | 75 | 0 | ✅ PASS |
| `donhang_chitiet_1__t01_2025` | `DonHang_ChiTiet_1.xlsx` | 5,516 | 5,516 | 0 | ✅ PASS |
| `donhang_chitiet_1__t02_2025` | `DonHang_ChiTiet_1.xlsx` | 4,909 | 4,909 | 0 | ✅ PASS |
| `donhang_chitiet_1__t03_2025` | `DonHang_ChiTiet_1.xlsx` | 5,355 | 5,355 | 0 | ✅ PASS |
| `donhang_chitiet_1__t04_2025` | `DonHang_ChiTiet_1.xlsx` | 5,080 | 5,080 | 0 | ✅ PASS |
| `donhang_chitiet_1__t05_2025` | `DonHang_ChiTiet_1.xlsx` | 5,600 | 5,600 | 0 | ✅ PASS |
| `donhang_chitiet_1__t06_2025` | `DonHang_ChiTiet_1.xlsx` | 5,427 | 5,427 | 0 | ✅ PASS |
| `donhang_chitiet_1__t07_2025` | `DonHang_ChiTiet_1.xlsx` | 5,446 | 5,446 | 0 | ✅ PASS |
| `donhang_chitiet_1__t08_2025` | `DonHang_ChiTiet_1.xlsx` | 5,437 | 5,437 | 0 | ✅ PASS |
| `donhang_chitiet_1__t09_2025` | `DonHang_ChiTiet_1.xlsx` | 5,635 | 5,635 | 0 | ✅ PASS |
| `donhang_chitiet_1__t10_2025` | `DonHang_ChiTiet_1.xlsx` | 5,571 | 5,571 | 0 | ✅ PASS |
| `donhang_chitiet_1__t11_2025` | `DonHang_ChiTiet_1.xlsx` | 5,588 | 5,588 | 0 | ✅ PASS |
| `donhang_chitiet_1__t12_2025` | `DonHang_ChiTiet_1.xlsx` | 5,698 | 5,698 | 0 | ✅ PASS |
| `donhang_chitiet_1__t01_2026` | `DonHang_ChiTiet_1.xlsx` | 5,827 | 5,827 | 0 | ✅ PASS |
| `donhang_chitiet_1__t02_2026` | `DonHang_ChiTiet_1.xlsx` | 5,552 | 5,552 | 0 | ✅ PASS |
| `donhang_chitiet_1__t03_2026` | `DonHang_ChiTiet_1.xlsx` | 6,018 | 6,018 | 0 | ✅ PASS |
| `donhang_chitiet_1__t04_2026` | `DonHang_ChiTiet_1.xlsx` | 5,815 | 5,815 | 0 | ✅ PASS |
| `donhang_chitiet_1__t05_2026` | `DonHang_ChiTiet_1.xlsx` | 6,004 | 6,004 | 0 | ✅ PASS |
| `donhang_chitiet_2026__t06_2026` | `DonHang_ChiTiet_2026.xlsx` | 5,751 | 5,751 | 0 | ✅ PASS |
| `donhang_chitiet_2026__t07_2026` | `DonHang_ChiTiet_2026.xlsx` | 3,434 | 3,434 | 0 | ✅ PASS |
| `donhang_lo_1__sheet1` | `DonHang_Lo_1.xlsx` | 100,000 | 100,000 | 0 | ✅ PASS |
| `donhang_lo_2__sheet1` | `DonHang_Lo_2.xlsx` | 5,799 | 5,799 | 0 | ✅ PASS |
| `donnhaphang__sheet1` | `DonNhapHang.xlsx` | 560 | 560 | 0 | ✅ PASS |
| `donnhaphang_chitiet__sheet1` | `DonNhapHang_ChiTiet.xlsx` | 4,051 | 4,051 | 0 | ✅ PASS |

### SME: `biz_123`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `sqlite__chi_nhanh` | `pos.sqlite` | 1 | 1 | 0 | ✅ PASS |
| `sqlite__nhan_vien` | `pos.sqlite` | 3 | 3 | 0 | ✅ PASS |
| `sqlite__khach_hang` | `pos.sqlite` | 300 | 300 | 0 | ✅ PASS |
| `sqlite__nha_cung_cap` | `pos.sqlite` | 5 | 5 | 0 | ✅ PASS |
| `sqlite__san_pham` | `pos.sqlite` | 80 | 80 | 0 | ✅ PASS |
| `sqlite__don_vi_sp` | `pos.sqlite` | 83 | 83 | 0 | ✅ PASS |
| `sqlite__phieu_nhap` | `pos.sqlite` | 540 | 540 | 0 | ✅ PASS |
| `sqlite__chi_tiet_nhap` | `pos.sqlite` | 2,953 | 2,953 | 0 | ✅ PASS |
| `sqlite__don_hang` | `pos.sqlite` | 33,630 | 33,630 | 0 | ✅ PASS |
| `sqlite__chi_tiet_don` | `pos.sqlite` | 64,149 | 64,149 | 0 | ✅ PASS |
| `sqlite__thanh_toan` | `pos.sqlite` | 33,816 | 33,816 | 0 | ✅ PASS |
| `sqlite__tra_hang` | `pos.sqlite` | 273 | 273 | 0 | ✅ PASS |
| `sqlite__the_kho` | `pos.sqlite` | 65,514 | 65,514 | 0 | ✅ PASS |
| `sqlite__lich_su_gia` | `pos.sqlite` | 109 | 109 | 0 | ✅ PASS |
| `sqlite__lo_hang` | `pos.sqlite` | 2,953 | 2,953 | 0 | ✅ PASS |
| `sqlite__chi_tiet_don_lo` | `pos.sqlite` | 64,422 | 64,422 | 0 | ✅ PASS |
| `sqlite__thong_tin_thuoc` | `pos.sqlite` | 80 | 80 | 0 | ✅ PASS |

### SME: `biz_124`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `banhang_bantheolo__sheet1` | `BanHang_BanTheoLo.xlsx` | 97,880 | 97,880 | 0 | ✅ PASS |
| `banhang_chitiethoadon__sheet1` | `BanHang_ChiTietHoaDon.xlsx` | 97,033 | 97,033 | 0 | ✅ PASS |
| `banhang_donviquydoi__sheet1` | `BanHang_DonViQuyDoi.xlsx` | 83 | 83 | 0 | ✅ PASS |
| `banhang_hanghoa__sheet1` | `BanHang_HangHoa.xlsx` | 80 | 80 | 0 | ✅ PASS |
| `banhang_hoadon__sheet1` | `BanHang_HoaDon.xlsx` | 51,044 | 51,044 | 0 | ✅ PASS |
| `banhang_khachhang__sheet1` | `BanHang_KhachHang.xlsx` | 380 | 380 | 0 | ✅ PASS |
| `banhang_lichsugia__sheet1` | `BanHang_LichSuGia.xlsx` | 114 | 114 | 0 | ✅ PASS |
| `banhang_lohang__sheet1` | `BanHang_LoHang.xlsx` | 3,943 | 3,943 | 0 | ✅ PASS |
| `banhang_phieuthu__sheet1` | `BanHang_PhieuThu.xlsx` | 51,238 | 51,238 | 0 | ✅ PASS |
| `banhang_thuoc__sheet1` | `BanHang_Thuoc.xlsx` | 80 | 80 | 0 | ✅ PASS |
| `sotay_chiphi__sheet1` | `SoTay_ChiPhi.xlsx` | 75 | 75 | 0 | ✅ PASS |
| `sotay_nhaphang__sheet1` | `SoTay_NhapHang.xlsx` | 3,943 | 3,943 | 0 | ✅ PASS |
| `ton_kho` | `ton_kho.csv` | 80 | 80 | 0 | ✅ PASS |

### SME: `biz_125`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `ban_hang` | `ban_hang.csv` | 79,052 | 79,052 | 0 | ✅ PASS |

### SME: `biz_126`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `sobanhang__sheet1` | `SoBanHang.xlsx` | 66,429 | 66,429 | 0 | ✅ PASS |

### SME: `biz_127`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `chi_tiet_don` | `chi_tiet_don.csv` | 131,192 | 131,192 | 0 | ✅ PASS |
| `don_hang` | `don_hang.csv` | 33,874 | 33,874 | 0 | ✅ PASS |
| `khach_hang` | `khach_hang.csv` | 200 | 200 | 0 | ✅ PASS |
| `san_pham` | `san_pham.csv` | 61 | 61 | 0 | ✅ PASS |
| `thanh_toan` | `thanh_toan.csv` | 33,473 | 33,473 | 0 | ✅ PASS |

### SME: `biz_128`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `baocaotonkho__sheet1` | `BaoCaoTonKho.xlsx` | 55 | 55 | 0 | ✅ PASS |
| `danhsachchitietnhaphang__sheet1` | `DanhSachChiTietNhapHang.xlsx` | 1,454 | 1,454 | 0 | ✅ PASS |
| `danhsachhoadon__04_2025` | `DanhSachHoaDon.xlsx` | 1,537 | 1,537 | 0 | ✅ PASS |
| `danhsachhoadon__05_2025` | `DanhSachHoaDon.xlsx` | 1,524 | 1,524 | 0 | ✅ PASS |
| `danhsachhoadon__06_2025` | `DanhSachHoaDon.xlsx` | 1,389 | 1,389 | 0 | ✅ PASS |
| `danhsachhoadon__07_2025` | `DanhSachHoaDon.xlsx` | 1,575 | 1,575 | 0 | ✅ PASS |
| `danhsachhoadon__08_2025` | `DanhSachHoaDon.xlsx` | 1,555 | 1,555 | 0 | ✅ PASS |
| `danhsachhoadon__09_2025` | `DanhSachHoaDon.xlsx` | 1,539 | 1,539 | 0 | ✅ PASS |
| `danhsachhoadon__10_2025` | `DanhSachHoaDon.xlsx` | 1,596 | 1,596 | 0 | ✅ PASS |
| `danhsachhoadon__11_2025` | `DanhSachHoaDon.xlsx` | 1,457 | 1,457 | 0 | ✅ PASS |
| `danhsachhoadon__12_2025` | `DanhSachHoaDon.xlsx` | 1,573 | 1,573 | 0 | ✅ PASS |
| `danhsachhoadon__01_2026` | `DanhSachHoaDon.xlsx` | 1,615 | 1,615 | 0 | ✅ PASS |
| `danhsachhoadon__02_2026` | `DanhSachHoaDon.xlsx` | 1,001 | 1,001 | 0 | ✅ PASS |
| `danhsachhoadon__03_2026` | `DanhSachHoaDon.xlsx` | 1,611 | 1,611 | 0 | ✅ PASS |
| `danhsachhoadon__04_2026` | `DanhSachHoaDon.xlsx` | 1,602 | 1,602 | 0 | ✅ PASS |
| `danhsachhoadon__05_2026` | `DanhSachHoaDon.xlsx` | 1,601 | 1,601 | 0 | ✅ PASS |
| `danhsachhoadon__06_2026` | `DanhSachHoaDon.xlsx` | 1,592 | 1,592 | 0 | ✅ PASS |
| `danhsachhoadon__07_2026` | `DanhSachHoaDon.xlsx` | 1,684 | 1,684 | 0 | ✅ PASS |
| `danhsachhoadon__08_2026` | `DanhSachHoaDon.xlsx` | 1,690 | 1,690 | 0 | ✅ PASS |
| `danhsachhoadon__09_2026` | `DanhSachHoaDon.xlsx` | 364 | 364 | 0 | ✅ PASS |
| `danhsachhoadonchitiet__sheet1` | `DanhSachHoaDonChiTiet.xlsx` | 99,650 | 99,650 | 0 | ✅ PASS |
| `danhsachhoadonphongban__sheet1` | `DanhSachHoaDonPhongBan.xlsx` | 23,880 | 23,880 | 0 | ✅ PASS |
| `danhsachkhachhang__sheet1` | `DanhSachKhachHang.xlsx` | 180 | 180 | 0 | ✅ PASS |
| `danhsachnhaphang__sheet1` | `DanhSachNhapHang.xlsx` | 479 | 479 | 0 | ✅ PASS |
| `danhsachsanpham__sheet1` | `DanhSachSanPham.xlsx` | 56 | 56 | 0 | ✅ PASS |

### SME: `biz_129`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `chi_tiet_don` | `chi_tiet_don.csv` | 145,479 | 145,479 | 0 | ✅ PASS |
| `don_hang` | `don_hang.csv` | 38,499 | 38,499 | 0 | ✅ PASS |
| `khach_hang` | `khach_hang.csv` | 220 | 220 | 0 | ✅ PASS |
| `san_pham` | `san_pham.csv` | 61 | 61 | 0 | ✅ PASS |
| `thanh_toan` | `thanh_toan.csv` | 38,072 | 38,072 | 0 | ✅ PASS |

### SME: `biz_130`

| Table Name | Source File | Raw Rows | Clean Rows | Pruned | Status |
|:---|:---|:---|:---|:---|:---|
| `danh_sách_hàng_hóa__sheet1` | `Danh sách hàng hóa.xlsx` | 61 | 61 | 0 | ✅ PASS |
| `so_chi_tiet_ban_hang_1__sheet1` | `So_chi_tiet_ban_hang_1.xlsx` | 100,000 | 99,653 | 347 | ✅ PASS |
| `so_chi_tiet_ban_hang_2__sheet1` | `So_chi_tiet_ban_hang_2.xlsx` | 72,530 | 72,283 | 247 | ✅ PASS |

## 5. Violations & Anomalies Log

✅ **Hoàn hảo:** Không phát hiện bất kỳ vi phạm nào trên toàn bộ các bảng được kiểm định.
- Tỷ lệ mất dữ liệu bất thường (Unexpected NaN Rate): **0.00%**
- Tỷ lệ lọc dòng nhầm (False Positive Drop Rate): **0.00%**
- Tính toàn vẹn số liệu và bảo toàn khối lượng tài chính: **100.00%**

---
*Report generated automatically by DataQualityAuditor (Milestone 3 Suite).*
