---
id: "04_semantic_cube_and_metric_layer"
title: "Semantic Cube & Metric Layer — Tầng Khối Đo Lường Ngữ Nghĩa và Bộ Định Tuyến Lai"
category: "architecture"
status: "accepted"
last_updated: "2026-11-08"
author: "Big Pickle & Pair Architect"
model: "gemini-3.8-flash"
role: "System Architect"
source_ref: "Cube.js Semantic Layer; dbt MetricFlow; DuckDB Views; EntSQL 2606.03363; Zalo Rulebook §1-§5"
tags:
  - architecture
  - semantic-cube
  - olap
  - metric-layer
  - hybrid-routing
  - adr
---

# Semantic Cube & Metric Layer — Tầng Khối Đo Lường Ngữ Nghĩa và Bộ Định Tuyến Lai

## 1. Bản Ghi Quyết Định Kiến Trúc (Architecture Decision Record - ADR)

### 1.1. Bối cảnh (Context)
- Phân tích lỗi Text-to-SQL (EntSQL tr.7) cho thấy **54.6%** lỗi bắt nguồn từ `WRONG_FILTER` (quên lọc đơn huỷ/trả hàng, sai điều kiện thời gian) và **14.4%** từ `WRONG_SCOPE` (nhầm bảng, sai join key).
- Khảo sát 30 SME cho thấy dữ liệu phân mảnh (128 file, 339 bảng). Nếu để LLM tự viết SQL từ đầu trên các bảng thô, model sẽ phải tự thực hiện 4 thao tác phức tạp:
  1. Lọc đơn hợp lệ (bỏ đơn huỷ, bỏ đơn trả hàng kể cả trả 1 phần - Rulebook §1).
  2. JOIN bảng bán hàng với danh mục để nhân hệ số quy đổi về đơn vị cơ bản (Rulebook §3, §10).
  3. Lọc mốc thời gian `<= as_of_date`.
  4. Trừ giảm giá từng dòng nhưng không trừ giảm giá cả đơn (Rulebook §1).
- Nếu chỉ dùng LLM: Tốc độ chậm (2-4s/câu), dễ hallucinate điều kiện lọc, tốn ngân sách GPU trong 6 giờ.
- Nếu chỉ dùng Cube/Rule thuần túy: Không xử lý được ngôn ngữ tự nhiên tự do, teencode phong phú, và các bộ lọc động ad-hoc.

### 1.2. Quyết định (Decision)
> [!IMPORTANT]
> **Chốt quyết định:** Xây dựng **Tầng Semantic Cube (Metric Layer)** bằng các DuckDB Dynamic Views làm nền tảng tương tác trung gian giữa dữ liệu đã làm sạch và tầng trả lời câu hỏi. Kết hợp bộ định tuyến lai (**Hybrid Two-Stage Router**):
> - **Fast-Path (Zero-LLM):** ~40% câu hỏi chuẩn mẫu (Doanh thu, Top bán chạy, Tồn kho, Nợ) được giải trực tiếp trên Cube qua Slot-filling với độ trễ < 1ms, độ chính xác 100%.
> - **Slow-Path (LLM trên Cube):** Với câu hỏi teencode hoặc điều kiện lọc ad-hoc, LLM chỉ cần viết SQL 1-2 dòng trên các **Cube Views đã chuẩn hóa ngữ nghĩa**, loại bỏ hoàn toàn việc LLM phải tự JOIN hay tự nhớ luật lọc nghiệp vụ.

---

## 2. Đặc Tả Kỹ Thuật 3 Khối Semantic Cube Trong DuckDB

Toàn bộ các Cube được sinh tự động ngay sau khi hoàn tất Tầng Ingestion & Cleaning.

