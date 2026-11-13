---
id: "11_all_sme_pipeline_audit"
title: "Audit pipeline dữ liệu trên từng SME của train và public test"
category: "experiments"
status: "draft"
last_updated: "2026-11-10"
author: "Claude Code"
model: "Claude Opus 5.5"
role: "Data pipeline auditor"
source_ref: "scripts/experiments/business_data/audit_all_smes.py trên 30 SME train + 14 SME public test"
tags:
  - audit
  - data-pipeline
  - generalization
  - readme
---

# Audit pipeline dữ liệu trên từng SME của train và public test

## 1. Mục tiêu

Kiểm tra pipeline dữ liệu (`src/datamate/ingestion` → `semantic` → `cube_sales`) trên **mọi** doanh nghiệp của cả hai split, thay vì vài biz được chọn sẵn. Từ đó rút ra các lỗi có hệ thống và hướng làm tổng quát.

## 2. Test hiện có phủ được gì

| Nhóm test | SME chạm tới |
|---|---|
| `test_semantic_cube`, `test_duckdb_execution`, `test_e2e_requirements`, `test_adversarial_m2`, `test_data_quality_suite`, `test_cleaning_invariants` | 103, 105, 107, 110, 112, 123 |
| `test_cube_header_join`, `test_order_status`, `test_advanced_integrity_suite` | dữ liệu tự tạo |
| public test | **không có** |

Test chỉ chạm **6/30 SME train** và **0/14 SME public**. public_test là 14 doanh nghiệp mới (`dev_001`…`dev_014`), không trùng train. Private test chắc chắn cũng là doanh nghiệp mới. Một bản sửa chỉ đúng với các biz trong test là không đủ.

## 3. Cách audit

Script `python -m scripts.experiments.business_data.audit_all_smes --split <train|public_test>` ghi kết quả vào `data/derived/pipeline_audit/<run>/`. Với mỗi SME:

1. **Kiểm kê**: file, số bảng, vai trò bảng, bảng `unknown`.
2. **Chọn cube**: case A / A+header / B / C / none, cùng bảng nào được dùng.
3. **Bất biến chung** (không cần đáp án, chạy được cả public):

   | Cờ | Điều kiện |
   |---|---|
   | `NO_CUBE_SALES` | không dựng được `cube_sales` |
   | `DATE_NULL>5%` | hơn 5% dòng không có ngày |
   | `AMOUNT_ZERO>50%` | hơn 50% dòng có tiền = 0 |
   | `STATUS_NOT_MAPPED` | không map được cột trạng thái |
   | `STATUS_TEXT_UNRECOGNISED` | có trạng thái lạ bị rơi vào "hoàn thành" |
   | `ROWS_LOST` | cube có ít hơn 95% số dòng của các bảng cùng vai trò |

4. **Đối chiếu đáp án theo mẫu câu** (chỉ train): nhận các câu đơn giản (doanh thu tháng/quý, số đơn, số đơn huỷ, tỉ lệ huỷ), tính lại từ `cube_sales` rồi so với `answers.jsonl`. Các câu ghép (bình quân, % thay đổi, theo kênh, theo sản phẩm, "bao nhiêu ngày đạt…") được loại khỏi mẫu. Đây là thước đo cho tầng dữ liệu, không phải solver, và không dùng đáp án để fit tham số.

## 4. Kết quả train (sau các bản sửa ngày, trạng thái, dòng trùng)

**Tổng: 166/278 câu mẫu khớp đáp án.** Theo loại câu: doanh thu 70/119, tỉ lệ huỷ 54/87, số đơn huỷ 38/62, số đơn 4/10.

| Nhóm | SME | Câu mẫu khớp | Nguyên nhân chính |
|---|---|---|---|
| Khớp 100% | 103, 104, 107, 109, 112, 119, 120, 121, 126, 128 | 8/8, 19/19, 7/7, 4/4, 4/4, 14/14, 13/13, 15/15, 7/7, 15/15 | — |
| Gần đủ | 102 (25/26), 106 (4/5), 108 (16/17), 122 (13/14) | | còn sót câu ghép (102, 108); tỉ lệ huỷ của 106 thiếu file `_2`; 122 thiếu nhóm unified 2026 |
| Cao hơn 1–5% | 101, 113, 110, 123 | 0/7, 0/3, 2/5, 0/6 | 101, 113, 123: **không map được cột trạng thái** (`Kết quả`, `Ghi chú TT`, SQLite) nên đơn huỷ/trả vẫn tính. 110: map `TongTien` thay vì `Tien hang` |
| Ra 0 | 105, 111, 115, 117, 118, 124, 127 | 0 | chọn nhầm bảng (sổ nhập, phiếu giao, phiếu thu, `thanh_toan`), thiếu cột tiền hoặc thiếu trạng thái |
| Không có cube | 114, 116, 125, 129, 130 | — | cột lạ, `bao_cao` lấy từ tên file, chỉ có `sales_detail` |

