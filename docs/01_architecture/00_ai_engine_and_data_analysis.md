---
id: "00_ai_engine_and_data_analysis"
title: "Thiết kế Kiến trúc Hệ thống, AI Engine & Quy trình Phân tích Dữ liệu"
category: "architecture"
status: "approved"
last_updated: "2026-11-06"
author: "Antigravity"
model: "Gemini 3.8 Flash"
role: "Lead Assistant / System Architect"
source_ref: "Workspace Architecture Consultation"
tags:
  - architecture
  - vllm
  - qwen2.5-coder
  - duckdb
  - data_analysis
  - pipeline
  - zalo_ai_challenge
---

# Thiết kế Kiến trúc Hệ thống, AI Engine & Quy trình Phân tích Dữ liệu (DataMate)

Tài liệu này đặc tả toàn bộ bộ công nghệ cốt lõi (Tech Stack), kiến trúc suy luận AI Engine và quy trình 2 giai đoạn phân tích dữ liệu bảng tính SME tiếng Việt cho cuộc thi Zalo AI Challenge 2026.

---

## 1. Mục tiêu (Objective)
Xây dựng một hệ thống AI Agent hoàn toàn offline, khép kín trong Docker container, có khả năng:
1. Tự động làm sạch và nạp dữ liệu bảng tính phân mảnh (`.csv`, `.xlsx`, `.sqlite`) của doanh nghiệp vừa và nhỏ (SME) vào bộ nhớ.
2. Trích xuất quy tắc nghiệp vụ từ `README.md` thành các SQL Views chuẩn hóa.
3. Chuyển đổi câu hỏi tiếng Việt tự nhiên thành câu truy vấn SQL chính xác và thực thi với tốc độ mili-giây.
4. Ra quyết định trung thực: trả lời đúng ($+1$), từ chối khi không chắc chắn ($0$) và phát hiện câu không thể trả lời (`unanswerable`).

---

## 2. Bối cảnh & Ràng buộc kỹ thuật (Context & Constraints)
* **Hạ tầng kiểm thử của BTC:** $2 \times$ NVIDIA RTX 5090 (32GB VRAM mỗi card = 64GB VRAM total), 512GB RAM, yêu cầu CUDA $\ge 12.8$.
* **Môi trường thực thi:** Docker container, ngắt hoàn toàn kết nối mạng (`--network none`), dữ liệu test được mount read-only tại `/data`.
* **Giới hạn thời gian:** Tối đa 6 giờ cho toàn bộ Private Test set (bao gồm cả nạp mô hình và inference).
* **Giới hạn mô hình:** Tổng số tham số của tất cả các mô hình lúc inference $\le 15$ tỷ tham số (15B params).
* **Hàm điểm số (Penalized Accuracy):** Đúng $+1$, Bỏ qua / Abstain $0$, Sai $-1$. Ngưỡng quyết định tối ưu lý thuyết là $p^* = 0.5$.

---

## 3. Lựa chọn AI Engine & Framework (Core Tech Stack)

```mermaid
flowchart LR
    subgraph SERVING["1. AI INFERENCE ENGINE"]
        A["vLLM Engine<br>(CUDA >= 12.8, Tensor Parallel = 2)"]
        M["Model: Qwen2.5-Coder-14B-Instruct<br>(<= 15B params, SOTA SQL & Code)"]
    end

    subgraph ENGINE["2. DATA ENGINE"]
        D["DuckDB In-Memory<br>(Tận dụng 512GB RAM, Sub-second OLAP)"]
    end

    subgraph ORCHESTRATION["3. FRAMEWORK"]
        P["Custom Python State Machine<br>(Nhẹ, 0 lỗi phụ thuộc, kiểm soát exception 100%)"]
    end

    A --- M
    M --> P
    P --> D
```

| Thành phần | Công nghệ lựa chọn | Lý do sống còn trong cuộc thi |
| :--- | :--- | :--- |
| **AI Inference Engine** | **vLLM** *(CUDA $\ge 12.8$)* | Được BTC khuyến nghị trong Rule 7. Hỗ trợ chip Blackwell RTX 5090, PagedAttention cho tốc độ sinh token cực đại, hỗ trợ `tensor_parallel_size=2` trên 2 GPU. |
| **Mô hình ngôn ngữ (LLM)** | **Qwen2.5-Coder-14B-Instruct** | Nằm trong ngưỡng 15B. Đây là mô hình mã nguồn mở mạnh nhất hiện nay về khả năng sinh mã SQL, Python và suy luận bảng biểu. |
| **Data Engine** | **DuckDB** | In-process OLAP database chạy thẳng trong bộ nhớ Python. Quét hàng trăm ngàn dòng trong RAM 512GB chỉ mất 1–3 mili-giây, không cần cài đặt server. |
| **Agent Framework** | **Custom Python Pipeline** | Tránh rủi ro lỗi phụ thuộc mạng của LangChain/Airflow. Quản lý luồng bằng State Machine thuần giúp kiểm soát 100% thời gian và xử lý lỗi chặt chẽ. |

---

## 4. Quy trình Phân tích Dữ liệu 2 Giai đoạn (Data Analysis Pipeline)

