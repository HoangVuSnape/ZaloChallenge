---
id: "07_semantic_metadata_yaml_design"
title: "Thiết kế semantic metadata: YAML toàn cục + binding sinh theo SME + DuckDB views"
category: "architecture"
status: "draft"
last_updated: "2026-11-10"
author: "Claude Code"
model: "Claude Opus 5.5"
role: "Architect"
source_ref: "Audit 44 SME (docs/04_experiments/11_all_sme_pipeline_audit.md); rulebook train + public; cube_specs/06"
tags:
  - semantic-layer
  - yaml
  - metadata
  - discovery
  - availability
---

# Thiết kế semantic metadata: YAML toàn cục + binding sinh theo SME + DuckDB views

## 1. Mục tiêu

Chốt cách tổ chức semantic metadata cho DataMate theo hướng **hybrid**:
- Python discovery tìm ra dữ liệu của từng SME;
- metadata khai báo (YAML) mô tả ý nghĩa và luật;
- `cube_builder.py` biên dịch ra DuckDB views.

Phải chạy được trên doanh nghiệp **chưa từng thấy** (public: `dev_*`; private: chưa biết). Không được rẽ nhánh theo `business_id`.

## 2. Bối cảnh và ràng buộc

**Thực tế dữ liệu**, từ [audit 44 SME](../../04_experiments/11_all_sme_pipeline_audit.md):
- public test gồm 14 doanh nghiệp mới, có cả ngành chưa gặp ở train: điện thoại, gara, mẹ & bé, quán ăn.
- Từ điển tên cột hiện tại chỉ cho 2/14 SME public sạch.
- **Mọi SME đều có `README.md`** mô tả từng cột bằng một bộ từ vựng nhỏ, cùng các quy ước:
  - ngày cuối dữ liệu;
  - cách ghi trả hàng / huỷ;
  - quy đổi đơn vị;
  - dòng không phải hàng (voucher, phí ship, phí phục vụ).
- README khớp tên cột thật ở 99% trường hợp.

**Rulebook khác nhau giữa các split**: public thêm luật khách sộp, giờ cao điểm, topping, mẹ & bé, và bỏ vài luật. Luật phải được đọc từ `/data/rulebook.md` lúc chạy. Metric khai báo trong YAML vì vậy phải tham chiếu được tới dòng luật tương ứng.

**Ràng buộc kỹ thuật:**
- Offline.
- Hiện **không có thư viện YAML ở runtime**: PyYAML chỉ có trong `uv.lock` qua dependency dev.
- Module mới trong `src/datamate/semantic/` được import `contracts`, `core`, `storage`, `ingestion` mà không phải khai báo thêm.
- Không đọc `data/` của repo từ `src/`.

**Tài liệu cũ:** [06_semantic_settings_and_yaml_schema.md](06_semantic_settings_and_yaml_schema.md) đã phác một `semantic_cubes.yaml`, nhưng không có loader, và có chỗ mâu thuẫn rulebook (xem mục 9). Tài liệu này thay thế phần schema của 06 và giữ lại ý tưởng synonyms/dimensions của nó.

## 3. Quyết định

| Câu hỏi | Quyết định | Lý do |
|---|---|---|
| YAML hay dataclass? | **Cả hai**. File YAML do người viết, nạp vào `@dataclass(frozen=True)` và validate lúc nạp | YAML dễ đọc, review, có comment; dataclass cho kiểu tĩnh (basedpyright) và lỗi sớm |
| Thư viện | Thêm runtime dep `pyyaml` (MIT, thuần Python có wheel), chỉ dùng `yaml.safe_load` | Nhẹ, offline, giấy phép permissive. Cập nhật `pyproject` + `requirements.txt` theo quy trình `uv lock && uv export` |
| Một file hay nhiều? | 2 file toàn cục (`vocabulary.yaml`, `metrics.yaml`) + 1 **binding sinh tự động mỗi SME** | Tách *ý nghĩa chung* (người viết) khỏi *dữ liệu cụ thể* (máy sinh) |
| Metadata theo SME viết tay? | **Không** cho bản nộp | Private test là SME mới. Override theo `business_id` vi phạm luật cuộc thi. Binding chỉ được *sinh* và *ghi log* |
| Hiệu năng | YAML nạp **một lần** lúc khởi động (< 50 ms). Truy vấn vẫn chạy trên DuckDB views | YAML không nằm trên đường nóng |

