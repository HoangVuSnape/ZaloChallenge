---
id: "10_data_pipeline_trace_train"
title: "Nhật ký chạy pipeline dữ liệu trên 30 SME train — các trường hợp đã gặp"
category: "experiments"
status: "draft"
last_updated: "2026-11-10"
author: "Claude Code"
model: "Claude Opus 5.5"
role: "Data pipeline tracer"
source_ref: "Chạy src/datamate (commit 5d09c72) trên data/train/train/data/biz_101..biz_130"
tags:
  - data-pipeline
  - ingestion
  - semantic-cube
  - edge-cases
---

# Nhật ký chạy pipeline dữ liệu trên 30 SME train

## 1. Mục tiêu

Ghi lại luồng xử lý dữ liệu hiện có trong `src/datamate/` và các trường hợp thực tế đã gặp khi chạy pipeline đó trên toàn bộ 30 SME của tập train. Tài liệu này là log quan sát, chưa sửa code.

## 2. Bối cảnh và cách chạy

- Code: commit `5d09c72` (nhánh `feature/integrate-datamate-preprocessing`), working tree sạch.
- Dữ liệu local thật nằm ở `data/train/train/data/biz_*`, **không phải** `data/raw/train/` như README/AGENTS mô tả.
- Script trace (dev-only, không commit): gọi `WorkbookCensus.ingest_sme` → `TemporalUnifier.unify_tables(keep_individual=True)` → `TableClassifier.classify_all` → `DuckDBManager.load_tables` (in-memory) → `CubeBuilder.build_all_cubes`. Sau đó đếm số dòng của `cube_sales`, số dòng có `ngay_dat IS NULL` và số dòng có `thanh_tien = 0`.
- Thời gian: 4–15 giây mỗi SME, khoảng 4 phút cho 30 SME.
- `__main__.py` vẫn là stub (`exit 2`). Pipeline dữ liệu chưa được nối vào `predict.sh`.

## 3. Luồng xử lý hiện tại

| Bước | Module | Việc làm |
|---|---|---|
| 1. Quét thư mục | `ingestion/census.py` `scan_folder` | Lấy `.xlsx/.xls/.csv/.sqlite/.db`, bỏ file `~$`. `README.md` của từng biz bị bỏ qua. |
| 2. Đọc file | `census.py` `ingest_csv / ingest_excel / ingest_sqlite` | CSV: dò encoding (utf-8-sig → utf-8 → cp1258 → latin-1) và delimiter `,`/`;`. Excel: mỗi sheet là một bảng (fastexcel). SQLite: mỗi bảng thành `sqlite__<tên>`. |
| 3. Dò header | `ingestion/header_detector.py` | Chấm điểm 5 dòng đầu theo keyword tiếng Việt, phạt dòng tiêu đề dài. Làm sạch tên cột và khử trùng lặp (`_2`, `_3`). |
| 4. Làm sạch | `ingestion/cleaner.py` `clean_table` | (1) bỏ dòng/cột rỗng hoàn toàn → (2) forward-fill ô gộp (chỉ Excel) → (3) lọc dòng tổng → (4) ép kiểu cột. |
| 5. Ép kiểu | `cleaner.py` `cast_column_types` + `ingestion/vn_normalizer.py` | Chuyển ngày về ISO `YYYY-MM-DD` (Excel serial, `1 thg 6 2025`, `dd/mm/yyyy`, `dd/mm` có năm ngữ cảnh). Chuyển số VN về float (`1.500.000`, `1tr440`, `500k`, `(15.000)`, `3 quả`). Ngưỡng 70% cho date/numeric, 50% cho cột số lượng. |
| 6. Gộp sheet theo kỳ | `semantic/temporal_unifier.py` | Nhóm bảng có tag tháng (`T04_2025`, `Thang 02 2025`, `02.2025`). Union nếu Jaccard cột ≥ 0.6, tạo `unified_<prefix>`. Gộp tiếp thành `unified_master_sales` chỉ khi tên chứa `ban_hang/hoa_don/sales/bill/don_hang`. |
| 7. Phân vai bảng | `semantic/table_classifier.py` | Gán role theo tên bảng trước, rồi theo synonym cột: `dim_conversion`, `sales_detail`, `dim_products`, `dim_customers`, `purchases`, `inventory`, `aggregate_report`, `sales_flat`, `sales_header`, `unknown`. |
| 8. Nạp DuckDB | `storage/duckdb_manager.py` | Bỏ dấu tên bảng (NFKD), `CREATE TABLE`, tùy chọn view `v_<bảng>` với tên cột ASCII. |
| 9. Dựng cube | `semantic/cube_builder.py` | `cube_sales` theo thứ tự ưu tiên: **Case A** có `sales_flat` → **Case B** `sales_header` + `sales_detail` → **Case C** chỉ `sales_header` → không có cube. Thêm `cube_products`, `cube_customers` nếu có. Trong mỗi role ưu tiên `unified_*`, sau đó đến bảng nhiều dòng nhất. |

