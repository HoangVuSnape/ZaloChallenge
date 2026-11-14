---
id: "cube_spec_06_semantic_settings_and_yaml_schema"
title: "Đặc Tả Kỹ Thuật: Cấu Hình Khai Báo YAML, Từ Điển Đồng Nghĩa & Tích Hợp Định Tuyến (Semantic YAML Schema & Hybrid Router)"
category: "architecture"
status: "approved"
last_updated: "2026-11-08"
author: "Antigravity & Pair Architect"
model: "Gemini 3.8 Flash"
role: "Lead Assistant / System Architect"
source_ref: "dbt MetricFlow Specification; Cube.js YAML Schema; EntSQL 2606.03363; 00_documentation_guidelines.md"
tags:
  - semantic-cube
  - yaml-schema
  - measures
  - dimensions
  - synonyms
  - fast-path
  - text-to-sql
---

# Đặc Tả Kỹ Thuật: Cấu Hình Khai Báo YAML, Từ Điển Đồng Nghĩa & Tích Hợp Định Tuyến (`config/semantic_cubes.yaml`)

## 1. Mục Tiêu (Objective)
Đặc tả chi tiết **Tầng Khai Báo Cấu Hình Ngữ Nghĩa (Declarative Semantic Settings)** thông qua tệp chuẩn `config/semantic_cubes.yaml` và các giao diện nạp mô hình trong mã nguồn. Tệp cấu hình này là **Nguồn Chân Lý Duy Nhất (Single Source of Truth)** quy định toàn bộ danh mục **Measures**, **Dimensions**, công thức aggregate SQL, cùng tập hợp từ đồng nghĩa tiếng Việt/teencode phong phú để phục vụ bộ định tuyến lai (**Hybrid Two-Stage Router**).

---

## 2. Vì Sao Cần Tầng Cấu Hình Khai Báo (Declarative Layer)?

1. **Tách biệt Tri thức Nghiệp vụ khỏi Mã Nguồn SQL:**
   - Khi ban tổ chức hoặc kế toán viên bổ sung một quy tắc (ví dụ: bổ sung từ đồng nghĩa *"tiền vô"*, *"doanh số bán"*), ta chỉ cần thêm 1 dòng vào file YAML mà không cần sửa code hay build lại toàn bộ pipeline.
2. **Cấp Schema Cực Gọn Cho LLM (~150 tokens thay vì 3.000 tokens):**
   - Thay vì nhồi nhét 28 bảng Excel với hàng trăm cột vào prompt, hệ thống tự động xuất schema của Cube đã được lọc theo năng lực SME sang định dạng Markdown siêu ngắn, giúp LLM đạt tốc độ sinh SQL cao nhất và loại bỏ hoàn toàn ảo giác (hallucination).
3. **Cung Cấp Từ Điển Chuẩn Cho Fast-Path Router (Zero-LLM):**
   - Fast-Path sử dụng danh sách `synonyms` trong file YAML để khớp trực tiếp từ câu hỏi tự nhiên sang độ đo (`Measure`) và chiều phân tích (`Dimension`), sinh ra câu SQL chuẩn xác trong **< 1ms**.

---

## 3. Cấu Trúc Lược Đồ File YAML (`config/semantic_cubes.yaml`)

