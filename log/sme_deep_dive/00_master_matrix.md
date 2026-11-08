# Master SME Deep-Dive Matrix (Toàn Bộ 30 Doanh Nghiệp Tập Train)

> **Cập nhật lúc:** 2026-11-07 16:33:28  
> **Nguồn dữ liệu:** `data/train/train/data/` (128 tệp dữ liệu, 30 folder SME)  
> **Thư mục báo cáo con:** Xem chi tiết từng SME tại [`log/sme_deep_dive/biz_XXX.md`](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive)

---

## 1. Bảng So Sánh Chi Tiết 30 Doanh Nghiệp, Cấu Trúc Bảng & Bẫy Dữ Liệu

| Mã SME | Ngành Hàng / Mô Tả | Số File | Tổng Bảng / Sheet | Bẫy Dữ Liệu Phát Hiện & Điểm Cần Chú Ý Khi Cleaning | Chi Tiết |
|---|---|---:|---:|---|:---:|
| `biz_101` | Dữ liệu biz_101 | 1 | 1 | Chuẩn hóa ngày/số định dạng VN | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_101.md) |
| `biz_102` | Dữ liệu biz_102 | 2 | 19 | Chuẩn hóa ngày/số định dạng VN | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_102.md) |
| `biz_103` | Dữ liệu biz_103 | 2 | 17 | Header lệch (Row 1-3) | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_103.md) |
| `biz_104` | Dữ liệu biz_104 | 2 | 2 | Chuẩn hóa ngày/số định dạng VN | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_104.md) |
| `biz_105` | Dữ liệu biz_105 | 6 | 21 | Header lệch (Row 1-3) | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_105.md) |
| `biz_106` | Dữ liệu biz_106 | 10 | 10 | Header lệch (Row 1-3) | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_106.md) |
| `biz_107` | Dữ liệu biz_107 | 1 | 1 | Không có Mã đơn / Tên khách | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_107.md) |
| `biz_108` | Dữ liệu biz_108 | 7 | 7 | Chuẩn hóa ngày/số định dạng VN | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_108.md) |
| `biz_109` | Dữ liệu biz_109 | 2 | 9 | Chuẩn hóa ngày/số định dạng VN | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_109.md) |
| `biz_110` | Dữ liệu biz_110 | 1 | 1 | Dòng 'Cộng ngày' lẫn trong đơn; Không có chi tiết mặt hàng (Unanswerable trap) | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_110.md) |
| `biz_111` | Dữ liệu biz_111 | 5 | 5 | Chuẩn hóa ngày/số định dạng VN | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_111.md) |
| `biz_112` | Dữ liệu biz_112 | 3 | 17 | Header lệch (Row 1-3) | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_112.md) |
| `biz_113` | Dữ liệu biz_113 | 1 | 1 | Không có Mã đơn / Tên khách | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_113.md) |
| `biz_114` | Dữ liệu biz_114 | 1 | 1 | Chuẩn hóa ngày/số định dạng VN | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_114.md) |
| `biz_115` | Dữ liệu biz_115 | 4 | 19 | Dòng Tổng cộng cuối bảng | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_115.md) |
| `biz_116` | Dữ liệu biz_116 | 1 | 4 | Chuẩn hóa ngày/số định dạng VN | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_116.md) |
| `biz_117` | Dữ liệu biz_117 | 7 | 23 | Header lệch (Row 1-3); Dòng Tổng cộng cuối bảng | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_117.md) |
| `biz_118` | Dữ liệu biz_118 | 4 | 23 | Header lệch (Row 1-3) | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_118.md) |
| `biz_119` | Dữ liệu biz_119 | 10 | 28 | Chuẩn hóa ngày/số định dạng VN | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_119.md) |
| `biz_120` | Dữ liệu biz_120 | 10 | 27 | Chuẩn hóa ngày/số định dạng VN | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_120.md) |
| `biz_121` | Dữ liệu biz_121 | 2 | 7 | Header lệch (Row 1-3) | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_121.md) |
| `biz_122` | Dữ liệu biz_122 | 9 | 26 | Header lệch (Row 1-3) | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_122.md) |
| `biz_123` | Dữ liệu biz_123 | 1 | 17 | Chuẩn hóa ngày/số định dạng VN | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_123.md) |
| `biz_124` | Dữ liệu biz_124 | 13 | 13 | Chuẩn hóa ngày/số định dạng VN | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_124.md) |
| `biz_125` | Dữ liệu biz_125 | 1 | 1 | Chuẩn hóa ngày/số định dạng VN | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_125.md) |
| `biz_126` | Dữ liệu biz_126 | 1 | 1 | Không có Mã đơn / Tên khách | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_126.md) |
| `biz_127` | Dữ liệu biz_127 | 5 | 5 | Chuẩn hóa ngày/số định dạng VN | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_127.md) |
| `biz_128` | Dữ liệu biz_128 | 8 | 25 | Chuẩn hóa ngày/số định dạng VN | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_128.md) |
| `biz_129` | Dữ liệu biz_129 | 5 | 5 | Chuẩn hóa ngày/số định dạng VN | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_129.md) |
| `biz_130` | Dữ liệu biz_130 | 3 | 3 | Header lệch (Row 1-3) | [Xem](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_130.md) |