## 4. Các trường hợp đã gặp ở tầng ingestion

| Trường hợp | SME | Kết quả |
|---|---|---|
| Header không ở dòng đầu | offset 1: 105, 117 · offset 2: 103, 106, 121, 122, 124 · offset 3: 112, 118, 130 | Dò đúng (tên cột ra đúng). |
| Ô gộp hóa đơn nhiều dòng | 102, 103, 109, 121, ... (ffill chạy trên mọi sheet Excel có cột mã/ngày/khách) | Forward-fill chạy **trước** khi lọc dòng tổng, đúng thứ tự sau bản sửa audit. |
| Dòng tổng `Tổng ngày dd/mm` | 104 (428), 107 (509), 130 (575 dạng `TỔNG NGÀY`) | Lọc đúng. |
| Dòng tổng `Tổng tháng` | 104 (15), 107 (17, `TỔNG THÁNG n`), 130 (19) | Lọc đúng. Đây chính là 15/17/80 dòng mà [audit cũ](../audit_raw_filtering_false_positives.md) ghi là "dòng hợp lệ bị xóa"; thực ra chúng là dòng tổng tháng. |
| Dòng tổng `Cộng ngày dd/mm/yyyy` trong CSV | 110 (429, cột `Bên mua`) | Lọc đúng. |
| Cột rỗng hoàn toàn | 106, 108, 109, 111, 115–130 (6–28 cột mỗi SME) | Bỏ đi. |
| Số lượng kèm đơn vị (`3 quả`, `1 bao 25kg`) | 102, 107, 115, 116 | Đã có taxonomy đơn vị và fallback `extract_quantity` ([điều tra](../investigation_quantity_parsing_nan.md)). Lần chạy này chưa đo lại số NaN. |
| SQLite chuẩn hóa | 123 (17 bảng) | Nạp đủ, không bị lọc dòng. |
| `README.md` mỗi biz | cả 30 | Không đọc. Luật nghiệp vụ riêng của từng biz chưa vào pipeline. |

## 5. Các trường hợp ở tầng semantic và cube

### 5.1 Tổng quan theo SME

Ký hiệu: ✅ cube trông hợp lý · ⚠️ có cube nhưng sai/thiếu · ❌ không có `cube_sales`.

