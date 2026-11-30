---
id: "08_gold_layer_spec"
title: "Spec lớp gold: bộ bảng nghiệp vụ cố định cho mọi SME"
category: "architecture"
status: "draft"
last_updated: "2026-11-11"
author: "Claude Code"
model: "Claude Opus 5.5"
role: "Architect"
source_ref: "rulebook train §1–§9; 44 README train + public; 3.000 câu train; cube_specs/07"
tags:
  - gold-layer
  - semantic-layer
  - yaml
  - availability
---

# Spec lớp gold: bộ bảng nghiệp vụ cố định cho mọi SME

## 1. Vì sao cần gold

`cube_sales` hiện chỉ phủ mảng bán hàng. Phân loại 3.000 câu train theo chủ đề chính:

| Mảng | Số câu | Bảng gold cần |
|---|---:|---|
| Doanh thu, xếp hạng, huỷ/trả, khách, ca, giá bán, số đơn | ~1.900 | `gold_order`, `gold_order_line`, `gold_product`, `gold_customer` |
| Tồn kho, hàng ế, hết hàng | 125 | `gold_stock_balance`, `gold_unit_conversion` |
| Công nợ | 116 | `gold_payment` (+ cột nợ của `gold_order`) |
| Nhập hàng | 113 | `gold_purchase_line` |
| Hạn dùng, lô, thuốc kê đơn, hoạt chất | 94 | `gold_purchase_line` (lô), `gold_sale_lot`, `gold_product` |
| Lãi gộp, lãi ròng, giá vốn | 39 | `gold_order_line.cost_per_sale_unit`, `gold_expense` |
| Thanh toán, nhân viên, đợt giao | ~50 | `gold_order`, `gold_delivery` |

Mỗi SME ghi dữ liệu một kiểu. Muốn phần sau (dịch SQL, LLM, abstain) không phụ thuộc vào SME, cần một **hợp đồng** chung: cùng tên bảng, tên cột, kiểu dữ liệu cho mọi SME. Đó là lớp gold.

## 2. Các lớp dữ liệu

| Lớp | Là gì | Ở đâu |
|---|---|---|
| Bronze | File gốc trong `/data`, chỉ đọc | csv / xlsx / sqlite |
| Silver | Mỗi sheet/bảng nguồn một bảng DuckDB, chỉ khôi phục cấu trúc: header đúng dòng, bỏ dòng/cột trống hoàn toàn, gộp file tách cùng schema. **Mọi ô giữ nguyên văn (VARCHAR), giữ tên cột gốc và provenance** `_file`, `_sheet`, `_row_no`, `_sheet_year`. Không ép kiểu, không ffill, không bỏ dòng tổng ([ADR 0003](../../adr/0003_silver_lossless_gold_interprets.md)). | `ingestion/census.py`, `ingestion/cleaner.py` |
| **Gold** | 12 bảng cố định, khai báo trong `resources/semantic/gold.yaml`, dựng từ silver qua binding của từng SME | `semantic/gold.py` (spec); builder là bước tiếp theo |
| Metrics | Chỉ số tính lúc hỏi trên gold | `resources/semantic/metrics.yaml` |

**Ranh giới quan trọng:** gold chỉ áp **rulebook §8** ("Cách ghi trong file"):
- 4 trạng thái đơn;
- 2 dòng giống hệt nhau của cùng một đơn chỉ tính một lần;
- ô trống ở nhóm dòng lấy theo dòng đầu nhóm;
- ngày không ghi năm lấy năm của sheet.

Thứ tự cố định khi gold đọc một bảng silver (ADR 0003):
1. loại dòng không phải dữ liệu theo `vocabulary.yaml` → `conventions`: header lặp (`repeated_header_share`: ≥ 50% và ≥ 2 ô có giá trị bằng tên cột của chính nó, áp cho mọi nguồn silver) và dòng tổng (`total_row`: nhãn tổng ở cột mã đơn hoặc cột hàng, không có số lượng);
2. nhóm dòng (§8): trong nguồn có mã đơn, dòng có hàng nhưng trống cả mã đơn và ngày đơn thuộc đơn của dòng đầu nhóm trong cùng sheet; các ô cấp order còn trống lấy giá trị dòng đó. Sau bước này mới bỏ dòng không có hàng;
3. ngày không ghi năm lấy `_sheet_year`;
4. ép kiểu theo khái niệm (định danh giữ VARCHAR; tiền/số lượng/ngày qua một parser VN duy nhất);
5. khử trùng §8;
6. suy trạng thái đơn.

Loại dòng tổng **trước** ffill, nếu không dòng tổng sẽ mang mã đơn của dòng trên.

Các luật §1–§7 (đơn nào tính doanh thu, nợ, khách, kỳ…) ở lại `metrics.yaml`. Rulebook private có đổi luật nghiệp vụ thì gold vẫn dựng như cũ; chỉ phần metrics và `check_rules` phản ứng.

## 3. Định dạng `gold.yaml`