**Bản sửa trong lần audit này: dòng trùng (rulebook §8).** Hai dòng của cùng một đơn giống nhau ở mọi ô là lỗi xuất file và chỉ tính một lần. Bảng không ghi theo đơn thì giữ cả hai dòng.

`CubeBuilder._line_source` giờ đọc bảng có mã đơn qua `SELECT DISTINCT *`. Ví dụ: biz_119 tháng 6/2025 từ 146 114 200 về 141 335 800, đúng đáp án. Số câu mẫu khớp tăng 153 → 166 (biz_119: 8 → 14/14, biz_128: 10 → 15/15).

## 5. Kết quả public test (14 SME mới, chỉ có bất biến)

| SME | Loại hình (theo README) | Case | Cờ |
|---|---|---|---|
| dev_001 | sổ chi tiết bán hàng (1 file) | none | `NO_CUBE_SALES`: bảng tên `So_chi_tiet_ban_hang` thành `sales_detail` một mình |
| dev_002 | POS nhiều sheet | A | `STATUS_TEXT_UNRECOGNISED`: **dòng tiêu đề lặp lại trong dữ liệu** (giá trị = "Trạng thái đơn hàng") |
| dev_003 | tổng hợp xlsx + csv | A | `ROWS_LOST(56061/102204)` |
| dev_004 | nhiều file | A (sổ giao hàng) | chọn nhầm bảng, tiền = 0, không có trạng thái |
| dev_005 | POS nhiều sheet | A | ok |
| dev_006 | SQLite | B (`thanh_toan` làm header) | không có trạng thái, mất 50% dòng |
| dev_007 | 3 CSV | none | chi tiết hoá đơn bị xếp `sales_detail` |
| dev_008 | file tách `_1/_2` | A | mất 36% dòng, không có trạng thái |
| dev_009 | 1 CSV | C | ok |
| dev_010 | 5 CSV | B | ngày NULL, tiền = 0, không có trạng thái |
| dev_011 | **shop điện thoại tự ghi Excel** | none | 2/2 bảng `unknown` |
| dev_012 | **gara sửa xe tự ghi**, mỗi tháng một sheet | none | 15/15 bảng `unknown` |
| dev_013 | sổ bán theo năm | A | tiền = 0, không có trạng thái, mất 44% dòng |
| dev_014 | **shop điện thoại**: sổ bán, thu máy cũ, nợ, góp, bảo hành | none | 20/20 bảng `unknown` |

Chỉ **2/14** SME public không có cờ. Ngành mới (điện thoại, gara, mẹ & bé, quán ăn) không khớp từ điển cột nào cả.

## 6. Phân loại lỗi có hệ thống

1. **Nhận vai trò bảng bằng tên bảng/tên file**: `chi_tiet`, `bao_cao`, `kho` khớp nhầm, chọn nhầm sổ nhập / phiếu giao / phiếu thu.
2. **Map cột bằng từ điển tên cột**: không bắt được `Kết quả`, `Ghi chú TT`, `Xử lý`, `Tiền`, `T.Tiền`, `Sluong`, `Amount`…, và không phân biệt được *tiền hàng* với *tổng tiền đơn*.
3. **Trạng thái đơn chỉ lấy từ một cột.** README cho thấy ít nhất năm cách ghi:
   - cột trạng thái;
   - cột ghi chú ("đơn huỷ hoặc đang giao được ghi ở đây, không có cột trạng thái riêng");
   - dòng số lượng âm cùng mã đơn;
   - cột "Số lượng trả > 0";
   - sổ/bảng trả hàng riêng.
4. **Dữ liệu tách nhiều file hoặc sheet** (`_1/_2`, theo năm, theo tháng) không gộp hết.
5. **Dòng không phải hàng** trong bảng dòng hàng (voucher, dùng điểm, phí ship, phí phục vụ) chưa được nhận diện.
6. **Dòng tiêu đề lặp lại giữa dữ liệu** (dev_002) chưa bị lọc.
7. **Chỉ có một khuôn cube bán hàng.** Nợ, kho, nhập hàng, giao hàng, bảo hành, trả góp chưa có.

## 7. Phát hiện quan trọng cho hướng tổng quát: README của từng SME

