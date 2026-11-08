---
id: "01_routing_strategy"
title: "Routing Strategy — SQL, Pandas và View-hit"
category: "architecture"
status: "draft"
last_updated: "2026-11-03"
author: "Big Pickle"
model: "big-pickle"
role: "System Architect"
source_ref: "FiCo 2610.03958; SQuARE 2512.04292; EntSQL 2606.03363; GRID 2607.11951"
tags:
  - architecture
  - routing
  - text-to-sql
  - pandas
---

# Routing Strategy — SQL, Pandas và View-hit

## 1. Mục tiêu (Objective)

Quyết định **đường thực thi nào** cho mỗi câu hỏi, dựa trên đặc trưng cấu trúc đo được của workbook (`data_card`) chứ không dựa vào cảm nhận của model. Chấm dứt tranh luận "text-to-SQL hay Pandas" bằng số liệu.

## 2. Bối cảnh & Ràng buộc (Context & Constraints)

- 80%+ câu hỏi là truy vấn số liệu trên bảng (tỉ lệ **chưa đo** — xem `docs/04_experiments/00_dev_set_taxonomy.md` §2; con số "80%" đang lưu hành trong dự án **không có nguồn** và không được dùng để phân bổ công sức).
- Data mount read-only → mọi thứ phải nằm trong DuckDB in-memory hoặc file tạm ngoài `/data`.
- Ngân sách thời gian 6 giờ tổng, nên mỗi câu chỉ được phép escalate có giới hạn (xem §4).
- Model không bao giờ được nhìn thấy bảng bị cắt cụt: **15%** (text repr top-5) vs **78%** (execute trên bảng đầy đủ), FiCo Bảng 1 tr.2.

## 3. Đặc tả kỹ thuật (Specification)

### 3.1. Ba đường, chọn theo `data_card`

```mermaid
flowchart TD
    Q["query_frame + data_card"] --> A{"metric khớp<br/>Rule Card đã verify?"}
    A -->|có| V["PATH 1 — Semantic Cube / View hit (docs/01_architecture/04_semantic_cube_and_metric_layer.md)<br/>sinh WHERE trên view<br/>(có thể không cần model)"]
    A -->|không| B{"H >= 2<br/>hoặc d >= 0.10<br/>hoặc có cột mixed_annotation?"}
    B -->|không| C["PATH 2 — flat_sql<br/>schema card + grammar-constrained<br/>beam k"]
    B -->|có| D["PATH 3 — structure_preserving<br/>retrieval row-group + Pandas<br/>LUÔN trên bảng đầy đủ"]
    V --> G["Tầng 6 — Execute & Guard"]
    C --> G
    D --> G
    G --> H{"guard flags?"}
    H -->|sạch| OK["Serialize"]
    H -->|có flag| E["Escalate — §4"]
```

### 3.2. Định nghĩa biến định tuyến

| Biến | Ý nghĩa | Cách tính | Ngưỡng |
|---|---|---|---|
| $H$ | Độ sâu header | Dòng đầu tiên *cùng kiểu với phần thân*, chỉ cột number/percent/date bỏ phiếu | $H \ge 2$ → structure_preserving |
| $d$ | Mật độ merge | `merged_cells / (merged_cells + header_anchors)` trong khối header | $d \ge 0.10$ → structure_preserving |
| $\alpha, \beta$ | Trọng số phiếu trong SQuARE | — | $\alpha{=}0.6$, $\beta{=}0.4$ |
| $\rho$ | Mật độ merge điển hình | — | $0.10$–$0.15$ là mức "có merge thật" |
| `mixed_annotation` | Cột số bị bẩn bởi chữ (`nợ`, `tặng kèm`, `?`) | Profile cột ở tầng 1 | có → structure_preserving |
| `identifier_like` | Cột mã/điện thoại, không được coerce số | Regex + độ dài + leading zero | bật cờ, không ảnh hưởng route |

**Vì sao cột text không được bỏ phiếu cho $H$:** một file CRM toàn text (tên, địa chỉ, ghi chú) không phân biệt được header với dữ liệu bằng kiểu dữ liệu. Đây chính là lý do heuristic ngây thơ trả về $H = 1$ trên file CRM — sai một cách im lặng. Chỉ cột number/percent/date mới có tín hiệu.

### 3.3. Nội dung schema card gửi cho model

Với **PATH 2** và **PATH 3**:

1. Tên bảng + header path đã làm sạch (`Doanh thu › Năm 2024 › Quý 3`).
2. 3 giá trị mẫu mỗi cột (đã mask nếu là PII).
3. Kiểu đã suy theo **cột** (`infer_numeric_style`), không theo ô.
4. Đơn vị đã chuẩn hoá (`(triệu VNĐ)` → $10^6$).
5. **Danh sách cột bị loại** (dòng tổng, cột trùng) — để model biết cái gì *không* dùng được.
6. 3–5 few-shot lấy từ **dev set của chính doanh nghiệp đó**, không cross-domain.