Package data đặt tại `src/datamate/resources/semantic/` (được miễn trong `test_import_boundaries`). Loader nằm ở `src/datamate/semantic/metadata.py`.

## 4. Kiến trúc

```text
/data/<sme>/README.md ─┐
/data/<sme>/*.xlsx|csv ┼─► ingestion (đã có) ─► CleanedTable[]
                       │
vocabulary.yaml ───────┴─► discovery ─► SmeBinding (sinh, ghi /result/logs/<sme>.binding.yaml)
                                          │  tables + grain + keys
                                          │  concept → column (+ evidence, confidence)
                                          │  order_status evidence, conventions
metrics.yaml ─────────────────────────────┤
/data/rulebook.md ── rule anchor check ───┤
                                          ▼
                          cube_builder (compile) ─► DuckDB views (cube_sales, cube_debt…)
                                          ▼
                          availability[metric] ─► router / abstain (core/abstain.py)
```

## 5. `vocabulary.yaml`: khái niệm và cách nhận ra chúng

Mỗi **concept** là một khái niệm nghiệp vụ, không phải một tên cột. Bằng chứng để nhận ra concept được liệt kê theo thứ tự tin cậy:
1. `readme`: cụm mô tả trong README, so trên chuỗi đã gập (NFC, chữ thường, bỏ dấu).
2. `header`: tên cột.
3. `values`: hồ sơ giá trị, dùng để xác nhận hoặc loại.

```yaml
version: 1
fold: {nfc: true, lower: true, strip_accents: true, d_bar: "d"}   # dùng chung cho mọi so khớp

grains:            # mức chi tiết của một bảng; suy ra từ concept nó chứa
  order_line:  {requires_any: [[order_id, line_amount], [order_id, quantity, product_name]]}
  order:       {requires_any: [[order_id, order_date]], forbids: [line_amount]}
  payment:     {requires_any: [[order_id, payment_amount]]}
  purchase_line: {requires_any: [[purchase_id, purchase_quantity]]}
  stock:       {requires_any: [[product_key, stock_on_hand]]}
  product:     {requires_any: [[product_key, product_name]], forbids: [order_id, purchase_id]}
  customer:    {requires_any: [[customer_key, customer_name]], forbids: [order_id]}

concepts:
  order_id:
    type: key
    readme: ["ma don", "so hoa don", "so thu tu don"]            # 65 lần "mã đơn"
    header: [ma_don_hang, ma_hoa_don, ma_don, ma_bill, order_id, so_hd, hd]
    values: {distinct_ratio_min: 0.05}

  order_date:
    type: date
    readme: ["ngay ban", "thoi diem dat don", "ngay dat"]
    header: [ngay, ngay_ban, ngay_giao_dich, thoi_gian, ngay_lap]
    values: {parse_as_date_min: 0.7}

  line_amount:              # doanh thu một dòng theo rulebook §1
    type: money
    grain: order_line
    readme: ["thanh tien sau giam", "thanh tien cua dong", "tri gia"]
    header: [thanh_tien, t_tien, tt, tri_gia]

  order_goods_amount:       # "tiền hàng" của đơn: cộng dòng, trước giảm giá đơn, chưa phí giao
    type: money
    grain: order
    readme: ["tong tien hang cua don", "tien hang cua don"]
    header: [tien_hang, tong_tien_hang, gia_tri_hang]

  order_total_payable:      # KHÔNG phải doanh thu: đã trừ giảm giá đơn, gồm phí giao
    type: money
    grain: order
    readme: ["tong tien don", "so khach phai tra", "khach can tra"]
    header: [tong_tien, tongtien, tong_sau_giam_gia]

  order_status:
    type: category
    readme: ["trang thai don"]
    header: [trang_thai, tinh_trang, status, xu_ly, ket_qua]
    values: {map_with: order_status_values, recognised_share_min: 0.9}

  returned_quantity:
    type: number
    readme: ["so luong khach tra lai"]

  non_item_line_marker:     # voucher, dùng điểm, phí ship, phí phục vụ
    type: category
    readme: ["dong khong phai hang", "phi phuc vu", "voucher", "phi ship"]

  # ... product_name, product_key, quantity, base_quantity, unit, unit_price, cost_per_sale_unit,
  #     customer_name, customer_key, customer_group, payment_method, sales_channel, discount_line,
  #     discount_order, shipping_fee, paid_amount, debt_remaining, due_date, purchase_*, stock_on_hand,
  #     active_ingredient, prescription_flag, imei, delivery_batch, table_no, guest_count ...

order_status_values:        # đã có trong code (ORDER_STATUS_PATTERNS); chuyển sang đây
  huy:       '\bhuy\b|cancel|khong giao duoc'
  tra_hang:  '\btra\b|hoan hang|return'
  dang_giao: '\bdang\b|\bcho\b|shipping|pending|processing'
  hoan_thanh: '.*'          # mặc định cuối

conventions:                # đọc từ mục "## Quy ước" của README
  data_end_date: {pattern: 'du lieu co den het (\d{1,2})/(\d{1,2})/(\d{4})'}
  status_evidence:          # mỗi đơn lấy trạng thái từ nguồn đầu tiên có bằng chứng
    - {kind: column,           concept: order_status}
    - {kind: note_text,        readme: ["don huy hoac dang giao duoc ghi o day", "ghi chu cua don ghi khach tra lai"]}
    - {kind: negative_quantity, readme: ["hang tra ghi so luong am"]}
    - {kind: returned_qty_gt0, concept: returned_quantity}
  duplicate_lines: {keyed_by_order: collapse, unkeyed: keep}          # rulebook §8
  repeated_header_rows: drop                                          # dev_002
  unit_conversion: {readme: ["quy doi don vi"], table_concepts: [unit_big, factor_to_base]}
```

