# 🏆 Zalo AI Challenge — DataMate
> **Hệ thống AI Agent Hỏi – Đáp Dữ liệu Bảng Kế toán Bán lẻ cho Doanh nghiệp Vừa & Nhỏ (SMEs)**

---

## 📌 1. Giới thiệu Tổng quan (Project Overview)

Dự án này là giải pháp toàn diện cho bài toán **DataMate (Zalo AI Challenge)**: Xây dựng hệ thống Agent thông minh có khả năng truy vấn, phân tích và trả lời chính xác các câu hỏi nghiệp vụ tài chính, bán hàng, tồn kho từ dữ liệu bảng kế toán thực tế của **30 doanh nghiệp (SMEs)** tại Việt Nam (gần 4 triệu dòng dữ liệu thô dạng Excel `.xlsx`, `.csv`, và SQLite `.sqlite`).

### Mục tiêu Cốt lõi:
- **Chuẩn hóa & Bảo toàn Dữ liệu**: Khắc phục triệt để các đặc thù của kế toán bán lẻ Việt Nam (ô gộp, dòng tổng cộng, đơn vị bán lẻ đa dạng, số âm ngoặc đơn).
- **Ngăn chặn Mất Dữ liệu**: Loại bỏ nguy cơ lọc nhầm giao dịch thật (Zero False-Positive Drops) và đảm bảo không biến số lượng hợp lệ thành `NaN`.
- **Tối ưu Thang điểm Chấm ($PA$)**: Tối đa hóa điểm kỳ vọng có dấu theo thang điểm phạt:
  $$PA = \frac{\text{Correct} - \text{Wrong}}{N}$$
  *(Đúng: +1, Sai: -1, Từ chối trả lời `abstain`: 0)*.

---

## 🗂️ 2. Sơ đồ Thư mục Dự án (Project Directory Map)

Để dễ dàng điều hướng và tra cứu, toàn bộ cấu trúc dự án được phân bổ rõ ràng như sau:

```text
E:\Competitions\ZaloChallenge\
├── README.md                      # [Bạn đang ở đây] Bản đồ dự án & Hướng dẫn tra cứu nhanh
├── PROJECT.md                     # Đặc tả kỹ thuật và lộ trình thực thi các Milestone
├── pyproject.toml                 # Khai báo cấu hình dự án & dependencies (Polars, DuckDB...)
│
├── data/                          # Dữ liệu thô của 30 doanh nghiệp SME (.xlsx, .csv, .sqlite)
│
├── notebook/                      # Sổ tay Jupyter phục vụ phân tích & trực quan hóa
│   ├── 01_explore_and_visualize.ipynb
│   ├── 02_deep_dive_train_data.ipynb
│   ├── 03_csv_and_sql_deep_dive.ipynb
│   ├── 04_data_cleaning_pipeline.ipynb
│   └── 05_visualize_before_after_cleaning.ipynb   ⭐ [XEM TẠI ĐÂY] Trực quan hóa trước/sau làm sạch
│
├── src/zalochallenge/             # Mã nguồn cốt lõi của toàn bộ hệ thống
│   ├── core/                      # Định nghĩa cấu hình, kiểu dữ liệu, và Abstain Framework
│   ├── ingestion/                 # Pipeline tiền xử lý, bóc tách header và chuẩn hóa tiếng Việt
│   │   ├── cleaner.py             ⭐ Sửa lỗi lọc dòng, logic Polars, bảo vệ dòng giao dịch
│   │   ├── vn_normalizer.py       ⭐ Từ điển đơn vị tiếng Việt, bóc tách số lượng, parse ngày
│   │   ├── header_detector.py     # Nhận diện dòng tiêu đề bảng và offset
│   │   └── census.py              # Thống kê tổng quan cấu trúc file/sheet
│   ├── semantic/                  # Tầng ngữ nghĩa: phân loại bảng, DuckDB cubes, entity resolution
│   │   ├── table_classifier.py    # Phân loại bảng (Sales Fact vs Sheet Báo cáo tổng hợp)
│   │   ├── cube_builder.py        # Dựng Semantic Views (cube_sales, cube_inventory)
│   │   ├── temporal_unifier.py    # Gộp các sheet chia theo tháng (T01, T02...)
│   │   └── entity_resolver.py     # Chuẩn hóa tên sản phẩm, từ điển viết tắt & biệt danh
│   ├── storage/                   # Quản lý kết nối DuckDB và lưu trữ bảng phẳng
│   └── testing/                   # Bộ công cụ kiểm định & kiểm toán chất lượng dữ liệu tự động
│       ├── invariants.py          # Các luật kiểm tra bất biến (Zero NaN, Mass conservation)
│       ├── data_auditor.py        # Engine kiểm toán dữ liệu trước và sau tiền xử lý
│       └── reporting.py           # Bộ sinh báo cáo Markdown & JSON tự động
│
├── docs/                          # Kho tài liệu kỹ thuật, kiến trúc và báo cáo điều tra
│   ├── 01_architecture/           # Thiết kế kiến trúc tổng thể, Abstain Framework, Semantic Cube
│   ├── 02_data_normalization/     # Quy chuẩn làm sạch, chuẩn hóa ngày tháng, cell formatting
│   │   └── 05_advanced_data_integrity_and_edge_cases.md ⭐ [XEM TẠI ĐÂY] Đặc tả 6 vùng rủi ro
│   ├── investigation_quantity_parsing_nan.md            ⭐ [BÁO CÁO 1] Điều tra lỗi mất số lượng
│   └── audit_raw_filtering_false_positives.md           ⭐ [BÁO CÁO 2] Kiểm toán lọc nhầm 384k dòng
│
├── log/                           # Nhật ký hệ thống & Báo cáo kết quả kiểm toán thực tế
│   ├── data_quality_report.md     ⭐ [BÁO CÁO TỔNG THỂ] Kết quả kiểm định trên toàn bộ 30 SME
│   └── data_quality_report.json   # Kết quả kiểm toán định dạng máy đọc (JSON)
│
├── scripts/                       # Các công cụ dòng lệnh (CLI utilities)
│   └── audit_cleaning_quality.py  ⭐ [CLI] Chạy kiểm định chất lượng làm sạch dữ liệu tự động
│
└── tests/                         # Hệ thống kiểm thử tự động (70/70 Tests PASS 100%)
    ├── test_e2e_requirements.py           # Kiểm thử E2E 4 tầng các yêu cầu bảo toàn dữ liệu
    ├── test_advanced_integrity_suite.py   # Kiểm thử chuyên biệt 6 vùng rủi ro ngữ nghĩa nâng cao
    ├── test_adversarial_m2.py             # Kiểm thử biên đối kháng (Adversarial stress-test)
    ├── test_data_quality_suite.py         # Kiểm thử hệ thống kiểm định invariants
    ├── test_semantic_cube.py              # Kiểm thử tầng ngữ nghĩa và hợp nhất bảng theo thời gian
    └── test_duckdb_execution.py           # Kiểm thử truy vấn phân tích SQL trên DuckDB
```

---

## 🎯 3. Hướng dẫn Giải thích cho Bạn bè / Team (Teammate Presentation Guide)

Khi cần trình bày dự án hoặc giải thích cho bạn bè/đồng đội về những gì đã làm, bạn có thể mở lần lượt các file theo **kịch bản 6 bước** dưới đây:

### 📍 Bước 1: Chỉ ra vấn đề ban đầu (The Bug)
- **Mở file notebook**: [`notebook/05_visualize_before_after_cleaning.ipynb`](notebook/05_visualize_before_after_cleaning.ipynb)
- **Giải thích cho bạn**:
  > *"Trước đây, khi chạy tiền xử lý dữ liệu của `biz_107` (Case số 3 trong notebook này), dòng số 7 là mặt hàng `Trứng gà so` có số lượng ban đầu là `3 quả`. Nhưng sau khi làm sạch, cột Số lượng lại bị biến thành `NaN`! Tương tự, `Trà xanh 0 độ` có số lượng `2 lốc` cũng bị thành `NaN`. Dữ liệu bán hàng thật bị mất hoàn toàn!"*
- **Tài liệu phân tích nguyên nhân gốc rễ**: [`docs/investigation_quantity_parsing_nan.md`](docs/investigation_quantity_parsing_nan.md) *(Do regex cũ chỉ có 22 đơn vị, thiếu các đơn vị như quả, lốc, bịch, can... khiến hàm ép kiểu float bị lỗi)*.

---

### 📍 Bước 2: Phát hiện chấn động về việc lọc nhầm gần 400,000 dòng (The Discovery)
- **Mở file báo cáo**: [`docs/audit_raw_filtering_false_positives.md`](docs/audit_raw_filtering_false_positives.md)
- **Giải thích cho bạn**:
  > *"Ban đầu hệ thống báo cáo đã lọc bỏ tới 386,276 dòng dữ liệu thô (chiếm 9.66% dữ liệu) vì cho rằng đó là dòng rác / dòng tổng. Nhưng khi kiểm toán lại trên 30 doanh nghiệp, nhóm phát hiện ra có tới **384,335 dòng (chiếm 99.50%) là BỊ LỌC OAN**! Chỉ có đúng 1,992 dòng là dòng tổng thật sự. Nguyên nhân là do lỗi logic boolean trong Polars khi gặp ô trống và do chạy bộ lọc trước khi điền dữ liệu ô gộp."*

---

### 📍 Bước 3: Đoạn code cốt lõi đã được sửa chữa (The Fix)
- **Mở file chuẩn hóa số lượng**: [`src/zalochallenge/ingestion/vn_normalizer.py`](src/zalochallenge/ingestion/vn_normalizer.py)
  - Mở rộng từ điển đơn vị tiếng Việt bao phủ toàn diện 6 ngành hàng (`quả`, `lốc`, `cây`, `bó`, `bịch`, `can`...).
  - Hỗ trợ quy cách đóng gói kép (`1 hộp 30`, `1 bao 25kg`, `2 lốc 6 lon`) và số tiền viết tắt (`1tr440`, `50k-`).
  - Cơ chế fallback `extract_quantity`: luôn trích xuất số đứng đầu kể cả khi gặp đơn vị lạ.
- **Mở file làm sạch bảng**: [`src/zalochallenge/ingestion/cleaner.py`](src/zalochallenge/ingestion/cleaner.py)
  - Bổ sung `.fill_null(False)` triệt tiêu hoàn toàn lỗi rớt dòng của Polars.
  - **Đảo thứ tự thực thi**: Chạy `apply_forward_fill` trước, sau đó mới lọc dòng tổng.
  - Thêm lớp bảo vệ: Không bao giờ xóa dòng có số lượng và đơn giá hợp lệ (bảo vệ các mặt hàng như *"Cộng cà phê"* không bị xóa nhầm).

---

### 📍 Bước 4: Minh chứng dữ liệu đã phục hồi hoàn hảo (The Proof)
- **Mở lại notebook**: [`notebook/05_visualize_before_after_cleaning.ipynb`](notebook/05_visualize_before_after_cleaning.ipynb)
  - Xem bảng so sánh Case 3:
    * Dòng `Trứng gà so`: Cột `Số lượng` hiện tại đã giữ nguyên giá trị **`3.0`** chuẩn xác!
    * Dòng `Trà xanh 0 độ`: Cột `Số lượng` giữ nguyên giá trị **`2.0`**!
    * Tỷ lệ lỗi NaN trên toàn bảng giảm về **0%**.