| SME | Nguồn | Case cube | Dòng `cube_sales` | Vấn đề quan sát |
|---|---|---|---|---|
| 101 | 1 CSV | A | 56 501 | ✅ |
| 102 | 2 xlsx, 18 sheet tháng | A (unified) | 86 029 | ✅ |
| 103 | 2 xlsx, 16 sheet tháng | A (unified) | 45 534 | ✅ |
| 104 | 2 xlsx | A | 62 451 | ✅ |
| 105 | 6 xlsx | A | 1 373 | ⚠️ `SoNhapHang` (nhập hàng) bị xếp `sales_flat` nên cube = sổ nhập. Sổ bán (`Hàng`, `Trị giá`) bị xếp `sales_header`. Hai nhóm unified (`_1`, `_2026`) không gộp với nhau. |
| 106 | 10 xlsx | A + join header | 100 000 | ⚠️ Chỉ lấy `DanhSachHoaDonChiTiet_1` (mất 29 416 dòng của `_2`). ~~100% `ngay_dat` NULL~~ đã sửa (mục 8). |
| 107 | 1 xlsx | A | 43 079 | ✅ |
| 108 | 7 xlsx | A + join header | 78 983 | ✅ ~~100% `ngay_dat` NULL~~ đã sửa (mục 8). |
| 109 | 2 xlsx | A + join header | 83 284 | ✅ ~~100% `ngay_dat` NULL~~ đã sửa (mục 8). |
| 110 | 1 CSV | C | 28 888 | ✅ (danh sách hóa đơn, không có dòng hàng) |
| 111 | 5 CSV | B | 106 585 | ⚠️ `don_hang` (`Tổng bill`, `Mã chứng từ`) bị `unknown`. `thanh_toan` bị chọn làm header nên 100% NULL ngày. `T.Tiền` không map nên 100% `thanh_tien = 0`. |
| 112 | 3 xlsx | A (`unified_master_sales`) | 113 325 | ✅ |
| 113 | 1 xlsx | A | 32 994 | ✅ |
| 114 | 1 CSV | — | — | ❌ Cột `Sluong`, `Sản phẩm`, `Tổng`, `Mã GD` không khớp synonym nên bảng `unknown`. |
| 115 | 4 xlsx | A | 24 877 | ⚠️ `Bảng kê phiếu giao hàng` bị xếp `sales_flat` nên cube = phiếu giao, 100% `thanh_tien = 0`. Bảng bán thật `unified_so_chi_tiet_ban_hang` (28 721) bị bỏ qua. |
| 116 | 1 xlsx, 4 sheet | — | — | ❌ Tên file `Bao_cao_ban_hang` chứa `bao_cao` nên 3 sheet bị `aggregate_report`. Sheet chi tiết là `sales_detail` một mình, không có case nào xử lý. |
| 117 | 7 xlsx, 17 sheet tháng | A (unified) | 33 822 | ⚠️ Cột `Tiền` không map `total_amount` nên 100% `thanh_tien = 0`. |
| 118 | 4 xlsx | A | 41 198 | ⚠️ Giống 115: phiếu giao hàng được chọn, bỏ `unified_so_chi_tiet_ban_hang` (46 001). |
| 119 | 10 xlsx | A + join header | 65 731 | ✅ ~~100% `ngay_dat` NULL~~ đã sửa (mục 8). |
| 120 | 10 xlsx | A + join header | 90 706 | ✅ ~~100% `ngay_dat` NULL~~ đã sửa (mục 8). |
| 121 | 2 xlsx | A | 82 920 | ✅ |
| 122 | 9 xlsx | A (unified `_1`) | 94 478 | ⚠️ Nhóm `unified_donhang_chitiet_2026` (9 185 dòng, T06–T07/2026) không gộp nên bị bỏ khỏi cube. |
| 123 | 1 SQLite | B | 65 195 | ⚠️ 695 dòng `ngay_dat` NULL (chi tiết không khớp header). Cần đối chiếu. |
| 124 | 12 xlsx + 1 CSV | C | 51 238 | ⚠️ `BanHang_PhieuThu` (phiếu thu) thắng `BanHang_HoaDon` vì nhiều dòng hơn. `Số tiền thu` không map nên 100% `thanh_tien = 0`. `ChiTietHoaDon` bị `unknown`. |
| 125 | 1 CSV | — | — | ❌ `Hàng bán`, `SL bán`, `Amount`, `Số phiếu` không khớp synonym nên `unknown`. |
| 126 | 1 xlsx | A | 66 429 | ✅ |
| 127 | 5 CSV | B | 132 182 | ⚠️ 100% `thanh_tien = 0`, 2 513 dòng NULL ngày. |
| 128 | 8 xlsx | A + join header | 99 650 | ✅ ~~100% `ngay_dat` NULL~~ đã sửa (mục 8). |
| 129 | 5 CSV | — | — | ❌ `don_hang` bị `unknown`. Chỉ còn `sales_detail` nên không có case. |
| 130 | 3 xlsx | — | — | ❌ Hai file `So_chi_tiet_ban_hang_1/_2` đều là `sales_detail`, không có case nào cho detail-only. File `_1/_2` cũng không được gộp. |

Tổng sau bản sửa ở mục 8: **15 SME ✅**, **10 SME ⚠️**, **5 SME ❌**. Lần chạy đầu là 10 / 15 / 5.

✅ nghĩa là đúng bảng, có ngày, có tiền. Nó **chưa** tính lỗi nhận diện đơn hủy/trả ở mục 5.2.8, vì lỗi đó ảnh hưởng gần như mọi SME.