Mọi cụm `readme` ở trên đều **lấy từ README thật** (danh sách 191 cụm trong audit). Vocabulary là **toàn cục**: thêm cụm mới khi gặp ngành mới, không thêm luật theo biz.

## 6. `metrics.yaml`: luật, measure, dimension

Luật được khai báo **một lần** dưới dạng predicate có tên. Measure tham chiếu predicate thay vì nhúng SQL lọc riêng. Làm vậy giữ được ý quan trọng trong research doc: không áp một bộ lọc "đơn hợp lệ" cho mọi measure, vì đơn trả hàng bị loại khỏi doanh thu nhưng vẫn tính vào nợ.

```yaml
version: 1

predicates:
  counts_as_revenue:                       # rulebook §1
    rule: {section: "1", anchor: "Đơn tính vào doanh thu"}
    sql: "trang_thai_don NOT IN ('huy','tra_hang')"
  counts_for_debt:                         # rulebook §4: đơn trả vẫn tính nợ, bỏ COD/sàn
    rule: {section: "4", anchor: "Đơn được tính vào nợ"}
    sql: "trang_thai_don <> 'huy' AND COALESCE(kenh_ban,'') NOT IN ('cod','san_tmdt')"
  is_item_line:                            # §3: phí phục vụ không phải mặt hàng
    rule: {section: "3", anchor: "Mặt hàng"}
    sql: "NOT la_dong_khong_phai_hang"
  as_of:                                   # header rulebook: bản ghi sau hôm nay coi như chưa xảy ra
    sql: "ngay_dat <= :as_of_date"

dimensions:
  thoi_gian:   {column: ngay_dat, grains: [day, week_mon, month, quarter, year], requires: [order_date]}
  ca_ban_hang: {column: ca_ban_hang, requires: [order_time]}
  mat_hang:    {column: ten_san_pham, key: ma_san_pham, requires: [product_name], resolver: entity}
  nhom_hang:   {column: nhom_hang, requires: [product_group], match: exact}        # §3
  khach_hang:  {column: ten_khach_hang, key: ma_khach_hang, requires: [customer_name]}
  nhom_khach:  {column: nhom_khach, requires: [customer_group], walk_in: no_group}   # §1
  hinh_thuc_tt: {column: phuong_thuc_thanh_toan, requires: [payment_method]}
  kenh_ban:    {column: kenh_ban, requires: [sales_channel]}

measures:
  doanh_thu:
    cube: cube_sales
    agg: sum
    expr: thanh_tien
    filters: [counts_as_revenue, as_of]
    requires: [line_amount, order_date]
    fallback_requires: [[order_goods_amount, order_date]]   # bảng chỉ có đơn: dùng "tiền hàng", không dùng tổng tiền
    answer: {type: number, round: 0}
    rule: {section: "1", anchor: "Doanh thu một đơn"}
    synonyms: ["doanh thu", "dthu", "revenue", "tiền hàng", "tiền bán", "bán được bao nhiêu tiền"]

  so_don:
    cube: cube_sales
    agg: count_distinct
    expr: ma_don_hang
    filters: [counts_as_revenue, as_of]
    requires: [order_id, order_date]
    answer: {type: number, round: 0}
    rule: {section: "1", anchor: "Số đơn"}

  ty_le_huy:
    cube: cube_sales
    agg: ratio
    numerator:   {agg: count_distinct, expr: ma_don_hang, where: "trang_thai_don = 'huy'"}
    denominator: {agg: count_distinct, expr: ma_don_hang}      # mọi trạng thái, §1
    filters: [as_of]
    requires: [order_id, order_date, order_status_evidence]
    answer: {type: percent, round: 2}
    rule: {section: "1", anchor: "Tỉ lệ đơn huỷ trong kỳ"}

  lai_gop:
    cube: cube_sales
    agg: sum
    expr: "thanh_tien - so_luong * gia_von_dong"              # §5: giá vốn ghi trên dòng bán
    filters: [counts_as_revenue, as_of]
    requires: [line_amount, quantity, cost_per_sale_unit]
    answer: {type: number, round: 0}
    rule: {section: "5", anchor: "Lãi gộp"}

  # so_luong_ban (base unit, §3), gia_tri_trung_binh_don (round half-up, §3), con_no (§4), tuoi_no,
  # tien_nhap_hang (§5), gia_tri_ton_kho (§5), ... cùng khuôn: cube, agg, expr, filters, requires, answer, rule
```