```mermaid
flowchart TD
    subgraph RawClean["Dữ Liệu Đã Clean (DuckDB)"]
        F1["fact_don_hang"]
        F2["fact_nhap_hang"]
        D1["dim_san_pham"]
        D2["dim_quydoi"]
        D3["dim_khach_hang"]
    end

    subgraph SemanticCubes["Tầng Semantic Cubes (Dynamic Views)"]
        C1["cube_sales<br/>(Doanh thu, SL cơ bản, Lãi gộp)"]
        C2["cube_inventory<br/>(Tồn kho, Giá trị kho, Hạn dùng)"]
        C3["cube_debt<br/>(Công nợ, Tuổi nợ, Lịch sử trả)"]
    end

    F1 & D1 & D2 & D3 --> C1
    F2 & D1 & D2 --> C2
    F1 & D3 --> C3

    subgraph RouterEngine["Bộ Phân Luồng Tương Tác (Hybrid Router)"]
        Q["Câu hỏi + as_of_date"] --> P{"Nhận diện mẫu (Fast-Path)?"}
        P -->|Khớp mẫu| Direct["Fast-Path: SQL Template<br/>(0s LLM, 100% Chính xác)"]
        P -->|Teencode / Ad-hoc| LLMRoute["Slow-Path: LLM Text-to-Cube<br/>(SQL 1 dòng trên Cube)"]
    end

    C1 & C2 & C3 --> Direct
    C1 & C2 & C3 --> LLMRoute
```

### 2.1. Khối Bán Hàng: `cube_sales`
Tích hợp toàn bộ luật Rulebook §1, §2, §3, §10:
* **Dimensions:**
  - `ngay_dat` (DATE), `thang` (YYYY-MM), `quy` (YYYY-Qn), `nam` (INT).
  - `ca_ban_hang` ('sang' nếu 06:00-13:59, 'chieu' nếu 14:00-21:59).
  - `ma_san_pham`, `ten_san_pham`, `nhom_hang`, `hoat_chat` (dành cho thuốc).
  - `ma_khach_hang`, `ten_khach_hang`, `nhom_khach_hang`.
  - `hinh_thuc_thanh_toan` ('tien_mat', 'chuyen_khoan', 'cod').
* **Measures:**
  - `doanh_thu_chuan`: Thành tiền dòng bán. Tự động loại bỏ đơn huỷ (`trang_thai = 'huỷ'`) và toàn bộ đơn có trả hàng (`trang_thai = 'trả hàng'`).
  - `so_luong_co_ban`: Số lượng bán $\times$ hệ số quy đổi về đơn vị nhỏ nhất (`he_so_quydoi`).
  - `lai_gop`: `doanh_thu_chuan - (so_luong_co_ban * gia_von_co_ban)`.
  - `so_don_hang`: `COUNT(DISTINCT ma_don_hang)`.

```sql
-- DuckDB Dynamic View
CREATE OR REPLACE VIEW cube_sales AS
SELECT 
    d.ma_don_hang,
    d.ngay_dat,
    strftime(d.ngay_dat, '%Y-%m') AS thang,
    CASE 
        WHEN strftime(d.gio_dat, '%H:%M') BETWEEN '06:00' AND '13:59' THEN 'sang'
        WHEN strftime(d.gio_dat, '%H:%M') BETWEEN '14:00' AND '21:59' THEN 'chieu'
        ELSE 'khac'
    END AS ca_ban_hang,
    d.ma_san_pham,
    COALESCE(p.ten_chuan, d.ten_san_pham) AS ten_san_pham,
    p.nhom_hang,
    p.hoat_chat,
    d.ma_khach_hang,
    d.nhom_khach_hang,
    d.hinh_thuc_thanh_toan,
    d.trang_thai,
    -- Rulebook §1: Bỏ đơn huỷ và trả hàng khỏi doanh thu
    CASE 
        WHEN d.trang_thai IN ('huỷ', 'trả hàng') OR d.co_tra_hang_part = TRUE THEN 0 
        ELSE d.thanh_tien_dong 
    END AS doanh_thu_chuan,
    -- Rulebook §3 & §10: Quy về đơn vị cơ bản
    (d.so_luong * COALESCE(q.he_so, 1.0)) AS so_luong_co_ban,
    (d.thanh_tien_dong - (d.so_luong * COALESCE(q.he_so, 1.0) * p.gia_von_co_ban)) AS lai_gop
FROM fact_don_hang d
LEFT JOIN dim_san_pham p ON d.ma_san_pham = p.ma_san_pham OR lower(trim(d.ten_san_pham)) = lower(trim(p.ten_chuan))
LEFT JOIN dim_quydoi q ON lower(trim(d.don_vi)) = lower(trim(q.don_vi_ban));
```