- **44/44 SME** (train + public) có `README.md` trong thư mục dữ liệu, tức nằm trong `/data` lúc chạy.
- Định dạng đều đặn:
  - mục `## Cột trong \`<file>\`` với từng dòng `- **<cột>**: <ý nghĩa>`;
  - mục `## Quy ước` gồm ngày cuối dữ liệu, quy đổi đơn vị, cách ghi trả hàng / huỷ, dòng không phải hàng, cách tách file.
- Tên cột trong README khớp tên cột pipeline đọc ra **817/826 (99%)**.
- Phần "ý nghĩa" dùng bộ từ vựng nhỏ và lặp lại: 191 cụm khác nhau, top 30 phủ phần lớn. Ví dụ: "mã đơn" 65 lần, "trạng thái đơn" 39, "thành tiền sau giảm" 37, "tổng tiền đơn" 7, "tổng tiền hàng của đơn… trước giảm giá của đơn" 7.

Kết luận: **README là nguồn ngữ nghĩa cột chính xác nhất và tổng quát nhất**, còn tốt hơn từ điển tên cột. Nó phân biệt được đúng những chỗ đang sai: tiền hàng hay tổng tiền, cột nào là trạng thái, trả hàng ghi thế nào.

Danh sách cụm mô tả đầy đủ được sinh lại bằng script; bản gần nhất nằm ở `data/derived/readme_vocab/vocab.tsv`.

## 8. Hướng làm tổng quát

Chi tiết thiết kế ở [07_semantic_metadata_yaml_design.md](../01_architecture/cube_specs/07_semantic_metadata_yaml_design.md). Tóm tắt:

1. **Discovery theo bằng chứng, không theo tên biz.** Mỗi cột có các nguồn bằng chứng theo thứ tự tin cậy: README → tên cột → hồ sơ giá trị (kiểu, tỉ lệ khớp ngày/số, tập giá trị trạng thái). Mỗi binding ghi lại nguồn và độ tin cậy.
2. **Vai trò bảng suy ra từ các khái niệm cột nó chứa** (grain: dòng hàng / đơn / thanh toán / nhập / tồn…), không suy ra từ tên file.
3. **Trạng thái đơn là "bằng chứng nhiều nguồn"**: cột trạng thái, ghi chú, số lượng âm, cột số lượng trả, bảng trả hàng. Tất cả gộp về 4 trạng thái của rulebook ở mức đơn.
4. **Metric khai báo một lần** (global), có `requires`, và có availability tính theo SME.
5. **Audit này thành regression gate**: mọi thay đổi phải chạy lại trên 44 SME. Chỉ số theo dõi:
   - train: số câu mẫu khớp;
   - public: số cờ.

## 9. Checklist

- [x] Script audit cho mọi SME của hai split.
- [x] Bỏ dòng trùng trong cùng đơn (rulebook §8).
- [x] Parser README + vocabulary gán khái niệm cho cột (97,3%). Xem thiết kế 07 §10.1.
- [x] Discovery: dùng các khái niệm đó để sinh binding (`semantic/binding.py`), xem §10.
- [ ] Lọc dòng tiêu đề lặp lại trong dữ liệu.
- [x] Trạng thái đơn đa nguồn: cột trạng thái, ghi chú, số lượng âm, số lượng trả, bảng trả hàng.
- [x] Gộp file/sheet tách theo hậu tố hoặc năm, theo schema chứ không theo tên.
- [x] Unittest dựng gold trên mọi SME có sẵn (`tests/test_gold_binding.py::TestLocalSmes`).

## 10. Engine gold (silver → binding → `gold_order`, `gold_order_line`)

Chạy:
```
uv run python -m scripts.experiments.business_data.audit_all_smes --split train
```
Mỗi SME ghi binding JSON vào `data/derived/pipeline_audit/<run>/bindings/`. Binding gồm: nguồn nào, cột nào → khái niệm nào, bằng chứng (README hay header), các cột bị loại kèm lý do.