Quy tắc của file:
- `requires` chỉ dùng tên concept trong `vocabulary.yaml`. Loader kiểm tra điều này.
- `rule.anchor` là chuỗi đầu cột "Luật" trong rulebook. Lúc khởi động, loader dò anchor trong `/data/rulebook.md` của split đang chạy (mục 8).
- Không có số liệu fit theo đáp án. `round`, `type` lấy theo rulebook §9 và theo câu hỏi mở đã chốt.

## 7. `SmeBinding`: sinh tự động cho từng SME

Discovery tạo một binding, ghi ra `/result/logs/<sme>.binding.yaml` để debug và để chấm. Binding **không bao giờ được đọc lại** làm đầu vào ở lần chạy khác.

```yaml
sme: dev_004
data_end_date: 2026-06-10            # từ README "Quy ước"
tables:
  sochitietbanhang__sheet1:
    grain: order_line
    confidence: 0.95
    keys: {order_id: "Mã đơn hàng"}
    columns:
      order_id:      {column: "Mã đơn hàng", evidence: [readme, header], confidence: 0.98}
      order_date:    {column: "Ngày",        evidence: [readme, values], confidence: 0.97}
      line_amount:   {column: "Thành tiền",  evidence: [readme], confidence: 0.95}
      order_status:  {column: "Trạng thái",  evidence: [readme, values], confidence: 0.9}
  sogiaohang__sheet1:
    grain: delivery                  # không còn bị chọn làm bảng bán hàng
order_status_evidence: [column, negative_quantity]   # README: "hàng trả ghi số lượng âm"
duplicate_lines: collapse
availability:
  doanh_thu:  {available: true,  confidence: 0.93}
  lai_gop:    {available: false, missing: [cost_per_sale_unit]}
  ty_le_huy:  {available: true,  confidence: 0.9}
issues:
  - {kind: unrecognised_status, values: ["Trạng thái đơn hàng"], action: dropped_as_header_row}
```

**Cách tính `confidence` cho một cột:**
- kết hợp các nguồn bằng chứng: README 0.9, tên cột 0.6, xác nhận bằng giá trị +0.1;
- trừ điểm khi hai nguồn mâu thuẫn.