---

## 2. Phân Tích 5 Cạm Bẫy Lớn Nhất Rút Ra Từ Việc Đọc Sâu 30 Doanh Nghiệp

### 1. Bẫy Dòng "Cộng Ngày" Xen Kẽ Trong Dữ Liệu (Ví dụ: `biz_110`)
- Trong bảng `danh_sach_hoa_don.csv` của `biz_110`, có **429 dòng** có `Bên mua: 'Cộng ngày DD/MM/YYYY'`.
- Đây là dòng cộng dồn doanh số của từng ngày. Nếu chạy `SUM(TongTien)` mà không lọc `WHERE "Mã bill" IS NOT NULL`, doanh thu sẽ bị **nhân đôi**!

### 2. Bẫy Tiêu Đề Báo Cáo Chiếm Dòng 0 và 1 (Ví dụ: `biz_105`, `biz_112`)
- File `So_chi_tiet_ban_hang_1.xlsx` của `biz_112` có dòng 0 là `"Kỳ báo cáo: toàn bộ"`, dòng 1 là `None`, **dòng 2** mới là header thật (`Ngày`, `Mã đơn hàng`, `Tên hàng hóa`...).
- File `SoBanHang_1.xlsx` của `biz_105` có dòng 0 là group header (`Hàng`, `Tiền`, `Đơn`), **dòng 1** mới là tên cột con (`so_luong`, `Unit`, `Trị giá`, `Status`...).

### 3. Bẫy Join Bằng Tên Hàng Hóa Thay Vì Mã SKU (Ví dụ: `biz_102`, `biz_103`, `biz_104`, `biz_115`)
- Sổ đơn hàng **hoàn toàn không có cột mã hàng hóa / mã sản phẩm**.
- Chỉ có cột `Tên sản phẩm`. Để nối sang bảng quy đổi đơn vị hoặc danh mục hàng hóa, bắt buộc phải **JOIN theo Tên sản phẩm** (cần chuẩn hóa khoảng trắng và chữ hoa/thường).

### 4. Bẫy Cửa Hàng Không Ghi Mã Đơn & Tên Khách (Ví dụ: `biz_107`, `biz_113`, `biz_126`)
- Sổ bán hàng tự ghi của chủ tiệm chỉ ghi từng dòng hàng bán lẻ: không có cột `Mã đơn hàng`, không có cột `Tên khách hàng`.
- Mọi câu hỏi liên quan đến "khách nào", "bao nhiêu đơn" phải xử lý theo quy tắc đặc biệt của Rulebook: đếm số dòng phát sinh hoặc xác định đơn theo nhóm ngày/giờ.

### 5. Bẫy Hỗn Hợp Chuỗi Số & Đơn Vị Trong Cùng Một Ô (Ví dụ: `biz_107`, `biz_112`)
- Cột `Số lượng` chứa chuỗi `'1 ly'`, `'1 hộp'`, `'3 lon'` thay vì số thuần túy.
- Cột `Đơn giá` chứa chuỗi phân cách nghìn và số thập phân `'45,000.0000'` hoặc `'25.000đ'`.