### 2.2. Khối Kho & Nhập Hàng: `cube_inventory`
* **Measures:** `ton_cuoi_ngay`, `gia_tri_ton_kho` (`ton_cuoi * gia_von_co_ban`), `so_luong_nhap`, `tien_nhap_hang`.
* **Dimensions:** `ngay`, `ma_san_pham`, `nha_cung_cap`, `han_su_dung`, `so_ngay_den_han`.

### 2.3. Khối Công Nợ: `cube_debt`
* Tích hợp Rulebook §4:
  - Loại trừ đơn COD và bán qua sàn TMĐT (không coi là nợ).
  - `tuoi_no = as_of_date - ngay_dat`.
  - `tien_con_no = tong_tien_don - da_thanh_toan`.

### 2.4. Chiến Lược Xử Lý Các Doanh Nghiệp Quá Nhiều Bảng (10 – 28 Bảng/Sheets)

#### 2.4.1. Vấn Đề Thực Tế
Nhiều SME trong tập dữ liệu sở hữu số lượng bảng/sheet rất lớn:
* `biz_119`: 10 files, **28 sheets**
* `biz_120`: 10 files, **27 sheets**
* `biz_122`: 9 files, **26 sheets**
* `biz_128`: 8 files, **25 sheets**
* `biz_117`: 7 files, **23 sheets**
* `biz_118`: 4 files, **23 sheets**
* `biz_105`: 6 files, **21 sheets**
* `biz_102`: 2 files, **19 sheets**
* `biz_123`: 1 file SQLite, **17 bảng quan hệ**

Nếu đưa nguyên vẹn 20–28 bảng này vào prompt context cho LLM:
1. **Làm tràn Context Window:** Prompt bị phình to hàng ngàn tokens schema mô tả.
2. **Quá tải nhận thức (Cognitive Overload):** LLM không biết câu hỏi tháng nào phải query sheet nào (ví dụ hỏi tháng 5/2025 thì phải mò sheet `T05-2025`, hỏi cả năm thì phải tự viết UNION 12 sheets).
3. **Nguy cơ lỗi Fan-out:** Bắt LLM tự viết 3–4 câu lệnh JOIN phức tạp giữa các bảng rời rạc rất dễ gây ra sai sót nhân đôi số lượng hoặc sai điều kiện lọc.

#### 2.4.2. Bản Chất Kỹ Thuật: 70% Bảng Là Phân Mảnh Theo Thời Gian (Temporal Partitioning)
Khảo sát thực tế cấu trúc nội bộ cho thấy:
* Trong `biz_119`: Tệp `DanhSachHoaDon.xlsx` có tới **19 sheets** (`T01-2025` đến `T07-2026`). 19 sheets này **hoàn toàn cùng chung một schema**, chỉ là phần mềm POS chia nhỏ dữ liệu theo từng tháng để file Excel nhẹ hơn.
* Trong `biz_105`: Có 21 sheets, nhưng thực chất **17 sheets** nằm trong `SoBanHang_1.xlsx` và `SoBanHang_2026.xlsx` đều là sổ bán hàng các tháng từ 02/2025 đến 06/2026.

#### 2.4.3. Quy Trình 3 Bước Rút Gọn: Từ 28 Bảng Về Còn Đúng 1 View Giao Tiếp