### 5.2 Nhóm nguyên nhân

1. ~~**Case A thắng cả khi bảng flat không có ngày** (106, 108, 109, 119, 120, 128). Bảng `DanhSachHoaDonChiTiet` có sản phẩm + số lượng + tiền nên thành `sales_flat`. Builder dừng ở Case A và không join `DanhSachHoaDon` để lấy ngày.~~ Đã sửa ở mục 8.
2. **Synonym cột thiếu** (111, 114, 117, 124, 125, 127, 129): `Sluong`, `SL bán`, `Tổng`, `Tiền`, `T.Tiền`, `Amount`, `Hàng bán`, `Tổng bill`, `Mã GD`, `Số phiếu`, `Mã chứng từ`.
3. **Phân vai theo tên bắt nhầm** (105, 115, 116, 118, 124): phiếu nhập và phiếu giao hàng bị xếp `sales_flat`; `bao_cao` lấy từ **tên file** biến mọi sheet thành `aggregate_report`; phiếu thu bị xếp `sales_header`.
4. **Chọn bảng theo số dòng** trong cùng role (106, 124): dữ liệu bị tách file thì chỉ lấy một mảnh.
5. **Không gộp được dữ liệu tách file** (105, 106, 122, 130): `TemporalUnifier` chỉ nhận tag tháng/năm, không nhận hậu tố `_1/_2`. Bước gộp master chỉ chạy khi tên chứa `ban_hang` có gạch dưới (`sobanhang`, `donhang` không khớp).
6. **Không có case cho `sales_detail` một mình** (116, 129, 130).
7. **Kiểu cột của bảng unified bị ghi là `string`** trong `column_types`, dù dữ liệu bên trong vẫn là số/ngày. Downstream nào dựa vào `column_types` sẽ hiểu sai.
8. ~~**Đơn hủy/trả gần như không bị loại khỏi doanh thu**~~ Đã sửa ở mục 9. Mô tả gốc: `is_valid_revenue` chỉ so khớp **chính xác** với `huỷ`, `huy`, `cancelled`, `tra hang`, `trả hàng`. Dữ liệu thật dùng `Đã hủy`, `hủy đơn`, `Huỷ đơn`, `hủy`, `Đã huỷ`, `trả lại`, `Hoàn trả`, `Đã trả hàng`, `hàng trả về`, `Đổi trả`. Tất cả đều bị tính là doanh thu hợp lệ. Lưu ý `hủy` (dấu trên `u`) khác `huỷ` (dấu trên `y`) ở mức Unicode. Ví dụ biz_106: 1 425 dòng `hủy đơn` + 456 `Đã hủy` + 364 `trả lại` + 119 `Hoàn trả` vẫn được cộng vào doanh thu.

## 6. Rủi ro

- ~~Câu hỏi theo tháng/quý trên 7 SME (106, 108, 109, 111, 119, 120, 128) sẽ ra rỗng hoặc sai vì `ngay_dat` NULL.~~ Còn lại biz_111 (Case B nối nhầm bảng `thanh_toan`).
- ~~Doanh thu của hầu hết SME đang cộng cả đơn hủy/trả (mục 5.2.8).~~ Đã sửa ở mục 9.
- Cột tiền có thể sai nghĩa: biz_110 map `TongTien` (gồm phí giao) thay vì `Tien hang`. Rulebook §1 coi "tiền hàng" là doanh thu (mục 9).
- Câu hỏi doanh thu trên 6 SME (111, 115, 117, 118, 124, 127) sẽ ra 0.
- 105, 115, 118 cho kết quả **trông hợp lệ nhưng sai bảng**. Đây là nguy hiểm nhất vì không bị abstain.
- Chưa đo lại public test. Tên file/cột ở đó có thể khác train.

## 7. Checklist tiếp theo