```yaml
tables:
  gold_order_line:
    grain: order_line              # grain trong vocabulary.yaml
    key: [order_id, line_no]       # cột khoá, phải required
    columns:
      order_id:   {type: VARCHAR, required: true, references: gold_order.order_id}
      line_no:    {type: BIGINT, required: true, derive: {name: row_number}}
      line_amount:
        type: BIGINT
        required: true
        derive: {name: price_times_quantity, inputs: [quantity, unit_price], optional: [line_discount]}
```

| Trường | Nghĩa |
|---|---|
| `type` | VARCHAR, BIGINT (tiền VND, số đếm), DOUBLE (số lượng, hệ số), DATE, TIMESTAMP, BOOLEAN |
| `required` | Thiếu cột này thì cả bảng không dùng được |
| `from` | Các khái niệm trong `vocabulary.yaml`, thử theo thứ tự. Mặc định là chính tên cột nếu tên cột là một khái niệm. `from: []`: không bao giờ lấy trực tiếp |
| `derive` | Khi không có `from` nào: phép suy ra tên `name` (cài trong `gold.DERIVATIONS`), chạy được khi mọi `inputs` có sẵn; `optional` dùng nếu có. Đầu vào là khái niệm, hoặc cột gold viết `<bảng>.<cột>` |
| `enum` | Tập giá trị hợp lệ (chỉ cho VARCHAR) |
| `references` | Khoá ngoại tới cột gold khác, cùng kiểu |

Các phép suy ra hiện có: `row_number`, `order_status` (§8), `row_as_order`, `sum_lines`, `price_times_quantity`, `to_base_unit`, `non_item_line`, `data_end_date`. Đây là **chỗ duy nhất** viết code nghiệp vụ cho gold, và chúng chung cho mọi SME.

## 4. Mười hai bảng

| Bảng | Grain | Khoá | Cột bắt buộc | Nguồn thường gặp |
|---|---|---|---|---|
| `gold_order` | order | order_id | order_id, order_date, status | danh sách hoá đơn, header đơn, hoặc gom từ bảng phẳng |
| `gold_order_line` | order_line | order_id, line_no | order_id, line_no, quantity, line_amount | chi tiết đơn, sổ bán hàng |
| `gold_payment` | payment | order_id, payment_id | order_id, payment_time, payment_amount | sổ thu nợ, bảng thanh toán |
| `gold_delivery` | delivery | order_id, delivery_batch | order_id, delivery_date | phiếu giao (vật liệu xây dựng) |
| `gold_customer` | customer | customer_key | customer_key | danh sách khách; không có mã thì dùng tên/SĐT |
| `gold_product` | product | product_key | product_key, product_name | danh mục hàng/thuốc |
| `gold_unit_conversion` | unit_conversion | product_key, big_unit | cả 3 | bảng quy đổi, hoặc README "Quy đổi đơn vị" |
| `gold_price_change` | price_change | product_key, price_effective_date | cả 3 | lịch sử giá |
| `gold_purchase_line` | purchase_line | purchase_id, purchase_line_no | id, ngày, sản phẩm, số lượng | phiếu nhập; mỗi dòng là một lô |
| `gold_sale_lot` | sale_lot | order_id, lot_no | order_id, lot_no, lot_quantity | bảng xuất lô (nhà thuốc) |
| `gold_stock_balance` | stock | product_key, stock_date | cả 3 | ảnh chụp tồn cuối (ngày = ngày cuối dữ liệu) hoặc thẻ kho (mỗi phát sinh một dòng) |
| `gold_expense` | expense | expense_no | expense_no, expense_date, expense_amount | sổ chi phí |

Danh sách cột đầy đủ, kèm mô tả: `src/datamate/resources/semantic/gold.yaml`.

## 5. Binding và availability

Đã cài cho `gold_order` và `gold_order_line`:
- `semantic/binding.py` (`bind_sme`): gom bảng silver thành nguồn, gán cột → khái niệm, chọn nguồn theo grain;
- `semantic/gold_builder.py` (`build_gold`): dựng bảng gold (materialize, không phải view) và cài các phép suy ra. Số và ngày đọc qua một parser VN duy nhất (`semantic/vn_sql.py`: UDF `vn_number`, `vn_date`) theo kiểu của khái niệm; khái niệm định danh giữ VARCHAR nguyên văn. Dấu thập phân của cột số được quyết định một lần cho cả cột; binding ghi `decimal_mark`, `nonnull` và `parse_failures` làm bằng chứng.

Kết quả trên train và public: `docs/04_experiments/11_all_sme_pipeline_audit.md` §10.

Thứ tự gán khái niệm cho cột:
1. Mô tả trong README, cụm khớp dài nhất thắng.
2. Tên cột: có tách CamelCase và bỏ phần trong ngoặc.
3. Kiểm tra giá trị: số phải ép được kiểu; cột tiền không được phần lớn bằng 0; ngày phải parse được; cột trạng thái phải là danh sách mã ngắn.