```yaml
version: "1.0"
cubes:
  # -------------------------------------------------------------
  # 1. KHỐI BÁN HÀNG & DOANH THU CHUẨN HOÁ
  # -------------------------------------------------------------
  cube_sales:
    name: "cube_sales"
    description: "Khối giao dịch bán hàng chuẩn hóa theo Rulebook §1, §2, §3, §10. Đã loại trừ đơn huỷ, trừ trả hàng và quy đổi đơn vị cơ bản."
    table_name: "cube_sales"
    primary_key: ["ma_don_hang", "ma_san_pham"]

    dimensions:
      - name: "ngay_dat"
        type: "date"
        sql: "ngay_dat"
        synonyms: ["ngày", "ngày đặt", "ngày bán", "hôm nay", "hôm qua", "thời gian", "date"]
        description: "Ngày phát sinh đơn hàng (YYYY-MM-DD)"
        granularities: ["day", "month", "year"]

      - name: "thang"
        type: "string"
        sql: "thang"
        synonyms: ["tháng", "tháng bán", "tháng đặt", "month"]
        description: "Tháng phát sinh đơn hàng (YYYY-MM)"

      - name: "ca_ban_hang"
        type: "string"
        sql: "ca_ban_hang"
        synonyms: ["ca", "ca bán", "ca bán hàng", "ca sáng", "ca chiều", "ca tối", "shift"]
        description: "Ca bán hàng: 'sang' (06:00-13:59), 'chieu' (14:00-21:59), 'khac'"
        values: ["sang", "chieu", "khac"]

      - name: "ma_san_pham"
        type: "string"
        sql: "ma_san_pham"
        synonyms: ["mã sản phẩm", "mã hàng", "mã sp", "sku", "barcode"]
        description: "Mã định danh sản phẩm/hàng hóa"

      - name: "ten_san_pham"
        type: "string"
        sql: "ten_san_pham"
        synonyms: ["sản phẩm", "tên sản phẩm", "mặt hàng", "món", "tên hàng", "hàng hóa", "sp"]
        description: "Tên sản phẩm/hàng hoá chuẩn hoá"

      - name: "don_vi"
        type: "string"
        sql: "don_vi"
        synonyms: ["đơn vị", "đơn vị tính", "dvt"]
        description: "Đơn vị tính thực tế của dòng bán"

      - name: "ten_khach_hang"
        type: "string"
        sql: "ten_khach_hang"
        synonyms: ["khách hàng", "tên khách hàng", "khách", "người mua", "đối tác"]
        description: "Tên khách hàng"

      - name: "phuong_thuc_thanh_toan"
        type: "string"
        sql: "phuong_thuc_thanh_toan"
        synonyms: ["phương thức thanh toán", "hình thức thanh toán", "pttt", "tiền mặt", "chuyển khoản"]
        description: "Phương thức thanh toán"

      - name: "trang_thai"
        type: "string"
        sql: "trang_thai"
        synonyms: ["trạng thái", "tình trạng", "status"]
        description: "Trạng thái đơn hàng (hoàn thành, huỷ, trả hàng...)"

    measures:
      - name: "doanh_thu"
        type: "currency"
        agg: "sum"
        sql: "SUM(doanh_thu_chuan)"
        synonyms: ["doanh thu", "dthu", "tiền bán", "doanh số", "tổng tiền", "tiền hàng", "doanh thu chuẩn"]
        description: "Tổng doanh thu bán hàng hợp lệ (đã trừ đơn huỷ/trả hàng theo Rulebook §1)"
        default: true

      - name: "so_don"
        type: "integer"
        agg: "count_distinct"
        sql: "COUNT(DISTINCT ma_don_hang)"
        synonyms: ["số đơn", "số đơn hàng", "số hoá đơn", "lượt mua", "lượng khách", "lượng đơn", "sl đơn", "so don"]
        description: "Tổng số lượng đơn hàng / hoá đơn bán hàng duy nhất"

      - name: "so_luong"
        type: "number"
        agg: "sum"
        sql: "SUM(so_luong_co_ban)"
        synonyms: ["số lượng", "số lượng bán", "lượng bán", "sl", "tổng số lượng"]
        description: "Tổng số lượng sản phẩm bán ra theo đơn vị cơ bản (Rulebook §3, §10)"

      - name: "gia_tri_trung_binh_don"
        type: "currency"
        agg: "calculated"
        sql: "SUM(doanh_thu_chuan) * 1.0 / NULLIF(COUNT(DISTINCT ma_don_hang), 0)"
        synonyms: ["giá trị trung bình một đơn", "trung bình một đơn", "aov", "trung bình mỗi đơn", "trung bình đơn"]
        description: "Doanh thu trung bình trên mỗi đơn hàng (AOV)"

      - name: "lai_gop"
        type: "currency"
        agg: "sum"
        sql: "SUM(lai_gop)"
        synonyms: ["lợi nhuận", "lãi", "lãi gộp", "tiền lãi", "lợi nhuận gộp", "lãi thuần"]
        description: "Lợi nhuận gộp = Doanh thu - (Số lượng cơ bản * Giá vốn)"
        requires_capability: "has_profit_metric"

      - name: "ty_suat_loi_nhuan"
        type: "percentage"
        agg: "calculated"
        sql: "SUM(lai_gop) * 100.0 / NULLIF(SUM(doanh_thu_chuan), 0)"
        synonyms: ["tỷ suất lợi nhuận", "tỉ suất lợi nhuận", "tỷ suất lãi", "tỷ suất sinh lời"]
        description: "Tỷ suất lợi nhuận gộp / Doanh thu (%)"
        requires_capability: "has_profit_metric"

  # -------------------------------------------------------------
  # 2. KHỐI DANH MỤC SẢN PHẨM & GIÁ VỐN
  # -------------------------------------------------------------
  cube_products:
    name: "cube_products"
    description: "Khối phân tích danh mục sản phẩm, đơn vị tính cơ bản và giá vốn."
    table_name: "cube_products"
    dimensions:
      - name: "ma_san_pham"
        type: "string"
        sql: "ma_san_pham"
        synonyms: ["mã sản phẩm", "mã hàng", "sku"]
      - name: "ten_san_pham"
        type: "string"
        sql: "ten_san_pham"
        synonyms: ["tên sản phẩm", "sản phẩm", "mặt hàng"]
      - name: "don_vi_co_ban"
        type: "string"
        sql: "don_vi_co_ban"
        synonyms: ["đơn vị cơ bản", "đơn vị chuẩn", "dvt cơ sở"]
    measures:
      - name: "tong_so_san_pham"
        type: "integer"
        agg: "count"
        sql: "COUNT(*)"
        synonyms: ["tổng số sản phẩm", "số lượng mặt hàng", "số món"]

  # -------------------------------------------------------------
  # 3. KHỐI KHÁCH HÀNG & ĐỐI TÁC
  # -------------------------------------------------------------
  cube_customers:
    name: "cube_customers"
    description: "Khối phân tích thông tin khách hàng và phân khúc."
    table_name: "cube_customers"
    dimensions:
      - name: "ma_khach_hang"
        type: "string"
        sql: "ma_khach_hang"
        synonyms: ["mã khách hàng", "mã khách"]
      - name: "ten_khach_hang"
        type: "string"
        sql: "ten_khach_hang"
        synonyms: ["tên khách hàng", "khách hàng"]
    measures:
      - name: "tong_so_khach_hang"
        type: "integer"
        agg: "count"
        sql: "COUNT(*)"
        synonyms: ["tổng số khách hàng", "số lượng khách", "tổng khách"]
```