- [x] Case A: nếu bảng flat không có `order_date` mà có `sales_header` cùng `order_id` thì join header (mục 8).
- [x] Nhận diện đơn hủy/trả theo chuẩn hóa, xét theo cả đơn (mục 9).
- [ ] Ưu tiên cột "tiền hàng" (trước giảm giá đơn, không phí giao) hơn "tổng tiền" khi map `total_amount` (mục 9).
- [ ] Map được cột trạng thái cho 111, 115, 117, 118, 123, 124, 127 (hiện mặc định `hoàn thành`, nên 0 đơn hủy).
- [ ] Thêm Case D cho `sales_detail` một mình.
- [ ] Mở rộng synonym cho các tên cột ở mục 5.2.2.
- [ ] Phân vai theo tên **sheet/bảng**, không theo tên file. Thêm role cho phiếu giao hàng / phiếu thu / phiếu nhập.
- [ ] Gộp bảng tách file `_1/_2` và nhóm `unified_*` cùng schema.
- [ ] Thêm invariant: `cube_sales` có tỉ lệ `ngay_dat` NULL hoặc `thanh_tien = 0` > 50% thì fail.
- [ ] Sửa đường dẫn dữ liệu trong README/AGENTS (`data/train/train/` thay vì `data/raw/train/`) hoặc di chuyển data.

## 8. Bản sửa: Case A lấy ngày từ bảng đơn hàng (2026-11-10)

**Thay đổi.** Sửa `src/datamate/semantic/cube_builder.py`. Khi bảng `sales_flat` được chọn có `order_id` nhưng không có `order_date`, `_find_header_for_flat` duyệt các bảng `sales_header` có cả `order_id` và `order_date`:
- Đo tỉ lệ mã đơn của bảng flat tìm thấy trong header (so sánh `TRIM(CAST(... AS VARCHAR))`).
- Bỏ các header phủ dưới 50% (`MIN_HEADER_KEY_COVERAGE`).
- Xếp hạng theo: độ phủ → số thuộc tính hóa đơn (khách, trạng thái, tổng tiền, giờ) → số dòng → tên, để kết quả không phụ thuộc thứ tự dict.

`cube_sales` sau đó `LEFT JOIN` header đã khử trùng lặp (`QUALIFY ROW_NUMBER() OVER (PARTITION BY mã đơn ORDER BY ngày) = 1`), nên số dòng hàng không bị nhân lên. Ngày, giờ, khách, trạng thái, phương thức thanh toán lấy từ header khi bảng flat không có. Bảng flat đã có ngày thì không đổi gì.

**Test.** `tests/test_cube_header_join.py` dùng dữ liệu tổng hợp, có 3 ca:
- Join đúng header, bỏ qua sổ quỹ có ít thuộc tính hơn, header trùng mã không nhân dòng.
- Header phủ dưới 50% thì không join.
- Bảng flat tự có ngày thì giữ ngày của nó.

Toàn bộ 91 test qua. basedpyright: 0 lỗi trên file đã sửa.

**Kết quả trên train:**

| SME | Header được join | Độ phủ | Dòng cube (trước = sau) | Ngày NULL | Khoảng ngày | Số tháng |
|---|---|---|---|---|---|---|
| 106 | `danhsachhoadon__sheet1` | 1.00 | 100 000 | 100 000 → 0 | 2025-02-01 … 2026-05-14 | 16 |
| 108 | `danhsachhoadon__sheet1` | 1.00 | 78 983 | 78 983 → 0 | 2025-01-01 … 2026-05-29 | 17 |
| 109 | `dulieubanhang__danhsachhoadon` | 1.00 | 83 284 | 83 284 → 0 | 2025-01-01 … 2026-08-05 | 20 |
| 119 | `unified_danhsachhoadon` | 1.00 | 65 731 | 65 731 → 0 | 2025-01-01 … 2026-07-13 | 19 |
| 120 | `unified_danhsachhoadon` | 1.00 | 90 706 | 90 706 → 0 | 2025-01-01 … 2026-06-12 | 18 |
| 128 | `unified_danhsachhoadon` | 1.00 | 99 650 | 99 650 → 0 | 2025-04-01 … 2026-09-07 | 18 |

SME đối chứng 101, 107, 111, 123 không đổi. Chưa đối chiếu con số doanh thu với `answers.jsonl`.

## 9. Bản sửa: trạng thái đơn theo rulebook (2026-11-10)

**Luật (rulebook train, bản chính thức):**
- §8: mỗi đơn có đúng một trong bốn trạng thái: hoàn thành, huỷ, trả hàng, đang giao.
- §1: doanh thu bỏ đơn huỷ và đơn trả hàng. Trả một phần cũng bỏ **cả đơn**. Đơn đang giao vẫn tính.

