---
id: "00_spreadsheet_parsing"
title: "Spreadsheet Parsing — Census cấu trúc trước khi gọi model"
category: "data_normalization"
status: "draft"
last_updated: "2026-11-03"
author: "Big Pickle"
model: "big-pickle"
role: "Data Engineer"
source_ref: "SQuARE 2512.04292; FiCo 2610.03958; SpreadsheetBench 2406.14991; src/cell_structure.py"
tags:
  - spreadsheet
  - header-detection
  - merged-cells
  - census
---

# Spreadsheet Parsing — Census cấu trúc trước khi gọi model

## 1. Mục tiêu (Objective)

Đặc tả **tầng 1 (Census)**: đọc workbook một lần, đo các đặc trưng cấu trúc ($H$, $d$, header path, dòng tổng, đơn vị, annotation) và ghi ra `data_card.json` — **hoàn toàn deterministic, không model, 0.1–0.5 s/workbook**.

## 2. Bối cảnh & Ràng buộc (Context & Constraints)

- Đầu vào là `.xlsx` viết tay bởi chủ doanh nghiệp: merge cell nhiều tầng, dòng tiêu đề, dòng đơn vị, dòng "Tổng cộng", cột số bị chèn chữ.
- Model **không bao giờ** được nhìn thấy merge range hay `number_format` — chi phí của việc để model đọc bảng bị cắt là **78% → 15%** (FiCo, Bảng 1 tr.2).
- Đọc hai lần: `data_only=True` (giá trị cache) và `data_only=False` (biết ô nào là công thức).
- `openpyxl` là nguồn sự thật cho merge + format; `python-calamine` chỉ dùng cho pass đếm nhanh.

## 3. Đặc tả kỹ thuật (Specification)

### 3.1. Pipeline census

```mermaid
flowchart TD
    A["workbook .xlsx"] --> B["pass 1: calamine<br/>đếm dòng/cột/sheet"]
    B --> C["pass 2: openpyxl data_only=True<br/>giá trị cache"]
    B --> D["pass 3: openpyxl data_only=False<br/>ô công thức"]
    C --> E["detect H — header depth"]
    C --> F["detect total_rows"]
    C --> G["flatten header_paths"]
    C --> H["profile mỗi cột<br/>coerce_numeric / identifier_like / mixed_annotation"]
    D --> I{"n_formula_cells > 0<br/>và body rỗng?"}
    I -->|có| J["flag: no_cached_values"]
    E --> K["data_card.json"]
    F --> K
    G --> K
    H --> K
    J --> K
```

### 3.2. Suy độ sâu header $H$

Không dùng heuristic "dòng đầu tiên toàn text là header". Thuật toán:

1. Xác định các cột **mang thông tin**: cột mà ≥ 60% giá trị không rỗng parse được thành number/percent/date.
2. Với mỗi dòng $r \in [0, \min(8, n_{rows}))$: tính tỉ lệ các cột mang thông tin mà **kiểu tại dòng $r$ khác kiểu phổ biến của phần thân bên dưới**.
3. Chọn $r$ đầu tiên có tỉ lệ đó $\ge 0.6$ → $H = r + 1$; nếu không có, $H = 1$.

**Vì sao cột text không được bỏ phiếu:** file CRM toàn text (tên, địa chỉ, ghi chú) không phân biệt được header với dữ liệu bằng kiểu. Đây chính là lý do heuristic ngây thơ trả về $H = 1$ trên file CRM — sai một cách im lặng.

**Đã quan sát trên fixture tự sinh:** sheet báo cáo 4 tầng cho $H = 4$; sheet CRM phẳng cho $H = 1$; sheet sạch cho $H = 1$.

### 3.3. Mật độ merge $d$

$$
d = \frac{\text{merged\_cells}}{\text{merged\_cells} + \text{header\_anchors}}
$$

trong **khối header** (dòng $0 .. H-1$). Ngưỡng thực nghiệm: $d \ge 0.10$ là "có merge thật". Mức điển hình khi có merge: $\rho \approx 0.10$–$0.15$ (SQuARE). Fixture 4 tầng cho $d = 0.30$.

### 3.4. Header path

Lan truyền giá trị merge sang phải và xuống dưới (điền ô trống trong vùng merge), rồi nối các tầng bằng ` › `:

```text
Doanh thu › Năm 2024 › Q1
Doanh thu › Năm 2024 › Q2
...
Năm 2024 › Ghi chú
```

Path là **khoá định danh cột** trong DuckDB, nên phải ổn định giữa các lần chạy và giữa các sheet.

### 3.5. Dòng tổng

Regex nhãn: `Tổng cộng`, `Tổng`, `Cộng tiền hàng`, `TC`, `Subtotal`, `Tổng số`. Chỉ áp lên **cột đầu tiên** (cột nhãn) để tránh bắt nhầm.

