"""Builder and executor for notebook/04_data_cleaning_pipeline.ipynb."""

import sys
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

import nbformat as nbf

def build_notebook():
    project_root = Path(__file__).resolve().parent.parent
    nb = nbf.v4.new_notebook()

    cells = []

    # Title & Metadata
    cells.append(nbf.v4.new_markdown_cell("""# Notebook 04: Quy Trình Làm Sạch Dữ Liệu Tự Động (Data Cleaning Pipeline)
**Dự án:** Zalo AI Challenge — DataMate  
**Mục tiêu:** Thực thi và trực quan hóa quy trình 5 bước làm sạch dữ liệu tự động (`zalochallenge.ingestion`) trên 30 doanh nghiệp tập Train.  
**Cơ chế:** Hoàn toàn Deterministic (Python + Polars + Rust FastExcel), xử lý sạch trước khi đưa vào DuckDB.
"""))

    # Imports & Setup
    cells.append(nbf.v4.new_code_cell("""import sys
from pathlib import Path
import polars as pl
import matplotlib.pyplot as plt
import seaborn as sns

# Thiết lập đường dẫn mã nguồn
project_root = Path.cwd().parent if Path.cwd().name == "notebook" else Path.cwd()
sys.path.insert(0, str(project_root / "src"))

from zalochallenge.ingestion import WorkbookCensus, VNNormalizer, HeaderDetector, DataCleaner
from zalochallenge.core.registry import SMERegistry

# Cấu hình hiển thị
plt.rcParams['figure.figsize'] = (12, 6)
plt.rcParams['font.sans-serif'] = 'Segoe UI'
sns.set_theme(style="whitegrid")
print("Đã nạp thành công package zalochallenge.ingestion!")
"""))

    # Section 1: 5-Step Pipeline Overview
    cells.append(nbf.v4.new_markdown_cell("""---
## 1. Khung 5 Bước Làm Sạch Dữ Liệu Thực Tế
Quy trình được chuẩn hóa thành 5 bước xử lý tuần tự:
1. **Header Detection:** Tự động phát hiện dòng tiêu đề cột thực sự (khử tiêu đề báo cáo ở row 0-2).
2. **Summary Row Pruning:** Nhận diện và loại bỏ triệt để các dòng "Cộng ngày", "Tổng cộng" (tránh nhân đôi doanh thu).
3. **Forward-Fill Merged Cells:** Kế thừa mã đơn, ngày tạo, khách hàng cho các dòng chi tiết món hàng.
4. **Date Normalization:** Chuẩn hóa Excel serial số thực (`45717.0`), ngày tiếng Việt (`1 thg 6 2025`) về ISO `YYYY-MM-DD`.
5. **Numeric & Currency Parsing:** Chuyển đổi an toàn chuỗi tiền tệ VN (`1.500.000,00 đ`, `1 ly`, `27,333`) sang `Float64`.
"""))

    # Section 2: Case 1 - biz_110 (Khử 429 dòng "Cộng ngày")
    cells.append(nbf.v4.new_markdown_cell("""---
## 2. Case Study 1: biz_110 — Khử Bẫy 429 Dòng "Cộng ngày" (Tránh Nhân Đôi Doanh Thu)
Dữ liệu gốc của `biz_110` xen kẽ 429 dòng tổng kết ngày (trong đó `Mã bill` là NULL và cột ngày ghi `Cộng ngày dd/mm/yyyy`).
Nếu tính `SUM(TongTien)` mà không lọc, doanh thu sẽ bị nhân đôi chính xác 2 lần!
"""))

    cells.append(nbf.v4.new_code_cell("""biz_110_dir = project_root / "data" / "train" / "train" / "data" / "biz_110"
tables_110 = WorkbookCensus.ingest_sme(biz_110_dir)
table_110 = tables_110["danh_sach_hoa_don"]

print(f"Bảng: {table_110.table_name}")
print(f"- Số dòng gốc: {table_110.stats.original_rows:,}")
print(f"- Số dòng 'Cộng ngày' đã lọc bỏ: {table_110.stats.summary_rows_pruned:,}")
print(f"- Số dòng sạch còn lại: {table_110.stats.cleaned_rows:,}")

# Hiển thị 5 dòng sạch đầu tiên
print("\\n5 Dòng sạch tiêu biểu sau khi làm sạch:")
print(table_110.df.select(["Mã bill", "Ngày giao dịch", "Tien hang", "TongTien", "Status"]).head(5))
"""))

    # Section 3: Case 2 - biz_112 (Header Offset Detection)
    cells.append(nbf.v4.new_markdown_cell("""---
## 3. Case Study 2: biz_112 — Tự Động Nhận Diện Header Lệch Dòng
Trong tệp `So_chi_tiet_ban_hang_1.xlsx`:
- Dòng 0: Tiêu đề báo cáo `SỔ CHI TIẾT BÁN HÀNG`
- Dòng 1: Kỳ báo cáo
- Dòng 2: Dòng trống
- Dòng 3: Header cột thực sự: `Ngày`, `Mã đơn hàng`, `Tên hàng hóa`, `Đơn giá`, `Thành tiền`...
`HeaderDetector` tự động nhận diện `header_offset = 3` và trích xuất đúng tên cột.
"""))

    cells.append(nbf.v4.new_code_cell("""biz_112_dir = project_root / "data" / "train" / "train" / "data" / "biz_112"
tables_112 = WorkbookCensus.ingest_sme(biz_112_dir)

# Xem bảng T04_2025
sheet_t04 = [t for t in tables_112.values() if "t04_2025" in t.table_name][0]
print(f"Sheet: {sheet_t04.sheet_name}")
print(f"- Offset dòng header phát hiện được: {sheet_t04.stats.header_offset}")
print(f"- Tên các cột đã chuẩn hóa:\\n  {sheet_t04.column_names}")
print(f"\\n3 Dòng dữ liệu mẫu:")
print(sheet_t04.df.select(["Ngày", "Mã đơn hàng", "Tên hàng hóa", "Số lượng", "Thành tiền"]).head(3))
"""))

    # Section 4: Case 3 - biz_107 (Excel Serial Float Date & Unit Suffixes)
    cells.append(nbf.v4.new_markdown_cell("""---
## 4. Case Study 3: biz_107 — Chuẩn Hóa Ngày Serial Float & Bỏ Hậu Tố Đơn Vị
- Cột `ngay_ban` trong Excel được lưu dưới dạng số thực `45717.0` $\\to$ Tự động chuyển thành ISO `'2025-03-01'`.
- Các giá trị số lượng có gắn kèm đơn vị (ví dụ: `'1 ly'`, `'2 hộp'`) $\\to$ Tự động bóc tách số thực `1.0`, `2.0`.
"""))

    cells.append(nbf.v4.new_code_cell("""biz_107_dir = project_root / "data" / "train" / "train" / "data" / "biz_107"
tables_107 = WorkbookCensus.ingest_sme(biz_107_dir)
table_107 = list(tables_107.values())[0]

print(f"Bảng: {table_107.table_name}")
print(f"- Kiểu dữ liệu nhận diện: {table_107.column_types}")
print("\\n3 Dòng tiêu biểu với ngày ISO và số chuẩn:")
print(table_107.df.select(["Trạng thái xử lý", "ngay_ban", "Nội dung", "Số lượng", "don_gia", "Tổng tiền"]).head(3))
"""))

    # Section 5: Benchmark Toàn Bộ 30 Doanh Nghiệp & Trực Quan Hóa
    cells.append(nbf.v4.new_markdown_cell("""---
## 5. Thống Kê & Trực Quan Hóa Quét Sạch 30 Doanh Nghiệp (Train Set)
Chạy bộ làm sạch tự động trên toàn bộ 30 SME, đo lường tổng số dòng rác được loại bỏ.
"""))

    cells.append(nbf.v4.new_code_cell("""train_data_dir = project_root / "data" / "train" / "train" / "data"
all_smes = sorted([d.name for d in train_data_dir.iterdir() if d.is_dir() and d.name.startswith("biz_")])

results = []
for sme in all_smes:
    sme_dir = train_data_dir / sme
    tables = WorkbookCensus.ingest_sme(sme_dir)
    profile = SMERegistry.get_profile(sme)
    arch = profile.archetype.value if profile else "Unknown"
    
    orig = sum(t.stats.original_rows for t in tables.values())
    clean = sum(t.stats.cleaned_rows for t in tables.values())
    pruned = sum(t.stats.summary_rows_pruned for t in tables.values())
    
    results.append({
        "sme": sme,
        "archetype": arch,
        "tables": len(tables),
        "orig_rows": orig,
        "clean_rows": clean,
        "pruned_rows": pruned,
    })

res_df = pl.DataFrame(results)
print(f"Tổng số bảng đã làm sạch: {res_df['tables'].sum()}")
print(f"Tổng số dòng ban đầu: {res_df['orig_rows'].sum():,}")
print(f"Tổng số dòng sạch: {res_df['clean_rows'].sum():,}")
print(f"Tổng số dòng rác/dòng tổng đã loại bỏ: {res_df['pruned_rows'].sum():,}")
"""))

    # Section 6: Biểu Đồ Trực Quan
    cells.append(nbf.v4.new_code_cell("""# Vẽ biểu đồ các SME có số dòng tổng bị lọc bỏ nhiều nhất
top_pruned = res_df.filter(pl.col("pruned_rows") > 0).sort("pruned_rows", descending=True)
pdf = top_pruned.to_pandas()

fig, ax = plt.subplots(figsize=(14, 7))
sns.barplot(data=pdf, x="pruned_rows", y="sme", hue="archetype", dodge=False, palette="viridis", ax=ax)
ax.set_title("Top Doanh Nghiệp Có Dòng Rác / Dòng Tổng Bị Loại Bỏ Nhiều Nhất", fontsize=14, fontweight="bold", pad=15)
ax.set_xlabel("Số Dòng Bị Lọc Bỏ (Rows Pruned)", fontsize=12)
ax.set_ylabel("Mã SME", fontsize=12)

# Thêm nhãn giá trị
for p in ax.patches:
    width = p.get_width()
    if width > 0:
        ax.annotate(f"{int(width):,}", 
                    (width + 500, p.get_y() + p.get_height() / 2.),
                    va='center', fontsize=10, color='black')

plt.tight_layout()
fig_path = project_root / "log" / "figures" / "summary_rows_pruned.png"
fig_path.parent.mkdir(parents=True, exist_ok=True)
plt.savefig(fig_path, dpi=300)
print(f"Đã lưu biểu đồ tại: {fig_path}")
plt.show()
"""))

    # Save to notebook
    nb.cells = cells
    nb_path = project_root / "notebook" / "04_data_cleaning_pipeline.ipynb"
    with open(nb_path, "w", encoding="utf-8") as f:
        nbf.write(nb, f)
    print(f"Đã tạo notebook tại: {nb_path}")

if __name__ == "__main__":
    build_notebook()