`confidence` của một metric là min trên các concept trong `requires`. Đây chính là `c` đưa vào `AbstainDecisionEngine.evaluate_decision` (`core/abstain.py`):
- `available: false` cho tín hiệu "không trả lời được", nghĩa là `u` cao (rulebook §7: shop không ghi loại thông tin đó);
- confidence thấp thì nghiêng về abstain.

## 8. Đối chiếu rulebook lúc chạy

Lúc khởi động, loader đọc `/data/rulebook.md` và tìm từng `rule.anchor`:

| Kết quả | Xử lý |
|---|---|
| Có anchor, câu giống bản lúc viết YAML (so hash câu đã gập) | metric `verified` |
| Có anchor, câu đã đổi | `rule_changed`: vẫn tính, nhưng ghi log và giảm `confidence` một bậc |
| Không có anchor | `rule_missing`: không dùng fast-path; chuyển cho engine tổng quát |

Ví dụ: rulebook public thêm câu "Đơn trả hàng sau kỳ, kể cả trả sau hôm nay, vẫn bị loại khỏi doanh thu kỳ đặt" vào luật "Đơn thuộc kỳ nào", nên luật này rơi vào `rule_changed`. Cơ chế này không tự hiểu luật mới, nhưng **không âm thầm áp luật cũ** khi luật đã đổi.

## 9. Sửa các mâu thuẫn của tài liệu 06 và 04

| Chỗ cũ | Sửa |
|---|---|
| `so_don = COUNT(DISTINCT ma_don_hang)` không lọc | lọc `counts_as_revenue` (§1) |
| Synonym "tổng tiền" → doanh thu | "tổng tiền" là `order_total_payable`, **không** phải doanh thu (biz_110: dùng `Tien hang` mới khớp đáp án) |
| `lai_gop` dùng giá vốn cơ bản tự tính | giá vốn **ghi trên dòng bán** (§5) |
| Đơn trả ghi âm (doc 05 §2.4) | bỏ **cả đơn** khỏi doanh thu (§1) |
| Rule Card lọc `'Đã giao'` | dùng 4 trạng thái chuẩn (§8) |
| Capability flags hai bộ tên | thay bằng `availability[metric]` sinh từ `requires` |

## 10. Lộ trình triển khai

Mỗi bước đều phải chạy lại audit 44 SME. Không bước nào được làm giảm số câu mẫu khớp (train) hay tăng số cờ (public).

1. **Loader và schema**:
   - `semantic/metadata.py` gồm dataclass `Concept`, `Grain`, `Predicate`, `Measure`, `Dimension`, `Vocabulary`, `MetricCatalog`, cùng `load_*` có validate;
   - `resources/semantic/{vocabulary,metrics}.yaml`;
   - thêm `pyyaml`;
   - test: mọi `requires` trỏ tới concept tồn tại, mọi `filters` trỏ tới predicate tồn tại, regex biên dịch được.
2. **README parser**: `ingestion/readme_parser.py`, trả về `{file: {column: description}}`, `data_end_date`, danh sách quy ước. Test trên 44 README: phải đọc được 826 cột và 44 ngày cuối.
3. **Discovery → `SmeBinding`**: thay `TableClassifier` dựa trên tên bằng chấm điểm concept → grain. Giữ `CANONICAL_SYNONYMS` làm nguồn `header`, chuyển dần sang YAML.
4. **Compile**: `cube_builder` đọc binding:
   - chọn bảng theo grain, không theo tên;
   - gộp mọi bảng cùng grain và schema (sửa `_1/_2`, nhóm theo năm);
   - status đa nguồn;
   - lọc dòng không phải hàng và dòng tiêu đề lặp lại.
5. **Availability → abstain**: thay `cube_catalog.is_answerable` bằng `availability`. Giữ chuỗi lý do mà `test_07` đang kiểm.
6. **Cube mở rộng**: `cube_debt`, `cube_purchases`, `cube_stock` theo cùng khuôn measure.

### 10.1 Trạng thái (2026-11-10): bước 1–2 xong