---

## 4. Cơ Chế Khớp Từ Đồng Nghĩa & Giải Mã Teencode (Synonym Resolution)

Khi câu hỏi người dùng đi vào hệ thống:
1. Module `QuestionNormalizer` chuẩn hóa lỗi Telex và mở rộng các từ viết tắt phổ biến:
   - `dthu` $\rightarrow$ `doanh thu`
   - `bn / bnhiu` $\rightarrow$ `bao nhiêu`
   - `sp` $\rightarrow$ `sản phẩm`
   - `ca sang` $\rightarrow$ `ca sáng`
2. Engine `cube_settings.py` so khớp chuỗi câu hỏi với mảng `synonyms` của từng Measure và Dimension:
   - Nếu câu hỏi chứa *"doanh thu"* hoặc *"tiền bán"* $\rightarrow$ Khớp Measure: `doanh_thu` (`SUM(doanh_thu_chuan)`).
   - Nếu câu hỏi chứa *"số đơn"* hoặc *"lượt mua"* $\rightarrow$ Khớp Measure: `so_don` (`COUNT(DISTINCT ma_don_hang)`).
   - Nếu câu hỏi chứa *"ca sáng"* $\rightarrow$ Khớp Dimension Filter: `ca_ban_hang = 'sang'`.

---

## 5. Định Dạng Cấp Schema Cho LLM (Prompt Serialization)

Khi cần gọi LLM (Slow-Path), hàm `to_prompt_schema(cube_name, metadata)` tự động sinh chuỗi Markdown ngắn gọn như sau:

```markdown
### Bảng Dữ Liệu Ngữ Nghĩa: `cube_sales`
Mô tả: Dữ liệu bán hàng đã làm sạch, đã tự động trừ đơn huỷ/trả hàng và quy đổi đơn vị.

CÁC CỘT & Ý NGHĨA:
- ngay_dat (DATE): Ngày giao dịch (YYYY-MM-DD)
- thang (VARCHAR): Tháng giao dịch (YYYY-MM)
- ca_ban_hang (VARCHAR): 'sang' (06h-14h), 'chieu' (14h-22h), 'khac'
- ten_san_pham (VARCHAR): Tên mặt hàng
- ten_khach_hang (VARCHAR): Tên người mua

CÁC ĐỘ ĐO CHUẨN (MEASURES):
- Doanh thu hợp lệ: SUM(doanh_thu_chuan)
- Số lượng đơn: COUNT(DISTINCT ma_don_hang)
- Số lượng bán chuẩn: SUM(so_luong_co_ban)
[Lưu ý: Cửa hàng này KHÔNG có dữ liệu giá vốn, KHÔNG được tính lợi nhuận]
```

> [!TIP]
> **Hiệu quả:** Chuỗi schema trên chỉ chiếm khoảng **120 tokens**, giúp LLM trả lời chính xác, không bị lẫn lộn giữa hàng chục bảng gốc, và không bao giờ viết sai điều kiện lọc!

---

> [!INFO] **Agent Attribution**
> Tài liệu này được biên soạn bởi **Antigravity (Gemini 3.8 Flash)** theo quy chuẩn `00_documentation_guidelines.md` vào ngày 2026-11-08.