- **Mở báo cáo kiểm định 30 doanh nghiệp**: [`log/data_quality_report.md`](log/data_quality_report.md)
  - **30/30 doanh nghiệp (100%) ĐẠT CHUẨN (PASS)**.
  - Tổng số dòng sạch bảo toàn: **3,995,027 dòng** (cứu trọn vẹn hơn 384,000 dòng giao dịch).
  - Sai lệch số dư doanh thu/sản lượng: **0.000 VND**.

---

### 📍 Bước 5: Tự chạy công cụ kiểm định tự động (The Auditing CLI)
- Mở Terminal và chạy lệnh:
  ```powershell
  .venv\Scripts\python.exe scripts/audit_cleaning_quality.py --all --report-md log/data_quality_report.md
  ```
  > *"Lệnh này quét qua toàn bộ 3,997,042 dòng của 30 doanh nghiệp và tự động đối soát xem có dòng nào bị lọc nhầm hay có trường nào bị NaN bất thường hay không."*

---

### 📍 Bước 6: 6 Vùng rủi ro ngữ nghĩa nâng cao & Bộ Test 70/70 (The Future-Proofing)
- **Mở file đặc tả 6 rủi ro**: [`docs/02_data_normalization/05_advanced_data_integrity_and_edge_cases.md`](docs/02_data_normalization/05_advanced_data_integrity_and_edge_cases.md)
  1. *Suy diễn ngày tháng `DD/MM` vs `MM/DD`*: Phân tích cấp độ cột để không bị lệch kỳ kế toán.
  2. *Hierarchy of Truth*: Ưu tiên `thanh_tien` sổ sách, fallback `qty * price` khi trống.
  3. *Khử trùng lặp đa sheet*: Cô lập sheet tổng hợp năm để tránh nhân đôi doanh thu.
  4. *Số âm kế toán*: Bóc tách `(15,000)`, `15,000-` và phân biệt đơn hàng hủy vs hàng trả lại.
  5. *Entity Resolution*: Tra cứu từ đồng nghĩa thương hiệu (`Ken` $\rightarrow$ `Heineken`, `HH` $\rightarrow$ `Hảo Hảo`).
  6. *Abstain Framework*: Công thức tính điểm kỳ vọng $\arg\max(0, 2c - (1 - u), 2u - 1)$ để tối ưu thang điểm phạt.
- **Mở file test**: [`tests/test_advanced_integrity_suite.py`](tests/test_advanced_integrity_suite.py)
- **Chạy toàn bộ test suite dự án**:
  ```powershell
  .venv\Scripts\python.exe -m unittest discover -s tests -v
  ```
  *(Toàn bộ **70 bài test đạt 100% PASS** trong ~2 phút, zero regression!)*

---

## ⚡ 4. Các Lệnh Thao tác Nhanh (Quick Commands)

```powershell
# 1. Kích hoạt môi trường ảo (nếu cần)
.\.venv\Scripts\Activate.ps1

# 2. Chạy kiểm thử riêng bộ 6 bài toán rủi ro nâng cao
.venv\Scripts\python.exe -m unittest tests/test_advanced_integrity_suite.py -v

# 3. Chạy kiểm tra toàn bộ 70 bài test trong hệ thống
.venv\Scripts\python.exe -m unittest discover -s tests -v

# 4. Chạy kiểm toán chất lượng dữ liệu làm sạch cho 1 SME (ví dụ biz_107)
.venv\Scripts\python.exe scripts/audit_cleaning_quality.py --sme biz_107

# 5. Chạy kiểm toán chất lượng làm sạch trên toàn bộ 30 SMEs
.venv\Scripts\python.exe scripts/audit_cleaning_quality.py --all --report-md log/data_quality_report.md
```

---
*Dự án được bảo chứng chất lượng bởi bộ kiểm thử tự động và quy trình nghiệm thu dữ liệu độc lập.*