Chọn nguồn:
- **Nguồn dòng hàng** là nguồn thoả grain `order_line`, ưu tiên nguồn có mô tả README rồi tới nguồn có nhiều khái niệm hơn.
- **Header đơn** phải thoả grain `order`, không thoả grain cụ thể hơn (thanh toán, giao hàng, nhập hàng, khách…) và phủ ít nhất 50% mã đơn của nguồn dòng hàng.
- **Bảng trả hàng** được nhận diện theo tên bảng, khớp convention `returns_table` trong `vocabulary.yaml`.

Binding cho mỗi SME quyết định khái niệm nào được gán cho bảng gold nào, kèm bằng chứng. Ví dụ:
```json
{"gold_order": {"order_id": "silver.danh_sach_hoa_don.\"Mã HĐ\"", "order_goods_amount": "...\"Tiền hàng\""},
 "gold_order_line": {"...": "..."}}
```
`GoldSpec.availability(bound)` nhận `{bảng gold: tập khái niệm đã gán}` và trả về:
- **cột nào có**, lấy theo `from` hay `derive` nào (ví dụ: không có thành tiền dòng thì lấy đơn giá × số lượng; không có tiền hàng của đơn thì cộng các dòng);
- **bảng nào dùng được**. Đầu vào là cột gold của bảng khác chỉ được tính khi bảng đó dùng được, nên kết quả được tính đến điểm cố định.

Chỉ số cần bảng hoặc cột không có thì abstain thay vì đoán.

## 6. Kiểm tra tự động

`tests/test_gold_spec.py`:
- File phát hành nạp được, đủ 12 bảng; tập trạng thái khớp `vocabulary.yaml`.
- Mọi khái niệm mà chỉ số trong `metrics.yaml` cần đều có cột gold đọc (`uncovered_measure_concepts` rỗng).
- Mọi khái niệm trong từ điển, và mọi khái niệm mà 44 README thật mô tả, đều có cột gold nhận (trừ nhãn `empty_column`).
- Availability: shop chỉ có bán hàng; ưu tiên `from` hơn `derive`; derive qua bảng khác cần bảng đó dùng được; `from` thay thế theo thứ tự.
- 19 kiểu file hỏng bị từ chối: sai kiểu, khái niệm lạ, kiểu không tương thích, phép suy ra lạ, khoá không bắt buộc, tham chiếu treo…
- `test_semantic_metadata` kiểm `gold.yaml` không chứa `biz_`/`dev_`.

## 7. Việc tiếp theo

1. ~~Binding và gold builder cho `gold_order`, `gold_order_line`~~ (xong, 336/344 câu mẫu train).
   - ~~Chuyển `cube_sales` thành view trên gold~~ (xong: `semantic/gold_cubes.py`, cùng 21 cột `metrics.yaml` khai báo; 340/340 câu mẫu train qua `cube_sales`).
   - ~~Bỏ `TableClassifier` và các nhánh A/B/C~~ (xong: đã xoá `table_classifier.py`, `cube_builder.py`, `cube_catalog.py`, `cube_config.py`). `cube_sales` lấy luật doanh thu §1 từ predicate `counts_as_revenue` của `metrics.yaml`.
   - ~~`cube_products`, `cube_customers` abstain~~ (xong, ticket 08): `gold_product` và `gold_customer` lấy từ danh mục / danh sách khách của shop nếu có (grain `product` / `customer`), không có thì suy từ hàng đã bán (`gold_order_line`) và khách ghi trên đơn (`gold_order`). Khoá là mã nếu có; khoá lấy từ tên chỉ gộp khác hoa/thường và khoảng trắng (§3: khác chữ là hai khách). Bỏ dòng không phải hàng (`non_item_line`) và tên khách lẻ (`walk_in_customer`, `vocabulary.yaml`). `cube_products`, `cube_customers` là view trên hai bảng này (`gold_cubes.build_master_cubes`).
2. ~~Đơn không có mã~~ (xong, ticket 07): phép suy ra `row_as_order` — nguồn có ngày và tiền nhưng không có `order_id` thì mỗi dòng là một đơn, mã `line-<bảng>-<dòng>` tạo từ provenance, cột `order_id_synthetic` = TRUE đánh dấu mã tổng hợp (`gold_order`, `gold_order_line`). Khai báo ở `gold.yaml`, cài ở `gold_builder`; `binding.choose_sources` chọn nguồn không mã làm `header_source` khi không có nguồn dòng hàng nào.
3. Các bảng còn lại theo thứ tự số câu: tồn kho → công nợ → nhập hàng → lô/hạn dùng → giá vốn/lãi → giao hàng, chi phí.
4. Đưa `metrics.yaml` sang đọc gold thay cho `cube_*`; `requires` của chỉ số trỏ tới cột gold.
5. Bất biến ở mức gold: mỗi đơn đúng một trạng thái; tổng dòng = tiền hàng của đơn khi có cả hai; số lượng cơ bản = số lượng × hệ số.

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Claude Code (Claude Opus 5.5)** vào ngày 2026-11-10, dựa trên rulebook train, 44 README train/public và phân loại 3.000 câu train.