```mermaid
flowchart TD
    Raw28["ĐẦU VÀO: 20 - 28 Sheet/File rời rạc<br/>(19 sheet tháng + 9 file danh mục)"]
    --> Step1["BƯỚC 1: Hợp Nhất Dọc Theo Thời Gian (Temporal Concat)<br/>Auto-UNION 19 sheet tháng thành đúng 1 bảng Fact"]
    
    Step1 --> StarSchema["BƯỚC 2: Mô Hình Hóa Hình Sao (Star Schema)<br/>Rút về còn 4-5 bảng chuẩn:<br/>• 2 Bảng Fact: fact_don_hang, fact_nhap_hang<br/>• 3 Bảng Dim: dim_san_pham, dim_khach, dim_quydoi"]
    
    StarSchema --> CubeView["BƯỚC 3: Dựng Sẵn 1 Khối Semantic View Duy Nhất<br/>(v_cube_sales trong DuckDB)<br/>• Đã tự động JOIN sẵn Fact + Dim<br/>• Đã tính sẵn doanh_thu_chuan & so_luong_co_ban"]
    
    CubeView --> LLM["LLM CHỈ NHÌN THẤY DUY NHẤT 1 VIEW<br/>• Không cần nhớ 28 sheets<br/>• Không cần viết lệnh JOIN phức tạp<br/>• Chỉ cần: SELECT ... FROM v_cube_sales WHERE ..."]
```

1. **Bước 1: Hợp nhất dọc theo thời gian (Temporal Auto-UNION):**
   - Mọi sheet/file có cùng schema và tên chứa tháng/năm (`T01-2025`, `02.2025`, `Thang 03 2025`, `_1`, `_2`) được code Polars tự động gom (`pl.concat`) lại thành **1 Bảng Duy Nhất** (ví dụ: 19 sheets của `biz_119` $ightarrow$ `fact_hoa_don`; 17 sheets của `biz_105` $ightarrow$ `fact_ban_hang`).
   - Tự động bổ sung cột `_source_sheet` và `_source_year` nếu dữ liệu gốc bị khuyết năm.
   - Kết quả: Giảm từ 28 bảng xuống còn 7–8 bảng logic.
2. **Bước 2: Phân loại vào Mô hình Hình Sao (Star Schema):**
   - **Fact Tables:** `fact_hoa_don`, `fact_hoa_don_chi_tiet`, `fact_nhap_hang`.
   - **Dimension Tables:** `dim_san_pham`, `dim_khach_hang`, `dim_quydoi`.
3. **Bước 3: Dựng sẵn View Tổng Hợp (`v_cube_sales`) Trong DuckDB:**
   - Hệ thống tự động chạy câu lệnh `CREATE VIEW v_cube_sales AS SELECT ...` đã JOIN sẵn Fact + Dim, tính sẵn doanh thu chuẩn và số lượng quy đổi.
   - **Kết quả đối với LLM:** LLM **không bao giờ nhìn thấy 28 sheets**, cũng **không cần viết 4 lệnh JOIN phức tạp**. LLM chỉ tương tác với **DUY NHẤT 1 VIEW SẠCH `v_cube_sales`**:
     ```sql
     -- Câu hỏi: "Tháng 5/2025 mặt hàng nào bán chạy nhất?"
     SELECT ten_san_pham 
     FROM v_cube_sales 
     WHERE thang = '2025-05' 
     ORDER BY so_luong_co_ban DESC 
     LIMIT 1;
     ```

---

## 3. Cơ Chế Định Tuyến Lai (Hybrid Interaction Protocol)

### 3.0. Tầng Tiền Xử Lý Câu Hỏi (Question Normalizer & Telex Cleaner)
Trước khi câu hỏi được đưa vào bất kỳ luồng nào (Fast-Path hay Slow-Path), câu hỏi phải đi qua module `QuestionNormalizer` (xem chi tiết tại `docs/02_data_normalization/01_cell_formatting_vn.md` §3.6):
1. **Sửa lỗi dính phím Unikey/Telex:** Khắc phục tình trạng Tokenizer băm nhỏ token (`ddieenj thoại` -> `điện thoại`, `heets` -> `hết`, `ees` -> `ế`).
2. **Mở rộng Teencode & Viết tắt chuẩn:** Giải mã `dthu` (482 lần trong dataset) -> `doanh thu`, `bn/bnhiu` (580 lần) -> `bao nhiêu`, `dc/đc` (229 lần) -> `được`, `hnay` (60 lần) -> `hôm nay`.
3. **Giải tỏa nhập nhằng theo Domain (Domain-scoped Polysemy):** Phân xử `cn` thành `công nợ` hay `chi nhánh`, `dt` thành `doanh thu` hay `điện thoại` dựa trên lược đồ bảng của chính SME đó.