Điểm 6 không phải tuỳ chọn: evidence cô đọng đúng domain đạt **21.4%** so với nhồi cả tài liệu **15.9%** (EntSQL, tr.5); và nhồi cả README **làm tăng** lỗi filter (`WRONG_FILTER` 54.6%, tr.7).

### 3.4. Escalation ladder — tiêu ngân sách trước khi abstain

Dừng ngay khi hết ngân sách thời gian **của câu đó** (không phải của cả bài):

| Bước | Chi phí | Điều kiện kích hoạt | Kết quả |
|---|---|---|---|
| 1. Greedy + grammar | 1× | luôn | SQL + giá trị |
| 2. Guard | ~0 | luôn | `flags[]` |
| 3. Repair (đưa thông báo lỗi vào prompt) | 1× | có `sql_error` / `schema_missing` | SQL sửa được |
| 4. Beam $k$ + agreement | $k$× | $c$ chưa rõ ràng | phân bố giá trị |
| 5. Đường thay thế (Pandas / view khác) | 1× | `path_mismatch` hoặc route 3 | giá trị độc lập |
| 6. Verifier 4B chấm lại | 1× ngắn | vẫn còn mâu thuẫn | một lá phiếu |
| 7. Abstain | 0 | hết cách | 0 điểm, an toàn |

> [!IMPORTANT] Bước 7 phải luôn tới được
> Mọi guard, mọi repair, mọi exception đều phải dẫn tới **một dòng JSONL hợp lệ**. Không có nhánh nào được phép "im lặng bỏ qua".

### 3.5. Grammar-constrained decoding — việc đầu tiên nên làm

+Ràng buộc ngữ pháp cho **+13 điểm** execution accuracy ngay ở model 0.5B, với chi phí mask **3.6–6.7 µs/token** (GRID, arXiv:2607.11951). Đây là tỉ lệ lợi ích/chi phí tốt nhất trong toàn bộ tầng 5, nên làm **trước** khi nghĩ tới fine-tune.

Nếu runtime không tương thích GRID: PICARD (incremental parsing) là fallback. Nếu cần $k$ candidate rẻ: PCC-SQL (ràng buộc tiền tố, nhiều candidate trong một lần decode).

## 4. Code mẫu (Implementation)

```python
# src/cell_structure.py — quyết định route ở tầng 1, không cần model
route = (
    "structure_preserving"
    if (H >= 2 or d >= 0.10 or has_mixed_annotation)
    else ("flat_sql_annotated" if any_annotation else "flat_sql")
)
```

Đường `flat_sql_annotated` là route phụ đã quan sát được trên file CRM phẳng: $H = 1$ nhưng có cột số bị chèn chữ, nên vẫn cần guard annotation dù không cần unpivot.

## 5. Rủi ro & Trường hợp biên (Edge Cases & Risks)

| Rủi ro | Hậu quả | Giảm thiểu |
|---|---|---|
| Định tuyến sai vì $H$ suy sai trên cột text | Đi SQL trên bảng nhiều header → sai âm thầm | Chỉ bỏ phiếu trên cột number/percent/date |
| PATH 3 vô tình chạy trên bảng tóm tắt | Rơi về mức 15% (FiCo) | Cấm tuyệt đối biểu diễn văn bản rút gọn làm input |
| View hit nhưng view chưa verify | Filter mặc định bị bỏ → `WRONG_FILTER` | Chỉ promote view khi `gold_checks` chạy đúng |
| Escalation không có ngân sách câu | Câu cuối dùng hết beam của câu đầu | Ngân sách per-question, không global |
| Cross-path check lệch do timezone/rounding | False `path_mismatch` | So với dung sai tương đối, không so tuyệt đối |

## 6. Checklist kiểm thử (Acceptance Criteria)

- [ ] Trên 20 workbook thật: route khớp nhãn người gán cho ≥ 90% sheet.
- [ ] File CRM toàn text cho $H = 1$ và `identifier_like` đúng ở cột điện thoại/mã.
- [ ] File có merge 2 tầng cho $H \ge 2$ và `header_paths` nối đúng bằng ` › `.
- [ ] Bật/tắt grammar constraint: đo tỉ lệ SQL parse được và PA (thí nghiệm E3).
- [ ] Escalation ladder có test chứng minh bước 7 luôn tới được khi mọi bước trước ném exception.
- [ ] Không có đường nào trong 3 path đọc `/data` ở chế độ ghi.

---

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Big Pickle (big-pickle)** vào ngày 2026-11-03.
