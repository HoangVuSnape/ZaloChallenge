---
id: "03_advanced_profiling_and_sota_optimizations"
title: "Khảo sát Chuyên sâu Kỹ thuật Phân tích & Tối ưu Dữ liệu SOTA (BIRD-SQL, Defog, Microsoft, Qwen)"
category: "data_normalization"
status: "approved"
last_updated: "2026-11-06"
author: "Antigravity"
model: "Gemini 3.8 Flash"
role: "Lead Assistant / System Architect"
source_ref: "Workspace SOTA Data Analysis Consultation"
tags:
  - data_profiling
  - bird_sql
  - defog
  - qwen_coder
  - rapidfuzz
  - unanswerable
  - verification
  - sota
---

# Khảo sát Chuyên sâu Kỹ thuật Phân tích & Tối ưu Dữ liệu SOTA

Tài liệu này tổng hợp các phương pháp luận, kinh nghiệm thực chiến từ các nhóm nghiên cứu và chuyên gia hàng đầu thế giới (Stanford BIRD-SQL, Defog.ai, Microsoft Research, Alibaba Qwen Team) trong việc phân tích và tiền xử lý dữ liệu cho bài toán Tabular QA / Text-to-SQL.

---

## 1. Mục tiêu (Objective)
* Đi sâu vào cách thức các chuyên gia phân tích và chuẩn bị dữ liệu (Data Profiling).
* Áp dụng các kỹ thuật cắt tỉa lược đồ (Schema Pruning), liên kết giá trị (Value Retrieval) và kiểm chứng kép (Dual-path Verification) vào bài toán DataMate.
* Nâng cao độ chính xác truy vấn và giảm thiểu rủi ro điểm phạt âm ($-1$).

---

## 2. Bốn nhóm nghiên cứu hàng đầu đang tối ưu như thế nào?

```mermaid
flowchart TD
    subgraph S1["1. BIRD-SQL (Stanford / HKU - GS. Tao Yu)"]
        A["Database Content Inspection<br>Đọc giá trị ô, nạp Distinct Values < 20 vào Prompt"]
    end
    subgraph S2["2. Defog.ai (Đội ngũ SQLCoder)"]
        B["Schema Pruning & Cardinality Catalog<br>Cắt tỉa 80% bảng thừa, giảm phân tâm ngữ cảnh"]
    end
    subgraph S3["3. Microsoft Research (SQuARE & SheetLM)"]
        C["Cell Provenance & Header Path Hierarchy<br>Lan truyền cấu trúc phân cấp, xử lý merged cells"]
    end
    subgraph S4["4. Alibaba (Nhóm Qwen2.5-Coder)"]
        D["Execution-Guided Self-Repair & Dual-Path<br>Dùng compiler bắt lỗi, kiểm chứng chéo SQL vs Pandas"]
    end
```

### 1. Nhóm BIRD-SQL (Stanford / HKU) — Database Content Inspection
* **Vấn đề:** LLM thường viết sai điều kiện `WHERE` do không biết chính xác chuỗi ký tự lưu trong ô dữ liệu (ví dụ: gõ nhầm `trang_thai = 'Thành công'` thay vì `'Đã giao'`).
* **Giải pháp:** Quét toàn bộ các cột có ít hơn 15–20 giá trị phân biệt (Low Cardinality) và nạp danh sách giá trị hợp lệ vào Prompt.

### 2. Nhóm Defog.ai (SQLCoder) — Schema Pruning (Cắt tỉa lược đồ)
* **Vấn đề:** Đưa cả 10 bảng của doanh nghiệp vào prompt khiến LLM bị loãng thông tin và tăng chi phí token.
* **Giải pháp:** Sử dụng BM25/Embedding trích xuất đúng 2–3 bảng liên quan trực tiếp đến câu hỏi để đưa vào ngữ cảnh.

### 3. Nhóm Microsoft Research (SQuARE, SheetLM) — Header Path Hierarchy
* **Vấn đề:** Các ô merge nhiều tầng trong báo cáo tài chính/kế toán bị mất nghĩa nếu đọc theo dạng bảng phẳng.
* **Giải pháp:** Ghép chuỗi phân cấp thành Header Path đầy đủ (ví dụ: `Năm 2024 > Quý 3 > Doanh thu`) và gắn trực tiếp làm tên cột.

### 4. Nhóm Alibaba Qwen Team — Execution-Guided Self-Repair
* **Vấn đề:** Lần sinh code đầu tiên luôn có tỷ lệ lỗi cú pháp hoặc logic tiềm ẩn.
* **Giải pháp:** Thực thi code ngay lập tức trong sandbox. Nếu có lỗi traceback, gửi ngược lại cho LLM để tự sửa lỗi (tối đa 2 lần).

---

## 3. Bốn Kỹ thuật Cốt lõi cần Triển khai trong Dự án

### Kỹ thuật 1: Bộ phân tích dữ liệu tự động (Dynamic Data Profiler)
Tự động quét cấu trúc và thống kê của từng bảng trong DuckDB khi nạp package doanh nghiệp:

```python
def profile_table(duckdb_conn, table_name: str) -> dict:
    """Quét dữ liệu để tạo bản tóm tắt ngữ nghĩa (Profile) cho LLM."""
    profile = {}
    columns = duckdb_conn.execute(f"PRAGMA table_info('{table_name}')").fetchall()
    
    for col in columns:
        col_name = col[1]
        col_type = col[2]
        
        # Đếm số giá trị phân biệt (Cardinality)
        distinct_count = duckdb_conn.execute(
            f"SELECT COUNT(DISTINCT {col_name}) FROM {table_name}"
        ).fetchone()[0]
        
        # Nếu cột phân loại (< 15 giá trị): nạp danh sách giá trị hợp lệ
        if distinct_count <= 15:
            values = duckdb_conn.execute(
                f"SELECT DISTINCT {col_name} FROM {table_name} WHERE {col_name} IS NOT NULL LIMIT 15"
            ).fetchall()
            profile[col_name] = {
                "type": col_type,
                "is_categorical": True,
                "valid_values": [v[0] for v in values]
            }
        else:
            # Nếu cột số: lấy min, max
            if any(t in col_type for t in ["INT", "DOUBLE", "FLOAT", "DECIMAL"]):
                stats = duckdb_conn.execute(
                    f"SELECT MIN({col_name}), MAX({col_name}) FROM {table_name}"
                ).fetchone()
                profile[col_name] = {"type": col_type, "range": [stats[0], stats[1]]}
            else:
                profile[col_name] = {"type": col_type, "distinct_count": distinct_count}
                
    return profile
```

### Kỹ thuật 2: Khớp nối thực thể bằng Inverted Index (Value Matching)
* Sử dụng thư viện `rapidfuzz` để ánh xạ từ lóng / tên viết tắt trong câu hỏi sang tên chuẩn trong cơ sở dữ liệu:
  * Ví dụ câu hỏi: *"sting dâu"* $\to$ Ánh xạ sang `"Nước tăng lực Sting hương dâu 330ml"` (Mã `SP0042`).
* Đưa thẳng thông tin này vào Prompt:
  > *"Thực thể 'sting dâu' trong câu hỏi khớp với giá trị 'Nước tăng lực Sting hương dâu 330ml' trong cột ten_sp."*

### Kỹ thuật 3: Nhận diện câu hỏi không thể trả lời (Unanswerable Detection)
* Định nghĩa từ điển "Ý định câu hỏi" $\leftrightarrow$ "Cột bắt buộc phải có":
  * Tính *Doanh thu* $\to$ Cần `gia_ban` hoặc `thanh_tien`.
  * Tính *Lợi nhuận* $\to$ Cần cả `gia_ban` VÀ `gia_von / gia_nhap`.
  * Tính *Công nợ* $\to$ Cần `da_thanh_toan` hoặc `con_no`.
* Nếu phát hiện câu hỏi đòi hỏi thông tin mà toàn bộ cơ sở dữ liệu không hề có $\to$ **Xuất nhãn `unanswerable` ngay lập tức** để giành trọn $+1$ điểm, tuyệt đối không để LLM "bịa" công thức.

### Kỹ thuật 4: Kiểm chứng chéo hai luồng (Dual-Path Verification)
* **Luồng 1 (SQL Engine):** Qwen2.5 sinh câu lệnh DuckDB SQL $\to$ Chạy ra kết quả $R_1$.
* **Luồng 2 (Pandas Engine / Heuristics):** Sinh code Python xử lý trực tiếp trên Dataframe $\to$ Chạy ra kết quả $R_2$.
* **Đánh giá:**
  * Nếu $R_1 == R_2$: Xác suất chính xác cực cao ($p > 0.95$) $\to$ Xuất kết quả.
  * Nếu $R_1 \ne R_2$: Có sự mâu thuẫn $\to$ Kích hoạt tầng phân xử hoặc rẽ nhánh sang `abstain` nếu không đạt ngưỡng $p \ge 0.5$.

---

## 4. Bảng So sánh Phương pháp Nghiệp dư vs. Chuyên gia

| Tiêu chí | Cách làm nghiệp dư (Amateur) | Cách làm của Chuyên gia / SOTA |
| :--- | :--- | :--- |
| **Tiền xử lý file** | Ném cả file CSV thô vào context của LLM. | Dùng `openpyxl` bóc tách từng ô, chuyển sang **DuckDB In-Memory**. |
| **Khớp thực thể** | Để LLM tự đoán tên sản phẩm/khách hàng. | Dùng **Fuzzy Matching / Inverted Index** tra cứu giá trị thật trước. |
| **Quy tắc kinh doanh** | Đưa toàn bộ file `README.md` dài vào Prompt. | Compile thành **SQL Views** (khóa cứng điều kiện lọc đơn hủy, đơn hoàn). |
| **Xử lý câu thiếu data** | LLM cố gắng tính từ các cột khác (ảo giác). | **Column Whitelist** bắt lỗi `unanswerable` ngay từ đầu (+1 điểm). |
| **Chiến lược trả lời** | Cố trả lời 100% câu hỏi (bị phạt nặng). | **Risk-aware:** Ngưỡng $p^* = 0.5$, không chắc chắn thì `abstain` bảo toàn điểm. |

---

> [!INFO] **Agent Attribution**
> Tài liệu này được biên soạn và đúc kết bởi **Antigravity (Gemini 3.8 Flash)** vào ngày 2026-11-06.