Quan trọng: dòng tổng **không bị xoá** — nó được chuyển sang bảng `<sheet>__totals`, vì đôi khi chính dòng tổng là đáp án ("tổng doanh thu quý 3 là bao nhiêu"). Fixture 4 tầng cho `total_rows = [7]`.

### 3.6. Profile cột — ba cờ quyết định

| Cờ | Định nghĩa | Ví dụ đã quan sát |
|---|---|---|
| `coerce_numeric` | Cột **được phép** ép sang số | `False` cho cột điện thoại |
| `identifier_like` | Cột mã / số điện thoại / CCCD: giữ dạng chuỗi, không bao giờ ép số | `True` cho cột `Điện thoại` |
| `mixed_annotation` | Cột số bị bẩn bởi chữ | `True` cho `Công nợ` (có "nợ", "tặng kèm") |

`identifier_like` là bảo vệ chống mất số 0 đầu và chống `09xx` thành `9.0e8`.

### 3.7. Đơn vị

Tìm dòng đơn vị trong khối header (`(triệu VNĐ)`, `(nghìn đồng)`, `ĐVT: 1000đ`) → `unit_multiplier`. Fixture cho `1_000_000.0` với `(triệu VNĐ)`.

Nếu tên cột đã chứa đơn vị (`Tỷ lệ chiết khấu` có `%` trong format nhưng không phải multiplier) → `unit_multiplier = 1.0`. Phân biệt "đơn vị là hệ số" và "đơn vị là nhãn" là chỗ dễ sai.

### 3.8. Đầu ra `data_card.json`

```json
{
  "file": "bao_cao.xlsx",
  "sheets": [{
    "name": "Q1",
    "H": 4, "d": 0.30,
    "title_rows": [0, 1],
    "header_paths": ["Doanh thu › Năm 2024 › Q1", "..."],
    "data_rows": 3,
    "total_rows": [7],
    "unit_multiplier": 1000000.0,
    "columns": [{"name": "...", "coerce_numeric": false, "identifier_like": true, "mixed_annotation": false}],
    "route": "structure_preserving",
    "flags": []
  }]
}
```

## 4. Code mẫu (Implementation)

`src/cell_structure.py` — API chính: `census_workbook(path) -> dict`.

```bash
python src/cell_structure.py --self-test
python src/cell_structure.py path/to/workbook.xlsx
```

## 5. Rủi ro & Trường hợp biên (Edge Cases & Risks)

| Rủi ro | Hậu quả | Giảm thiểu |
|---|---|---|
| `.xlsx` chưa từng mở bằng Excel | `data_only=True` trả `None` cho mọi ô công thức | Phát hiện `n_formula_cells > 0` + body rỗng → flag `no_cached_values`, fallback hoặc abstain |
| File toàn text (CRM) | $H$ suy sai nếu bỏ phiếu trên cột text | Chỉ bỏ phiếu trên cột number/percent/date |
| Hai bảng trên một sheet | Header path trộn hai lược đồ | Phát hiện dòng trống lớn giữa sheet → tách block, flag |
| Tên cột trùng sau flatten | DuckDB từ chối tạo bảng | Hậu tố `[2]` trong `flatten_headers` |
| Sheet hoàn toàn rỗng | Chia cho 0 khi tính $d$ | Bỏ qua sheet, log |
| Merge trải qua vùng dữ liệu (không chỉ header) | Header path sai | Chỉ lan truyền merge trong dòng $< H$ |
| `.csv` encoding legacy (TCVN3/Windows-1258) | Mojibake → sai mọi so khớp | Thử decode có kiểm tra, flag khi nghi ngờ |
| Workbook chia nhỏ theo tháng (10–28 sheets) | Bùng nổ context prompt, model query nhầm sheet | Tự động gom dọc theo thời gian (pl.concat) thành 1 Fact Table duy nhất (`04_semantic_cube_and_metric_layer.md` §2.4) |

## 6. Checklist kiểm thử (Acceptance Criteria)

- [ ] `--self-test` pass.
- [ ] Fixture báo cáo 4 tầng: $H = 4$, $d = 0.30$, `title_rows = [0,1]`, `unit_multiplier = 1e6`, `total_rows = [7]`, route `structure_preserving`.
- [ ] Fixture CRM phẳng: $H = 1$, route `flat_sql_annotated`, cột `Điện thoại` có `coerce_numeric=False` / `identifier_like=True`, cột `Công nợ` có `mixed_annotation=True`.
- [ ] Fixture sạch: route `flat_sql`, `Tỷ lệ chiết khấu` có `unit_multiplier = 1.0`.
- [ ] Trên 20 workbook thật: header path của 100% cột là duy nhất trong sheet.
- [ ] Chạy < 0.5 s/workbook ở percentile 95.

---

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Big Pickle (big-pickle)** vào ngày 2026-11-03.