| Thành phần | File |
|---|---|
| Vocabulary (69 concept, 9 grain, 3 trạng thái + mặc định, quy ước) | `src/datamate/resources/semantic/vocabulary.yaml` |
| Metric catalogue (3 cube, 3 predicate, 6 dimension, 9 measure) | `src/datamate/resources/semantic/metrics.yaml` |
| Loader + validate + `check_rules` + `readme_facts` | `src/datamate/semantic/metadata.py` |
| README parser (cấu trúc thuần, không diễn giải) | `src/datamate/ingestion/readme_parser.py` |
| `fold` dùng chung | `src/datamate/core/text.py` |
| Test | `tests/test_semantic_metadata.py`, `tests/test_readme_parser.py` (27 test) |
| Dependency | `pyyaml>=6.0.2` (đã cập nhật `pyproject.toml`, `uv.lock`, `requirements.txt`) |

**Đo trên 44 README local:**
- 44/44 đọc được ngày cuối dữ liệu.
- Mọi file dữ liệu trên đĩa đều khớp một dòng trong mục `## File`; tên file khuôn như `BanHang_T<tháng>_<năm>.xlsx` vẫn khớp được.
- 1 163 cột được mô tả: 1 050 trong mục `## Cột trong`, 113 dạng `**Cột** là …` hoặc `` `bảng.Cột` là … `` trong quy ước. Vocabulary gán khái niệm cho **97,3%**.
- 626 dòng quy đổi đơn vị.
- Bằng chứng trạng thái:

  | Kiểu | Số SME |
  |---|---|
  | `column` | 34 |
  | `returned_quantity` | 5 |
  | `negative_quantity` | 3 |
  | `note_text` | 3 |

- **16/16** tham chiếu luật `verified` trên cả rulebook train lẫn public.

**Biến thể README phát hiện khi viết parser** (đều đã có test):
- Tiêu đề kèm sheet: `## Cột trong \`file\`, sheet \`S\``.
- Tên file khuôn có `<placeholder>`.
- Dòng file kèm mô tả: `` `BaoCaoCa.xlsx` (xlsx): … ``.
- Mục `## Bảng` của SQLite, mô tả cột dạng `` `bảng.Cột` là … ``.
- README **không có mục cột**: biz_106, biz_109, biz_124. Mô tả nằm trong quy ước dạng `**Cột** là …` hoặc không có. Discovery bước 3 bắt buộc phải có đường lui dùng tên cột và giá trị.
- Trả hàng ghi bằng **bảng riêng** (`tra_hang`, SQLite: biz_123, dev_006). Cần thêm kiểu bằng chứng `returns_table` ở bước 3.
- Bẫy YAML 1.1: `no` không có dấu nháy thành `False`. Loader bắt được nhờ validate kiểu.

## 11. Rủi ro

- **README có thể vắng hoặc khác định dạng ở private test.** Discovery phải chạy được khi chỉ có `header` + `values`, chỉ với confidence thấp hơn. Audit nên có thêm chế độ "giấu README" để đo mức sụt.
- **Ngành mới có concept mới** (IMEI, bảo hành, trả góp). Chưa có concept thì metric `available: false` và rơi về engine tổng quát / abstain, thay vì đoán.
- **YAML phình to.** Giữ nguyên tắc: vocabulary chỉ chứa cụm đã thấy trong dữ liệu thật, mỗi cụm kèm số lần gặp trong comment.

## 12. Tiêu chí chấp nhận

- [x] `load_vocabulary()` / `load_metrics()` validate được và có test.
- [x] README parser đọc đủ 44/44 README, 44 ngày cuối. Vocabulary phủ 97,3% trong 1 163 cột được mô tả.
- [ ] Audit train: số câu mẫu khớp ≥ 166/278 ở mỗi bước. Mục tiêu sau bước 4: ≥ 240.
- [ ] Audit public: `NO_CUBE_SALES` giảm từ 6 về ≤ 2 (chỉ các ngành chưa có grain).
- [x] Không có `business_id` nào trong YAML (`test_no_business_ids_in_resources`). `src/` vẫn còn `core/registry.py` hard-code biz_101–130: cần gỡ ở bước 3.

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Claude Code (Claude Opus 5.5)** vào ngày 2026-11-10, dựa trên audit 44 SME và rulebook train/public.
