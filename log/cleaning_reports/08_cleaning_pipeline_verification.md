# Báo Cáo Kiểm Tra Thực Nghiệm Pipeline Làm Sạch Dữ Liệu (30 Train SMEs)

> **Dự án:** Zalo AI Challenge — DataMate  
> **Thời gian thực thi:** 2026-11-07 17:25  
> **Mã nguồn kiểm thử:** [`src/zalochallenge/ingestion/`](file:///e:/Competitions/ZaloChallenge/src/zalochallenge/ingestion/)  
> **Notebook trực quan hóa:** [`notebook/04_data_cleaning_pipeline.ipynb`](file:///e:/Competitions/ZaloChallenge/notebook/04_data_cleaning_pipeline.ipynb)  
> **Biểu đồ trực quan:** [`log/figures/summary_rows_pruned.png`](file:///e:/Competitions/ZaloChallenge/log/figures/summary_rows_pruned.png)  

---

## 1. Kết Quả Tổng Thể Toàn Bộ 30 Doanh Nghiệp (Train Set)

Pipeline làm sạch dữ liệu tự động (`WorkbookCensus`, `HeaderDetector`, `DataCleaner`, `VNNormalizer`) đã quét và chuẩn hóa toàn bộ 30 SME với tỷ lệ thành công **100% (0 lỗi, 0 crash)**:

| Chỉ Số Đánh Giá | Giá Trị Thực Nghiệm | Ý Nghĩa / Tác Động Nghiệp Vụ |
|---|---:|---|
| **Tổng số doanh nghiệp (SMEs)** | **30 / 30** | Đầy đủ mọi ngành hàng từ F&B, thời trang, tạp hóa, vật liệu xây dựng, nhà thuốc đến quán bida, karaoke. |
| **Tổng số bảng dữ liệu sạch (Tables)** | **338 bảng** | Ingest từ hơn 130 sheet Excel (.xlsx), 21 file CSV và 1 database SQLite. |
| **Tổng số dòng dữ liệu ban đầu** | **3,996,976 dòng** | Khối lượng dữ liệu thô gần 4 triệu dòng trước khi làm sạch. |
| **Tổng số dòng dữ liệu sạch sau xử lý** | **3,610,700 dòng** | Dữ liệu chuẩn đã khử ô trống, khử dòng rác và kế thừa ô gộp. |
| **Tổng số dòng rác / dòng tổng bị lọc bỏ** | **386,276 dòng** | **9.66% dữ liệu thô là dòng tổng/dòng rác**. Lọc bỏ hoàn toàn nguy cơ nhân đôi/nhân ba doanh thu khi chạy `SUM()`. |

---

## 2. Bảng Thống Kê Chi Tiết 30 Doanh Nghiệp

| Mã SME | Archetype Cấu Trúc | Số File | Số Bảng | Dòng Gốc | Dòng Sạch | Dòng Bị Lọc | Trạng Thái |
|---|---|---:|---:|---:|---:|---:|:---:|
| `biz_101` | Single Flat CSV | 1 | 1 | 56,501 | 56,501 | 0 | PASSED |
| `biz_102` | Small Excel POS (1-4 tables) | 2 | 19 | 86,092 | 86,092 | 0 | PASSED |
| `biz_103` | Small Excel POS (1-4 tables) | 2 | 17 | 45,627 | 18,226 | 27,401 | PASSED |
| `biz_104` | Small Excel POS (1-4 tables) | 2 | 2 | 62,895 | 62,452 | 443 | PASSED |
| `biz_105` | Full Relational ERP (Excel) | 6 | 21 | 141,762 | 140,352 | 1,410 | PASSED |
| `biz_106` | Full Relational ERP (Excel) | 10 | 10 | 289,355 | 209,753 | **79,602** | PASSED |
| `biz_107` | Single Excel Workbook | 1 | 1 | 43,605 | 43,079 | 526 | PASSED |
| `biz_108` | Full Relational ERP (Excel) | 7 | 7 | 113,687 | 100,229 | 13,458 | PASSED |
| `biz_109` | Small Excel POS (1-4 tables) | 2 | 8 | 156,564 | 142,595 | 13,969 | PASSED |
| `biz_110` | Single Flat CSV | 1 | 1 | 29,317 | 28,888 | **429** | PASSED |
| `biz_111` | Relational Multi-CSV | 5 | 5 | 239,499 | 212,535 | 26,964 | PASSED |
| `biz_112` | Small Excel POS (1-4 tables) | 3 | 17 | 113,388 | 113,351 | 37 | PASSED |
| `biz_113` | Single Excel Workbook | 1 | 1 | 32,994 | 32,994 | 0 | PASSED |
| `biz_114` | Single Flat CSV | 1 | 1 | 26,119 | 26,119 | 0 | PASSED |
| `biz_115` | Small Excel POS (1-4 tables) | 4 | 19 | 55,952 | 55,952 | 0 | PASSED |
| `biz_116` | Single Excel Workbook | 1 | 4 | 79,111 | 79,111 | 0 | PASSED |
| `biz_117` | Full Relational ERP (Excel) | 7 | 23 | 66,302 | 65,129 | 1,173 | PASSED |
| `biz_118` | Small Excel POS (1-4 tables) | 4 | 23 | 92,190 | 92,167 | 23 | PASSED |
| `biz_119` | Full Relational ERP (Excel) | 10 | 28 | 172,560 | 158,102 | 14,458 | PASSED |
| `biz_120` | Full Relational ERP (Excel) | 10 | 27 | 240,676 | 220,373 | 20,303 | PASSED |
| `biz_121` | Small Excel POS (1-4 tables) | 2 | 7 | 172,140 | 133,213 | **38,927** | PASSED |
| `biz_122` | Full Relational ERP (Excel) | 9 | 26 | 214,325 | 165,687 | **48,638** | PASSED |
| `biz_123` | SQLite Database | 1 | 17 | 268,911 | 236,290 | **32,621** | PASSED |
| `biz_124` | Hybrid Excel + CSV | 13 | 13 | 305,972 | 281,020 | **24,952** | PASSED |
| `biz_125` | Single Flat CSV | 1 | 1 | 79,052 | 79,052 | 0 | PASSED |
| `biz_126` | Single Excel Workbook | 1 | 1 | 66,428 | 66,428 | 0 | PASSED |
| `biz_127` | Relational Multi-CSV | 5 | 5 | 198,800 | 185,124 | 13,676 | PASSED |
| `biz_128` | Full Relational ERP (Excel) | 8 | 25 | 152,228 | 140,976 | 11,252 | PASSED |
| `biz_129` | Relational Multi-CSV | 5 | 5 | 222,331 | 206,911 | 15,420 | PASSED |
| `biz_130` | Small Excel POS (1-4 tables) | 3 | 3 | 172,593 | 171,999 | 594 | PASSED |

---

## 3. Xác Thực 4 Ca Bệnh Khó Điển Hình

### Ca 1: `biz_110` — Lọc Bỏ Triệt Để 429 Dòng "Cộng ngày"
- **Hiện tượng:** Cứ sau mỗi ngày bán hàng, bảng CSV lại chèn 1 dòng tổng có `Mã bill = NULL` và `Ngày giao dịch = 'Cộng ngày DD/MM/YYYY'`.
- **Kết quả làm sạch:** `DataCleaner.prune_summary_rows` nhận diện chính xác **429 dòng**, số dòng giảm từ `29,317` xuống `28,888`. Doanh thu tính ra không còn bị nhân đôi.

### Ca 2: `biz_112` — Nhận Diện Offset Dòng Header Lệch
- **Hiện tượng:** Tệp `So_chi_tiet_ban_hang_1.xlsx` có dòng 0 là tiêu đề báo cáo, dòng 1 là kỳ báo cáo, dòng 2 là dòng trống, dòng 3 mới là header thực sự (`Ngày`, `Mã đơn hàng`, `Tên hàng hóa`, `Đơn vị tính`, `Số lượng`, `Đơn giá`, `Thành tiền`...).
- **Kết quả làm sạch:** `HeaderDetector` tự động phát hiện `header_offset = 3` trên tất cả các sheet tháng (`T04_2025` đến `T07_2026`) và `header_offset = 0` trên danh mục hàng hóa, hoàn toàn triệt tiêu các cột `__UNNAMED__`.

### Ca 3: `biz_107` — Chuẩn Hóa Ngày Serial Float & Số Kèm Đơn Vị
- **Hiện tượng:** Cột `ngay_ban` bị Excel lưu dưới dạng số thực `45717.0`; cột số lượng có đuôi text như `'1 ly'`, `'2 hộp'`.
- **Kết quả làm sạch:**
  - `ngay_ban` tự động được chuyển đổi sang chuẩn ISO `2025-03-01` kiểu `date`.
  - Số lượng và đơn giá được bóc tách chuẩn thành số thực `1.0`, `2.0` kiểu `numeric`.

### Ca 4: `biz_123` — Ingest Trực Tiếp Database SQLite
- **Hiện tượng:** Toàn bộ dữ liệu nằm trong tệp cơ sở dữ liệu `pos.sqlite` chứa 17 bảng quan hệ.
- **Kết quả làm sạch:** `WorkbookCensus.ingest_sqlite` đọc toàn bộ 17 bảng vào RAM, chuẩn hóa tên cột theo camelCase sang safe identifier và loại bỏ 32,621 dòng rác/NULL.

---

## 4. Kết Luận & Bước Tiếp Theo

Toàn bộ tầng **Data Cleaning & Ingestion** đã được hoàn thiện vững chắc, hoạt động tự động 100% không cần can thiệp thủ công:
- Đã sẵn sàng nạp trực tiếp các `CleanedTable` vào **DuckDB In-Memory Session** (Phase 1 bước tiếp theo: [ADR-001](file:///e:/Competitions/ZaloChallenge/log/decisions/ADR-001_hybrid_canonical_semantic_layer.md) - Tạo lập 5 Canonical Views `v_sales`, `v_order_items`, `v_products`...).