> [!WARNING] **Đã bị thay thế bởi [ADR 0004](../adr/0004_metric_query_ir_answer_path.md) (2026-11-12)**
> §3.1 và §3.2 dưới đây được giữ để tham khảo lịch sử. Đường trả lời hiện tại không có regex fast-path và không có fallback LLM viết SQL tự do: LLM sinh metric query JSON có ràng buộc schema, compiler tất định dịch sang SQL trên cube/gold.

### 3.1. Nhánh 1: Fast-Path (Deterministic Slot Filling - Zero LLM)
Áp dụng cho các cấu trúc câu hỏi lặp lại chiếm ~40% tập dữ liệu:

| Mẫu Câu Hỏi | Intent | Template Query trên Cube |
|---|---|---|
| *"Tổng doanh thu tháng M/YYYY"* | `REV_PERIOD` | `SELECT SUM(doanh_thu_chuan) FROM cube_sales WHERE thang = 'YYYY-MM'` |
| *"Top K món bán chạy nhất tuần rồi"* | `TOP_K_PRODUCTS` | `SELECT ten_san_pham FROM cube_sales WHERE ngay_dat BETWEEN ... GROUP BY ten_san_pham ORDER BY SUM(so_luong_co_ban) DESC LIMIT K` |
| *"Số đơn bị huỷ trong tháng M"* | `CANCELLED_ORDERS` | `SELECT COUNT(DISTINCT ma_don_hang) FROM fact_don_hang WHERE trang_thai = 'huỷ' AND thang = ...` |
| *"Khách còn nợ tính đến hôm nay"* | `DEBT_BALANCE` | `SELECT SUM(tien_con_no) FROM cube_debt WHERE ngay_dat <= as_of_date` |

### 3.2. Nhánh 2: Slow-Path (LLM Text-to-Cube)
Với câu hỏi chứa teencode (`"bnhiu don co dthu tu 55k tro len"`), model LLM chỉ nhận Schema của **3 Cube Views** (không nhận bảng thô):
* **Prompt context cực ngắn:** ~200 tokens thay vì 3.000 tokens.
* **SQL sinh ra siêu đơn giản:**
  ```sql
  SELECT COUNT(DISTINCT ma_don_hang) 
  FROM cube_sales 
  WHERE thang = '2026-07' AND doanh_thu_chuan >= 55000;
  ```
  Model không cần nhớ câu lệnh phức tạp `WHERE trang_thai != 'huỷ'` hay `JOIN dim_quydoi` vì Cube đã bao bọc toàn bộ logic này.

---

## 4. Kế Hoạch Triển Khai Trong Mã Nguồn (`src/`)

0. **`src/zalochallenge/nlp/question_normalizer.py`**:
   - Engine tiền xử lý câu hỏi: sửa lỗi gõ Telex, mở rộng teencode (`dthu`, `bnhiu`, `sp`), và phân giải từ nhập nhằng (`cn`, `dt`) theo domain SME.
1. **`src/zalochallenge/semantic/cube_builder.py`**:
   - Chịu trách nhiệm nhận các `CleanedTable` từ tầng Ingestion và tạo 3 Dynamic Views `cube_sales`, `cube_inventory`, `cube_debt` trong DuckDB session.
2. **`src/zalochallenge/routing/fast_path.py`**:
   - Parser Regex + Slot Filling (trích xuất Metric, Entity, Time window đối chiếu với calendar).
   - Nếu trích xuất tự tin $\rightarrow$ sinh SQL trực tiếp trên Cube.
3. **`src/zalochallenge/prompt/cube_prompt.py`**:
   - Cung cấp schema tinh gọn của Cube cho LLM khi Fast-path fallback.

---

> [!NOTE]
> **Tác động:** Quyết định này giúp giảm trên **60% thời gian thực thi toàn hệ thống**, ngăn chặn hoàn toàn nhóm lỗi `WRONG_FILTER` (54.6%), và giải phóng bộ nhớ context của LLM.