| Engine | Câu mẫu train đúng | SME public có bảng đơn |
|---|---|---|
| `cube_builder` + `TableClassifier` (cũ) | 166/278 | 8/14 có `cube_sales` |
| gold v1 | 232/249 | — |
| gold v4 | 336/344 | 13/14 có `gold_order` |
| **gold v5** | **340/340** (revenue 143/143, cancel_rate 101/101, cancel_count 81/81, order_count 15/15) | 13/14 có `gold_order` |
| gold v5, đọc qua `cube_sales` dựng trên gold (ADR 0003 bước 1) | 340/340, cùng câu với gold | 13/14 có `cube_sales` |
| gold-t03: ép kiểu theo khái niệm qua parser VN, gold materialize (ticket gold-cleaning 03) | 340/340 qua gold và `cube_sales` | 13/14 có `gold_order`; binding giống hệt bản trước |
| gold-t04: quy ước file trong gold (header lặp, dòng tổng ở cả cột mã đơn, nhóm dòng theo mã + ngày đơn), tắt ffill của silver (ticket 04) | 340/340; giữ nguyên khi tắt cả lọc dòng tổng của silver | dev_004: 32 774 → 14 681 đơn (đúng số mã ORD000001…ORD014681; ffill silver bỏ sót cột `Ma don` không dấu); dev_002, dev_010: bớt 1 đơn ảo (header lặp, dòng `tổng dd/mm`) |
| gold-t06: silver không mất thông tin (mọi ô VARCHAR nguyên văn, không ép kiểu/ffill/lọc dòng tổng; provenance `_file/_sheet/_row_no/_sheet_year`; gold áp `_sheet_year` cho ngày không ghi năm; ticket gold-cleaning 06) | 340/340 qua gold và `cube_sales`, mọi số đếm từng SME giống hệt gold-t04 | 13/14 có `gold_order`; không thêm cờ; dev_014 10 415 → 10 432 đơn vì mã đơn (thực chất cột tiền, gán sai) giờ giữ nguyên văn thay vì `120000.0` nên `19370k` và `19370000.0` không còn gộp thành một |
| gold-t07: `row_as_order` (nguồn có ngày và tiền nhưng không có mã đơn: mỗi dòng là một đơn, mã tổng hợp từ provenance, cột `order_id_synthetic`; ticket gold-cleaning 07) | 340/340 qua gold và `cube_sales`, số đếm từng SME giống hệt gold-t06 | 14/14 có `gold_order`: dev_012 có 6 078 đơn (6 078 dòng sổ sửa xe, không dòng nào bị gộp), nhưng chưa có dòng hàng nên vẫn cờ `NO_GOLD_LINES`, `AMOUNT_NULL>5%` (tiền nằm ở `order_total_payable`, chưa ở `line_amount`) và `STATUS_ALL_COMPLETED`; cờ `NO_GOLD_ORDER` biến mất |
| gold-t08: `gold_product`, `gold_customer` (danh mục / danh sách khách của shop, không có thì suy từ bán hàng) và view `cube_products`, `cube_customers`; grain `product`/`customer` nhận `[mã, entity_name]` (ticket gold-cleaning 08) | 340/340, số đếm từng SME giống gold-t07; `gold_product` 29/30 SME, `gold_customer` 25/30 | không cờ mới; `gold_product` 12/14 (thiếu dev_009, dev_012), `gold_customer` 13/14 (thiếu dev_012) |
| gate-t10: invariant gate kiểm thêm header đơn (I6) và bảng trả hàng (I7) (ticket gold-cleaning 10) | 17 SME có header đơn được đối chiếu; biz_123 có 273 đơn trả, đều `tra_hang` | dev_010: oracle tự đếm 511 dòng `tổng dd/mm`, gold khớp 25 191 đơn; dev_012 (không mã) 6 078 đơn khớp 6 078 dòng có ngày; dev_006 có 352 đơn trả, đều `tra_hang`; baseline vẫn rỗng |

Từ ADR 0003 bước 2, engine cũ (`cube_builder` + `TableClassifier`) đã bị xoá; script chỉ còn engine gold và luôn chấm cả hai đường (gold và `cube_sales`). Cờ `--engine` không còn.

Mẫu số khác nhau vì engine cũ không dựng được cube cho nhiều SME nên các câu đó không được chấm. Tính trên số câu đúng: 166 → 336.

### Các bản sửa tổng quát từ v1 đến v4

Mỗi bản sửa là một quy tắc chung, không gắn với SME nào:

| Vấn đề | Quy tắc |
|---|---|
| `TIMESTAMP + TIME` lỗi trên DuckDB | Ghép ngày với giờ bằng `DATE + TIME` |
| Header chỉ có "thời điểm tạo", không có cột ngày | Grain `order` nhận cả `order_datetime` |
| File tách `_1`, `_2`, `_2026` | Gộp khi cùng bộ cột và cùng tên sau khi bỏ số phần hoặc năm |
| Tên cột SQLite viết CamelCase (`MaHoaDon`) | Tách CamelCase trước khi so header |
| Tên cột có chú thích (`Thành tiền (đ)`) | Bỏ phần trong ngoặc khi so header; thêm biến thể header phổ biến |
| Silver đọc `"D1"` thành 1 | `parse_vn_number` chỉ bỏ ký hiệu tiền ở hai đầu chuỗi |
| Silver đọc `"3,035tr"` thành 3.035.000.000 | Có đơn vị tr/k/tỷ thì dấu phẩy là dấu thập phân |
| Dòng tổng của sheet mang mã đơn ffill của dòng trên | Dòng không có hàng và không có số lượng thì không phải dòng hàng |
| Dòng `Cộng` cuối mỗi sheet tháng (tên hàng = "Cộng", không có số lượng): doanh thu gấp ~2 lần (v5) | Convention `total_row` trong `vocabulary.yaml`: dòng không có số lượng mà tên hàng là nhãn tổng thì bị bỏ |