```mermaid
flowchart TD
    subgraph G1["GIAI ĐOẠN 1: PHÂN TÍCH DOANH NGHIỆP (Chạy 1 lần duy nhất cho mỗi Shop)"]
        A["File Package (.xlsx, .csv, .sqlite)"] --> B["Bóc tách cấu trúc: openpyxl<br>(Header depth H, Merge density d)"]
        B --> C["Làm sạch kiểu & Nạp vào DuckDB<br>(Tiền VND, Ngày ISO, Unicode NFC)"]
        D["README.md"] --> E["LLM phân tích Business Rules<br>(Quy tắc tính doanh thu, đơn hoàn, đơn hủy)"]
        E --> F["Tạo các SQL Views chuẩn hóa<br>(v_don_hang_hop_le, v_doanh_thu)"]
        C --> G["Lập chỉ mục thực thể Entity Index<br>(Tên sản phẩm, mã SKU, tên khách)"]
    end

    subgraph G2["GIAI ĐOẠN 2: PHÂN TÍCH TỪNG CÂU HỎI (Per-Question Execution)"]
        Q["Câu hỏi + as_of_date"] --> T["1. Dịch thời gian tương đối<br>'tuần rồi' -> khoảng ngày cụ thể"]
        T --> ENT["2. Fuzzy Match thực thể<br>'sting dâu' -> 'SP0021'"]
        ENT --> CHK{"3. Data có đủ trả lời không?"}
        CHK -->|Thiếu cột quan trọng| U["Trả về: unanswerable (+1 điểm)"]
        CHK -->|Đủ dữ liệu| SQL["4. vLLM sinh DuckDB SQL<br>(SELECT-only trên Views)"]
        SQL --> RUN["5. DuckDB thực thi query"]
        RUN --> VER["6. Kiểm tra & Verify độ tự tin"]
        VER -->|Thành công p >= 0.5| OUT["Xuất kết quả đúng format"]
        VER -->|Lỗi / Không chắc chắn p < 0.5| ABS["Trả về: abstain (0 điểm)"]
    end

    F --> RUN
    G --> ENT
```

---

## 5. Chi tiết triển khai từng bước kỹ thuật

### Bước 1: Quét cấu trúc bảng bằng `openpyxl` (Cell-level Profiling)
* Không dùng `pandas.read_excel` để tránh mất ô gộp (merged cells) và định dạng gốc (`number_format`).
* Thuật toán SQuARE:
  * Đo mật độ ô gộp: $d = \frac{\text{số ô merge}}{\text{tổng số ô header}}$.
  * Đo độ sâu tiêu đề: $H$ (Header depth).
  * Nếu $H \ge 2$ hoặc $d \ge 0.10$: Lan truyền header path (ví dụ: `Doanh thu > Năm 2024 > Quý 3`).
* Nhận diện và tách bỏ các dòng tổng cộng ("Tổng cộng", "Grand Total", "Cộng tiền hàng") trước khi nạp vào DuckDB.

### Bước 2: Chuẩn hóa kiểu dữ liệu số học & ngày tháng Việt Nam
* **Số tiền & Đơn vị tính:**
  * Regex xử lý: `1.500.000`, `1,500,000`, `1.5 tr`, `500k`, `100.000 đ` $\to$ chuyển thành `DOUBLE`.
  * Số âm kế toán: `(1.234)` $\to$ `-1234.0`.
  * Tỷ lệ phần trăm: `0.1` dạng `%` $\to$ `10.0`.
* **Ngày tháng:** Ép tất cả các định dạng (`dd/mm/yyyy`, `yyyy-mm-dd`, Excel integer timestamp `45xxx`) về chuẩn ISO `yyyy-mm-dd`.
* **Văn bản:** Chuẩn hóa `Unicode NFC`, viết thường, loại bỏ ký tự lạ, giữ nguyên dấu tiếng Việt.

### Bước 3: Biên dịch `README.md` thành SQL Views (Semantic Layer)
* LLM đọc `README.md` và sinh ra cấu hình JSON chứa quy tắc kinh doanh.
* Tự động sinh SQL View để "khóa cứng" điều kiện lọc mặc định, tránh 55% lỗi lọc sai (`WRONG_FILTER`):
  ```sql
  CREATE VIEW v_don_hang_hop_le AS 
  SELECT *, ((so_luong * don_gia) - COALESCE(chiet_khau, 0)) AS doanh_thu_thuan 
  FROM raw_orders 
  WHERE trang_thai = 'Thành công' AND ngay_huy IS NULL;
  ```

### Bước 4: Khớp nối thực thể mờ (Entity Disambiguation)
* Dùng `rapidfuzz` tạo chỉ mục in-memory từ các cột danh từ riêng (tên sản phẩm, mã SKU, tên khách hàng).
* Dịch tiếng Việt lóng/viết tắt từ câu hỏi sang mã chuẩn trong cơ sở dữ liệu trước khi sinh SQL.

### Bước 5: Vòng lặp tự sửa lỗi & Quyết định Abstain (Self-Repair Loop)
* Cho phép mô hình thử lại tối đa 2 lần nếu câu lệnh SQL gặp lỗi thực thi.
* Nếu sau 2 lần vẫn lỗi, hoặc kết quả rỗng đối với câu hỏi vô lý $\to$ Rẽ sang nhãn `abstain` để bảo toàn $0$ điểm thay vì bị phạt $-1$.

---

## 6. Checklist nghiệm thu triển khai (Acceptance Criteria)
- [ ] Cài đặt môi trường vLLM với CUDA $\ge 12.8$ trên GPU RTX 5090.
- [ ] Viết module đọc file Excel bằng `openpyxl` bóc tách được `number_format` và unmerge cell.
- [ ] Module chuẩn hóa tiền tệ/ngày tháng tiếng Việt chạy đúng trên bộ test mẫu.
- [ ] DuckDB In-Memory nạp thành công 1 business mẫu trong thời gian $< 1$ giây.
- [ ] Pipeline sinh SQL và thực thi trả về đúng định dạng JSONL theo quy định chấm thi.

---

> [!INFO] **Agent Attribution**
> Tài liệu này được thiết kế và biên soạn bởi **Antigravity (Gemini 3.8 Flash)** vào ngày 2026-11-06.
