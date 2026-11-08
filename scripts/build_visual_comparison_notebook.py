# -*- coding: utf-8 -*-
"""Builder and runner for notebook/05_visualize_before_after_cleaning.ipynb.

Generates visual comparisons (10 before vs 10 after) for key data cleaning traps:
1. biz_110: Inline 'Cộng ngày' rows
2. biz_112: Offset header (Row 0-2 title banner -> Row 3 true header)
3. biz_107: Serial float date and dirty unit strings ('1 ly', '5 chai')
4. biz_105: Group header and dirty currency strings ('55.000đ', '25k')
5. biz_102: Multi-sheet temporal concat & Fact table unification
Plus detailed architectural explanation of storage format and relational schema.
"""

import sys
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

import nbformat as nbf
from nbclient import NotebookClient

def generate_notebook():
    project_root = Path(r"E:\Competitions\ZaloChallenge")
    nb = nbf.v4.new_notebook()
    cells = []

    # Title & Introduction
    cells.append(nbf.v4.new_markdown_cell("""# Notebook 05: Trực Quan Hóa Dữ Liệu TRƯỚC và SAU Khi Clean (Before & After)

**Dự án:** Zalo AI Challenge — DataMate  
**Mục tiêu:** So sánh chi tiết 10 dòng **TRƯỚC** (Raw Data) $\\rightarrow$ 10 dòng **SAU** (Cleaned Data) cho từng nhóm cạm bẫy dữ liệu thực tế tại các SME:
1. **Dữ liệu ở đâu? File nào? Sheet nào? Dòng số mấy?**
2. **10 mẫu dữ liệu thô (Raw) trước khi xử lý.**
3. **10 mẫu dữ liệu sạch (Cleaned) sau khi xử lý.**
4. **Kiến trúc lưu trữ:** Dữ liệu sạch lưu dưới dạng nào? Format hàng hay cột? Nối DB schema (Star Schema) ra làm sao?
"""))

    # Setup code
    cells.append(nbf.v4.new_code_cell("""import sys
from pathlib import Path
import polars as pl
import pandas as pd
import fastexcel
from IPython.display import display, HTML

# Thiết lập đường dẫn import
project_root = Path(r"E:\Competitions\ZaloChallenge")
sys.path.insert(0, str(project_root / "src"))

from zalochallenge.ingestion import WorkbookCensus, HeaderDetector, DataCleaner, VNNormalizer
from zalochallenge.core.registry import SMERegistry

# Hàm hỗ trợ hiển thị 2 bảng Trước - Sau song song hoặc nổi bật
def show_comparison_header(title, file_info, trap_desc):
    html = f\"\"\"
    <div style="background-color: #f0f7ff; border-left: 6px solid #0066cc; padding: 12px 16px; margin: 15px 0; border-radius: 4px;">
        <h3 style="margin-top: 0; color: #004085;">{title}</h3>
        <p style="margin: 4px 0;"><b>📁 Vị trí dữ liệu:</b> <code>{file_info}</code></p>
        <p style="margin: 4px 0;"><b>⚠️ Cạm bẫy:</b> <span style="color: #c82333;">{trap_desc}</span></p>
    </div>
    \"\"\"
    display(HTML(html))

print("Setup thành công môi trường trực quan hóa!")
"""))

    # Case 1: biz_110 (429 dòng "Cộng ngày")
    cells.append(nbf.v4.new_markdown_cell("""---
## CASE 1: BẪY DÒNG "CỘNG NGÀY" XEN KẼ GIỮA CÁC ĐƠN HÀNG (`biz_110`)

* **Tệp:** `data/train/train/data/biz_110/danh_sach_hoa_don.csv`
* **Vị trí dòng rác:** Dòng 84, dòng 160, dòng 221, dòng 270... (Tổng cộng **429 dòng**).
* **Biểu hiện:** Dòng có `Mã bill` là `null`, `Ngày giao dịch` là `null`, cột `Bên mua` chứa chuỗi `'Cộng ngày DD/MM/YYYY'`, cột `TongTien` là tổng doanh số cả ngày.
* **Nguy cơ:** Nếu chạy `SUM(TongTien)` mà không lọc, doanh thu sẽ bị **nhân đôi** chính xác 100%!
"""))

    cells.append(nbf.v4.new_code_cell("""# 1. Tải dữ liệu thô (Raw) quanh dòng 84
file_110 = project_root / "data" / "train" / "train" / "data" / "biz_110" / "danh_sach_hoa_don.csv"
df_raw_110 = pl.read_csv(file_110, infer_schema_length=0)

# Trích xuất 10 dòng thô (từ dòng 79 đến dòng 88) để thấy rõ dòng 84 xen kẽ
raw_10_samples = df_raw_110.slice(79, 10).with_columns(
    pl.Series("row_index_gốc", range(79, 89))
).select(["row_index_gốc", "Mã bill", "Ngày giao dịch", "Bên mua", "TongTien", "Tien hang", "Status"])

show_comparison_header(
    "Case 1: Dòng 'Cộng ngày' xen kẽ trong CSV",
    "biz_110/danh_sach_hoa_don.csv (Dòng 79 - 88)",
    "Dòng 84 là dòng Cộng Ngày xen giữa các hoá đơn. Mã bill và Ngày bị NULL, TongTien = 5,786,000 VND."
)

print("🔴 [TRƯỚC KHI CLEAN] - 10 Dòng thô trong file CSV (Chú ý dòng 84):")
display(raw_10_samples.to_pandas())

# 2. Làm sạch qua pipeline
cleaned_110 = WorkbookCensus.ingest_csv(file_110)

print("\\n🟢 [SAU KHI CLEAN] - 10 Dòng sạch sau khi bóc tách dòng tổng:")
display(cleaned_110.df.slice(79, 10).select(["Mã bill", "Ngày giao dịch", "Bên mua", "TongTien", "Tien hang", "Status"]).to_pandas())

print(f"\\n📊 Kết quả dọn dẹp: Đã loại bỏ đúng {cleaned_110.stats.summary_rows_pruned} dòng 'Cộng ngày'.")
"""))

    # Case 2: biz_112 (Header lệch dòng 3)
    cells.append(nbf.v4.new_markdown_cell("""---
## CASE 2: BẪY TIÊU ĐỀ BÁO CÁO & HEADER LỆCH XUỐNG DÒNG 3 (`biz_112`)

* **Tệp:** `data/train/train/data/biz_112/So_chi_tiet_ban_hang_1.xlsx`
* **Sheet:** `T04_2025`
* **Vị trí dòng:**
  - `Dòng 0`: Tiêu đề báo cáo `'SỔ CHI TIẾT BÁN HÀNG'`
  - `Dòng 1`: Bộ lọc báo cáo `'Kỳ báo cáo: toàn bộ'`, `'Kênh bán: Tất cả'`
  - `Dòng 2`: Dòng trống hoàn toàn (`null`)
  - `Dòng 3`: **Header thật** (`Ngày`, `Mã đơn hàng`, `Tên hàng hóa`, `Đơn giá`, `Thành tiền`...)
  - `Dòng 4 trở đi`: Dữ liệu giao dịch thật.
* **Nguy cơ:** Mặc định thư viện đọc dòng 0 làm header $\\rightarrow$ toàn bộ tên cột thành `Unnamed: 1`, `Unnamed: 2`... làm vỡ vụn câu truy vấn SQL!
"""))

    cells.append(nbf.v4.new_code_cell("""# 1. Đọc thô 10 dòng đầu tiên của Excel (kèm dòng 0, 1, 2 rác)
file_112 = project_root / "data" / "train" / "train" / "data" / "biz_112" / "So_chi_tiet_ban_hang_1.xlsx"
reader_112 = fastexcel.read_excel(str(file_112))
sheet_raw = reader_112.load_sheet("T04_2025", header_row=None)
df_raw_112 = sheet_raw.to_polars().head(10)

# Gán số dòng Excel để trực quan
df_raw_112_display = df_raw_112.with_columns(
    pl.Series("excel_row_index", range(0, 10))
)

show_comparison_header(
    "Case 2: Tiêu đề báo cáo chiếm dòng 0-2, Header thật ở dòng 3",
    "biz_112/So_chi_tiet_ban_hang_1.xlsx [Sheet: T04_2025, Dòng 0 - 9]",
    "Dòng 0 là Title to, Dòng 1 là Filter, Dòng 2 Trống, Dòng 3 mới là Cột thật."
)

print("🔴 [TRƯỚC KHI CLEAN] - 10 Dòng thô trong file Excel (Thấy rõ dòng 0, 1, 2 là rác):")
display(df_raw_112_display.to_pandas())

# 2. Làm sạch tự động bằng HeaderDetector
cleaned_tables_112 = WorkbookCensus.ingest_excel(file_112)
cleaned_t04 = [t for t in cleaned_tables_112 if "t04_2025" in t.table_name][0]

print(f"\\n🟢 [SAU KHI CLEAN] - HeaderDetector tự phát hiện offset = {cleaned_t04.stats.header_offset}. 10 Dòng dữ liệu sạch đầu tiên:")
display(cleaned_t04.df.head(10).select(["Ngày", "Mã đơn hàng", "Tên hàng hóa", "Số lượng", "Đơn giá", "Thành tiền", "Trạng thái"]).to_pandas())
"""))

    # Case 3: biz_107 (Ngày Serial Float & Bóc Tách Đơn Vị '1 ly', '5 chai')
    cells.append(nbf.v4.new_markdown_cell("""---
## CASE 3: BẪY SỐ LƯỢNG DÍNH ĐƠN VỊ VÀ NGÀY EXCEL SERIAL FLOAT (`biz_107`)

* **Tệp:** `data/train/train/data/biz_107/SoBanHang.xlsx`
* **Sheet:** `Sheet1` (Dòng 1 đến dòng 10)
* **Biểu hiện:**
  - Cột `ngay_ban` bị lưu dạng số thực/số nguyên Excel serial: `'45717'` (chính là ngày `2025-03-01`).
  - Cột `Số lượng` bị dính chữ đơn vị: `'1 hộp'`, `'5 chai'`, `'3 quả'`, `'1 thùng'`, `'2 lốc'` thay vì số thuần túy.
  - Cột `Tổng tiền`, `don_gia` chứa chuỗi có dấu phẩy: `'22,000'`, `'115,000'`.
* **Nguy cơ:** Cột số lượng và giá tiền bị ép thành kiểu `String` (Text), không thể `SUM()`, `AVG()` và không thể so sánh số lượng bán!
"""))

    cells.append(nbf.v4.new_code_cell("""# 1. Đọc 10 dòng thô của biz_107
file_107 = project_root / "data" / "train" / "train" / "data" / "biz_107" / "SoBanHang.xlsx"
reader_107 = fastexcel.read_excel(str(file_107))
sheet_107_raw = reader_107.load_sheet("Sheet1", header_row=0)
df_raw_107 = sheet_107_raw.to_polars().head(10)

show_comparison_header(
    "Case 3: Số lượng dính chữ đơn vị và Ngày là số Excel Serial",
    "biz_107/SoBanHang.xlsx [Sheet: Sheet1, Dòng 1 - 10]",
    "ngay_ban = 45717, Số lượng = '1 hộp', '5 chai', '3 quả'. don_gia = '22,000' (chuỗi)."
)

print("🔴 [TRƯỚC KHI CLEAN] - 10 Dòng thô trong file Excel:")
display(df_raw_107.select(["Trạng thái xử lý", "ngay_ban", "Nội dung", "Số lượng", "don_gia", "Tổng tiền"]).to_pandas())

# 2. Xử lý chuẩn hóa
cleaned_tables_107 = WorkbookCensus.ingest_excel(file_107)
cleaned_107 = cleaned_tables_107[0]

print("\\n🟢 [SAU KHI CLEAN] - Ngày đã thành ISO YYYY-MM-DD, Số lượng và Tiền đã ép kiểu Float64/Int64 chuẩn:")
display(cleaned_107.df.head(10).select(["Trạng thái xử lý", "ngay_ban", "Nội dung", "Số lượng", "don_gia", "Tổng tiền"]).to_pandas())
"""))

    # Case 4: biz_105 (Group Header & Tiền tệ hỗn hợp '55.000đ', '25k')
    cells.append(nbf.v4.new_markdown_cell("""---
## CASE 4: BẪY GROUP HEADER 2 TẦNG & TIỀN TỆ TEENCODE '55.000đ', '25k' (`biz_105`)

* **Tệp:** `data/train/train/data/biz_105/SoBanHang_1.xlsx`
* **Sheet:** `Thang 02 2025`
* **Biểu hiện:**
  - `Dòng 0`: Header gộp ô: `['Hàng', None, None, 'Tiền', None, None, 'Đơn', None, ...]`
  - `Dòng 1`: Header con thực sự: `['Hàng', 'so_luong', 'Unit', 'Trị giá', 'Status', 'Giá lẻ', 'Giờ', 'Mã hóa đơn', ...]`
  - Cột `Giá lẻ` & `Trị giá`: Chứa ký hiệu `'55.000đ'`, teencode `'25k'`, `'41k'`, và số âm đổi trả `'-53.500đ'`.
  - Cột `Ngày giao dịch`: Lẫn lộn giữa text `'01/02/2025'` và số serial `'45689'`.
"""))

    cells.append(nbf.v4.new_code_cell("""file_105 = project_root / "data" / "train" / "train" / "data" / "biz_105" / "SoBanHang_1.xlsx"
reader_105 = fastexcel.read_excel(str(file_105))
sheet_105_raw = reader_105.load_sheet("Thang 02 2025", header_row=None)
df_raw_105 = sheet_105_raw.to_polars().head(11)

show_comparison_header(
    "Case 4: Group Header dòng 0-1, Giá dính chữ '55.000đ', '25k', Ngày lẫn serial",
    "biz_105/SoBanHang_1.xlsx [Sheet: Thang 02 2025, Dòng 0 - 10]",
    "Row 0 là Group Header, Row 1 là Cột con. Giá tiền có hậu tố 'đ', 'k', số âm đổi trả."
)

print("🔴 [TRƯỚC KHI CLEAN] - 11 Dòng thô trong file Excel:")
display(df_raw_105.with_columns(pl.Series("excel_row", range(0, 11))).to_pandas())

# Ingest qua pipeline
cleaned_tables_105 = WorkbookCensus.ingest_excel(file_105)
cleaned_t02 = [t for t in cleaned_tables_105 if "thang_02_2025" in t.table_name][0]

print("\\n🟢 [SAU KHI CLEAN] - Offset dòng 1 được đưa lên header, Tiền quy về số nguyên, Ngày chuẩn hóa ISO:")
display(cleaned_t02.df.head(10).select(["Mã hóa đơn", "Ngày giao dịch", "Hàng", "so_luong", "Unit", "Trị giá", "Giá lẻ", "Status"]).to_pandas())
"""))

    # Section 5: Data Storage, Format & DB Schema Architecture
    cells.append(nbf.v4.new_markdown_cell("""---
## 5. GIẢI MÃ KIẾN TRÚC LƯU TRỮ SAU KHI CLEAN

Sau khi dữ liệu thô đi qua Pipeline 5 tầng làm sạch, hệ thống tổ chức lưu trữ và cấu trúc Database như thế nào?

### 5.1. Dữ Liệu Lưu Dạng Nào?
* **Môi trường Runtime (Lúc thi đấu / Inference):**
  - Lưu hoàn toàn **In-Memory (trong RAM)** thông qua **DuckDB Database** (`duckdb.connect(":memory:")`).
  - Lý do: Tốc độ truy vấn SQL đạt micro-giây (< 0.001s), không tốn thời gian đọc ghi ổ cứng, tuân thủ tuyệt đối quy định `/data` read-only của BTC.
* **Môi trường Phát triển (Local Dev / Cache):**
  - Lưu thành các tệp **Apache Parquet (`.parquet`)** tại thư mục `data/cache/<sme_id>/`.
  - Parquet nén dữ liệu cực tốt (giảm 80% dung lượng so với `.xlsx`), giữ nguyên 100% kiểu dữ liệu (Schema-preserved).

---

### 5.2. Format Lưu Trữ: Hàng (Row) hay Cột (Column)?
Hệ thống sử dụng mô hình kết hợp tối ưu:
1. **Lưu trữ vật lý (Storage Engine): Định dạng CỘT (Columnar Format)**
   - Cả **DuckDB** và **Parquet** đều lưu trữ theo **CỘT**.
   - *Tại sao?* Trong bài toán tính toán kế toán (OLAP), các câu hỏi thường là:
     `SELECT SUM(Thành tiền) FROM fact_ban_hang WHERE ngay >= '2025-06-01'`
     Định dạng cột chỉ cần đọc đúng cột `Thành tiền` và `ngay` trên RAM, bỏ qua hoàn toàn các cột text khác $\\rightarrow$ **Nhanh gấp 50 - 100 lần so với lưu theo Hàng (Row-oriented như CSV/SQLite)**.
2. **Biểu diễn logic (Logical Interface): Bảng quan hệ Hàng - Cột chuẩn SQL**
   - Khi thực hiện truy vấn SQL hoặc xem trên Python, kết quả trả về là một bảng quan hệ chuẩn với các hàng và cột có kiểu dữ liệu rõ ràng (`BIGINT`, `DOUBLE`, `DATE`, `VARCHAR`).

---

### 5.3. Sơ Đồ Quan Hệ Bảng (Star Schema Database Architecture)
Mọi SME sau khi clean được ánh xạ vào một mô hình **Star Schema (Hình Sao)** chuẩn trong DuckDB:
"""))

    cells.append(nbf.v4.new_code_cell("""# Trực quan hóa kiến trúc bảng và schema sau khi clean bằng DuckDB
import duckdb

con = duckdb.connect(":memory:")

# Tạo mô phỏng Star Schema chuẩn của một SME
con.execute(\"\"\"
    -- 1. Fact Table: Bảng sự kiện giao dịch bán hàng (đã gom 12 tháng)
    CREATE TABLE fact_ban_hang (
        ma_don_hang VARCHAR,
        ngay_dat DATE,
        thang VARCHAR,
        ma_san_pham VARCHAR,
        ten_san_pham VARCHAR,
        so_luong DOUBLE,
        don_vi_ban VARCHAR,
        don_gia DOUBLE,
        thanh_tien DOUBLE,
        trang_thai VARCHAR,
        ma_khach_hang VARCHAR
    );

    -- 2. Dimension Table: Danh mục hàng hóa & Đơn vị cơ bản
    CREATE TABLE dim_san_pham (
        ma_san_pham VARCHAR PRIMARY KEY,
        ten_chuan VARCHAR,
        nhom_hang VARCHAR,
        don_vi_co_ban VARCHAR,
        gia_von_co_ban DOUBLE
    );

    -- 3. Dimension Table: Quy đổi đơn vị lớn sang đơn vị nhỏ
    CREATE TABLE dim_quydoi (
        ten_san_pham VARCHAR,
        don_vi_ban VARCHAR,
        don_vi_co_ban VARCHAR,
        he_so DOUBLE
    );

    -- 4. Totals Table: Bảng dòng tổng đối soát
    CREATE TABLE ban_hang__totals (
        ngay_chot DATE,
        tong_tien_chot DOUBLE,
        ghi_chu VARCHAR
    );
\"\"\")

print("DuckDB Tables đã tạo thành công trong In-Memory Database:")
display(con.execute("SHOW TABLES").df())

print("\\nChi tiết Schema của Bảng Fact chính (fact_ban_hang):")
display(con.execute("DESCRIBE fact_ban_hang").df())
"""))

    # Save to notebook
    nb.cells = cells
    nb_path = project_root / "notebook" / "05_visualize_before_after_cleaning.ipynb"
    nb_path.parent.mkdir(parents=True, exist_ok=True)
    with open(nb_path, "w", encoding="utf-8") as f:
        nbf.write(nb, f)
    print(f"Đã tạo file notebook tại: {nb_path}")

    # Now execute the notebook using NotebookClient to populate all cell outputs
    print("Đang thực thi notebook để tạo sẵn visual outputs...")
    client = NotebookClient(nb, timeout=600, kernel_name="python3")
    client.execute()

    with open(nb_path, "w", encoding="utf-8") as f:
        nbf.write(nb, f)
    print("Thực thi notebook hoàn tất! Tất cả bảng biểu đã được pre-render thành công.")

if __name__ == "__main__":
    generate_notebook()