v4 còn 8 câu sai, tất cả đã được giải thích:
- **4 câu doanh thu của biz_105**: lỗi dòng `Cộng` ở bảng trên. Sau khi sửa, cả 4 tháng khớp chính xác.
- **4 câu do mẫu kiểm tra bắt nhầm** ("bình quaan mỗi đơn", "có mấy đơn có dthu từ 560.000 trowr leen", "dthu các đơn trả bằng tiền tươi"). Tính đúng câu hỏi thật trên gold thì ra đúng đáp án:
  - biz_102: 178.911;
  - biz_108: 166.209;
  - biz_117: 342 đơn;
  - biz_129: tổng đơn `cash` = 204.504.500.

  Bộ lọc mẫu trong script đã được sửa để không chấm nhầm các câu này.

### Thời gian dựng gold (ticket gold-cleaning 09)

Đo bằng `scripts/experiments/business_data/time_gold_build.py train public_test` (số liệu ở `data/derived/gold_timing/`). Mỗi SME chạy một lần, mỗi SME một kết nối DuckDB mới, đúng các bước sẽ chạy lúc suy luận: ingestion → `load_silver` → `bind_sme` → `build_gold` (gồm `gold_product`, `gold_customer`) → các cube. Máy dev Windows, chạy tuần tự.

| Split | SME | Tổng | Trung bình / SME | Lâu nhất |
|---|---|---|---|---|
| train | 30 | 482 s | 16,1 s | biz_130 35,9 s (bind 15,7 s, gold 17,4 s); biz_106 (289 nghìn dòng silver) 32,4 s |
| public | 14 | 218 s | 15,5 s | dev_008 54,9 s (bind 25,8 s, gold 23,1 s); dev_003 (168 nghìn dòng) 33,6 s |

- Ingestion chỉ chiếm 0,05–5,6 s và `load_silver` dưới 0,3 s. Gần như toàn bộ thời gian nằm ở **bind** (kiểm giá trị từng cột) và **gold** (ép kiểu). Cả hai gọi parser VN qua UDF Python (`vn_number`, `vn_date`) cho từng ô, nên DuckDB không chạy song song được phần này.
- So với ngân sách 6 giờ cho khoảng 500 câu: với cỡ dữ liệu như public (14 SME), phần chuẩn bị mất khoảng 4 phút, tức khoảng 1% ngân sách. Nếu split private có 30–50 SME cỡ này thì mất 8–15 phút. Mức này hợp lý, nên chưa mở ticket tối ưu.
- Nếu cần nhanh hơn (chủ yếu để bộ test và audit chạy nhanh hơn, hiện khoảng 35 phút): chỉ gọi UDF cho chuỗi mà `TRY_CAST` không đọc được; dùng chung một bảng giá trị riêng biệt (`DISTINCT`) cho mỗi cột trước khi parse; và cache gold theo SME trong một lần chạy `predict.sh`.

### Audit độ phủ binding (ticket gold-cleaning 11)

- `binding_coverage_audit.py`: 7 shop train thiếu `gold_payment` (biz_106/124/109/123: 19-22 câu công nợ mỗi shop), 6 thiếu `gold_purchase_line`, 10 thiếu `gold_stock_balance`. Không thấy gắn nhầm cột tiền; đồng nhất thức payable chỉ lệch khi shop không có cột giảm giá/ship (biz_127/128/129). Train 340/340, public không thêm cờ. Báo cáo ở `data/derived/binding_coverage/`.

### Còn lại

- **Public:**
  - `dev_012` (garage) đã có `gold_order` nhờ `row_as_order` (ticket 07); chỉ có tiền cả phiếu, không có dòng hàng nên `cube_sales` chưa tính được doanh thu từ đó.
  - `dev_009` chỉ có danh sách hoá đơn, không có chi tiết.
  - `dev_014` lấy sổ nợ làm header đơn (phủ 100% mã đơn). Cần xem lại thứ tự ưu tiên của grain.

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Claude Code (Claude Opus 5.5)** vào ngày 2026-11-10.