Doc [05](../02_data_normalization/05_advanced_data_integrity_and_edge_cases.md) §2.4 đề xuất ghi âm đơn trả. Đề xuất đó **trái rulebook**; rulebook thắng.

**Thay đổi:**
- `cube_config.py` có thêm `ORDER_STATUS_PATTERNS` (regex RE2 trên chuỗi đã gập: NFC, chữ thường, bỏ dấu, `đ` → `d`) và `ORDER_STATUS_EXCLUDED_FROM_REVENUE`.
- `cube_builder.py` không còn ba khối so khớp chính xác ở Case A/B/C. Thay vào đó, một lớp bọc chung `_order_status_view_sql` thêm vào `cube_sales` các cột:
  - `trang_thai_chuan`: trạng thái của từng dòng.
  - `trang_thai_don`: trạng thái của cả đơn, ưu tiên huỷ > trả hàng > đang giao > hoàn thành trên mọi dòng cùng mã đơn.
  - `is_valid_revenue` và `doanh_thu_chuan`: tính theo `trang_thai_don`.
- Cột `trang_thai` gốc được giữ nguyên.

**Bảng ánh xạ** (40 giá trị thật trên train):

| Trạng thái chuẩn | Giá trị gặp |
|---|---|
| huy | Đã hủy, hủy, Huỷ đơn, hủy đơn, Đã huỷ, Đã hủy đơn, khách hủy, cancel, cancelled, **Không giao được** |
| tra_hang | trả hàng, Đã trả hàng, Trả hàng, trả lại, Hoàn trả, hàng trả về, Đổi trả, Đã hoàn hàng, returned |
| dang_giao | Đang giao hàng, Đang giao, Đang vận chuyển, Đang xử lý, Đang giao dịch, đang gửi, Chờ giao, shipping |
| hoan_thanh | Hoàn thành, Đã hoàn thành, xong, đã xong, ok, đã lấy, Đã giao, Thành công, completed, NULL |

`Không giao được` là **huỷ**. Bằng chứng từ đáp án train:
- biz_116 và biz_118 dùng chữ này thay cho "hủy" ở các tháng sau.
- Tỉ lệ huỷ biz_118 tháng 3/2026 = 1.81% và biz_116 tháng 6/2026 = 2.08% chỉ khớp khi tính nó là huỷ.
- Doanh thu biz_107 tháng 3/2025, quý 3/2025 và quý 1/2026 khớp chính xác khi loại nó.

**Đối chiếu với đáp án train** (chỉ dùng để kiểm chứng, không fit tham số):

| Kiểm tra | Kết quả |
|---|---|
| Số đơn huỷ: biz_102 T2/25, biz_104 T12/25 + T2/26, biz_108 T2/25, biz_109 T7/26, biz_128 T3/26 | 6/6 khớp |
| Số đơn biz_110 Q2/2026, Q4/2025 | 2/2 khớp |
| Doanh thu biz_107 T3/25, Q3/25, Q1/26 | 3/3 khớp |
| Doanh thu biz_110 T5/2025 | 151 634 000 ≠ 148 634 000. Lệch vì map `TongTien`; dùng `Tien hang` thì khớp chính xác (việc riêng, checklist mục 7). |

**Test:**
- Thêm `tests/test_order_status.py` (5 test): mọi cách viết, NFD, đơn trả một phần, đơn đang giao, dòng không có mã đơn.
- `test_semantic_cube.test_03` (biz_110 ngày 2025-05-01) tách thành hai số: 5 786 000 là tổng mọi bill (khớp dòng "Cộng ngày" của shop), còn doanh thu theo rulebook là 5 741 000 (bỏ một bill "Hoàn trả" 45 000).
- Toàn bộ 96 test qua. basedpyright: 0 lỗi.

**Còn thiếu:** 111, 115, 117, 118, 123, 124, 127 chưa map được cột trạng thái (`Xử lý`, `Tình trạng`, `Ghi chú TT`, hoặc chọn nhầm bảng), nên vẫn 0 đơn huỷ.

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Claude Code (Claude Opus 5.5)** vào ngày 2026-11-10, từ kết quả chạy pipeline thật trên 30 SME train.
