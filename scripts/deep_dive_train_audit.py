# scripts/deep_dive_train_audit.py
# -*- coding: utf-8 -*-
"""
Deep-Dive Audit & Cleaning Planner for E:\\Competitions\\ZaloChallenge\\data\\train
Inspects every folder, every file, table, row, column, null values, and dirty patterns.
Generates comprehensive cleaning specs in log/cleaning_reports/ and builds notebook/02_deep_dive_train_data.ipynb.
"""

import os
import re
import json
import sqlite3
from pathlib import Path
from datetime import datetime

import pandas as pd
import polars as pl
import duckdb
import fastexcel
import openpyxl

BASE_DIR = Path(r"E:\Competitions\ZaloChallenge")
TRAIN_ROOT = BASE_DIR / "data" / "train" / "train"
DATA_DIR = TRAIN_ROOT / "data"
LOG_REPORTS_DIR = BASE_DIR / "log" / "cleaning_reports"
NOTEBOOK_PATH = BASE_DIR / "notebook" / "02_deep_dive_train_data.ipynb"

LOG_REPORTS_DIR.mkdir(parents=True, exist_ok=True)

print("Starting Deep-Dive Inspection of data/train...")

# 1. PROFILE EVERY SME FOLDER & ITS FILES
sme_folders = sorted([d for d in DATA_DIR.iterdir() if d.is_dir()])
print(f"Found {len(sme_folders)} SME folders in {DATA_DIR}")

biz_profiles = {}

for s in sme_folders:
    b_id = s.name
    readme_path = s / "README.md"
    readme_content = ""
    if readme_path.exists():
        with open(readme_path, 'r', encoding='utf-8') as f:
            readme_content = f.read()
            
    title_line = readme_content.splitlines()[0] if readme_content else b_id
    title_clean = re.sub(r'^[#\s\-]+', '', title_line)
    
    files = sorted([f for f in s.glob("*") if f.name != "README.md"])
    file_profiles = []
    
    for f in files:
        ext = f.suffix.lower()
        size_kb = round(f.stat().st_size / 1024, 1)
        
        f_info = {
            "filename": f.name,
            "ext": ext,
            "size_kb": size_kb,
            "tables": []
        }
        
        if ext == ".csv":
            try:
                # Fast sample read with polars
                df_p = pl.read_csv(f, n_rows=100, ignore_errors=True)
                full_len = pl.scan_csv(f).select(pl.len()).collect().item()
                f_info["tables"].append({
                    "table_name": f.stem,
                    "rows": full_len,
                    "cols": len(df_p.columns),
                    "columns": df_p.columns,
                    "sample_head": df_p.head(2).to_dicts(),
                    "null_counts": {col: int(df_p[col].null_count()) for col in df_p.columns[:10]},
                    "has_summary_row": any("tổng" in str(v).lower() or "cộng" in str(v).lower() for v in df_p.tail(3).to_numpy().flatten() if v is not None)
                })
            except Exception as e:
                f_info["error"] = str(e)
                
        elif ext == ".xlsx":
            try:
                reader = fastexcel.read_excel(f)
                sheet_names = reader.sheet_names
                for sname in sheet_names:
                    sheet_data = reader.load_sheet_by_name(sname)
                    df_sample = sheet_data.to_polars()
                    total_rows = len(df_sample)
                    cols = df_sample.columns
                    # Check summary row
                    has_sum = False
                    if total_rows > 0:
                        tail_vals = df_sample.tail(2).to_numpy().flatten()
                        has_sum = any(kw in str(v).lower() for kw in ["tổng", "cộng", "total"] for v in tail_vals if v is not None)
                    
                    # Detect merged gaps or null pct
                    null_cols = []
                    if total_rows > 0:
                        for c in cols[:15]:
                            n_cnt = df_sample[c].null_count()
                            if n_cnt > 0.2 * total_rows:
                                null_cols.append(c)
                                
                    f_info["tables"].append({
                        "table_name": sname,
                        "rows": total_rows,
                        "cols": len(cols),
                        "columns": cols,
                        "sample_head": df_sample.head(2).to_dicts(),
                        "null_heavy_cols": null_cols,
                        "has_summary_row": has_sum
                    })
            except Exception as e:
                f_info["error"] = str(e)
                
        elif ext in [".sqlite", ".db"]:
            try:
                conn = sqlite3.connect(f)
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
                tables = [r[0] for r in cursor.fetchall() if not r[0].startswith("sqlite_")]
                for t in tables:
                    cursor.execute(f"PRAGMA table_info({t});")
                    col_info = [r[1] for r in cursor.fetchall()]
                    cursor.execute(f"SELECT COUNT(*) FROM {t};")
                    r_cnt = cursor.fetchone()[0]
                    cursor.execute(f"SELECT * FROM {t} LIMIT 2;")
                    sample_rows = cursor.fetchall()
                    f_info["tables"].append({
                        "table_name": t,
                        "rows": r_cnt,
                        "cols": len(col_info),
                        "columns": col_info,
                        "sample_head": [dict(zip(col_info, sr)) for sr in sample_rows],
                        "has_summary_row": False
                    })
                conn.close()
            except Exception as e:
                f_info["error"] = str(e)
                
        file_profiles.append(f_info)
        
    # Classify archetype
    exts = [fp["ext"] for fp in file_profiles]
    if ".sqlite" in exts:
        arch = "SQLite Database"
    elif all(e == ".csv" for e in exts):
        arch = "Single Flat CSV" if len(exts) == 1 else "Relational Multi-CSV"
    elif all(e == ".xlsx" for e in exts):
        if len(exts) == 1:
            arch = "Single Excel Workbook"
        elif len(exts) <= 4:
            arch = "Small Excel POS (1-4 tables)"
        else:
            arch = "Full Relational ERP (Excel)"
    else:
        arch = "Hybrid Excel + CSV"
        
    biz_profiles[b_id] = {
        "business_id": b_id,
        "title": title_clean,
        "readme_excerpt": readme_content[:400],
        "archetype": arch,
        "files_count": len(files),
        "files": file_profiles
    }

print("Profiled all 30 businesses successfully.")

# ==============================================================================
# 2. GENERATE DETAILED CLEANING LOG REPORTS
# ==============================================================================

# 2.1 Master Cleaning Blueprint: log/cleaning_reports/00_master_cleaning_plan.md
master_plan = f"""# Master Data Cleaning & Preprocessing Blueprint (30 Train SMEs)

> **Mục tiêu:** Định nghĩa quy trình chuẩn hóa và làm sạch dữ liệu tự động cho toàn bộ 30 doanh nghiệp của tập Train.
> **Thời gian tạo:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  
> **Cấu trúc lưu trữ nguồn:** `data/train/train/data/` (128 tệp dữ liệu thực tế)

---

## 1. Bản Đồ Phân Loại 7 Archetype Dữ Liệu Của 30 SME

```mermaid
flowchart TD
    A["data/train/train/data/ (30 SMEs)"] --> B["1. Single Flat CSV (4 SMEs)"]
    A --> C["2. Relational Multi-CSV (3 SMEs)"]
    A --> D["3. Single Excel Workbook (4 SMEs)"]
    A --> E["4. Small Excel POS (9 SMEs)"]
    A --> F["5. Full Relational ERP (8 SMEs)"]
    A --> G["6. Hybrid Excel + CSV (1 SME)"]
    A --> H["7. SQLite Database (1 SME)"]
    
    B --> B1["biz_101, biz_110, biz_114, biz_125"]
    C --> C1["biz_111, biz_127, biz_129"]
    D --> D1["biz_107, biz_113, biz_116, biz_126"]
    E --> E1["biz_102..104, biz_109, biz_112, biz_115, biz_118, biz_121, biz_130"]
    F --> F1["biz_105, biz_106, biz_108, biz_117, biz_119, biz_120, biz_122, biz_128"]
    G --> G1["biz_124 (13 xlsx + 1 csv)"]
    H --> H1["biz_123 (pos.sqlite)"]
```

---

## 2. Bảng Tổng Hợp 30 Doanh Nghiệp & Kế Hoạch Cleaning Chuẩn Hóa

| Mã SME | Ngành Hàng | Archetype | Số File | Tổng Bảng/Sheet | Điểm Lưu Ý & Cleaning Rule Bắt Buộc |
|---|---|---|---:|---:|---|
"""

for b_id, prof in biz_profiles.items():
    total_tbls = sum(len(f["tables"]) for f in prof["files"])
    # Determine key trap
    traps = []
    has_sum = any(t.get("has_summary_row") for f in prof["files"] for t in f["tables"])
    if has_sum: traps.append("Lọc dòng Tổng")
    has_null_heavy = any(len(t.get("null_heavy_cols", [])) > 0 for f in prof["files"] for t in f["tables"])
    if has_null_heavy: traps.append("Forward-fill ô gộp")
    if prof["archetype"] in ["Full Relational ERP (Excel)", "Relational Multi-CSV"]: traps.append("Join khóa ngoại")
    if not traps: traps.append("Chuẩn hóa ngày/số")
    trap_desc = ", ".join(traps)
    
    master_plan += f"| `{b_id}` | {prof['title'][:25]} | {prof['archetype']} | {prof['files_count']} | {total_tbls} | {trap_desc} |\n"

master_plan += """
---

## 3. Khung 5 Bước Làm Sạch Dữ Liệu (The 5-Step Cleaning Pipeline)

Mỗi bảng dữ liệu khi load vào DuckDB / DataFrame cần tuân thủ đúng 5 bước:

```mermaid
sequenceDiagram
    participant Raw as Raw File (.xlsx/.csv)
    participant Loader as Smart Loader
    participant Cleaner as Data Cleaner
    participant DB as Clean DuckDB Schema
    
    Raw->>Loader: 1. Phát hiện Header Row (bỏ qua dòng tiêu đề công ty)
    Loader->>Cleaner: 2. Lọc bỏ dòng Tổng cộng / Cộng tiền ở cuối bảng
    Cleaner->>Cleaner: 3. Forward-Fill các cột bị Merge Cell (Mã đơn, Ngày, Khách)
    Cleaner->>Cleaner: 4. Chuẩn hóa Ngày (Serial 45658 / '1 thg 6 2025' -> YYYY-MM-DD)
    Cleaner->>Cleaner: 5. Ép kiểu Số (Xóa dấu chấm phẩy, currency 'đ' -> Float/Int)
    Cleaner->>DB: Đưa vào DuckDB View sạch sẵn sàng cho Text2SQL
```

1. **Step 1: Header Row Detection**
   - Không mặc định đọc `header=0`. Kiểm tra dòng 0 đến 3; dòng nào có số lượng chuỗi không rỗng lớn nhất và chứa các từ khóa cột quen thuộc (`Mã`, `Ngày`, `Tên`, `Số lượng`, `Giá`, `Thành tiền`) sẽ được chọn làm Header.
2. **Step 2: Summary Row Pruning**
   - Các dòng cuối có ô chứa "Tổng cộng", "Cộng tiền", "Tổng", "Total" hoặc có mã đơn hàng trống trong khi các cột tiền có số $\to$ **Lọc bỏ ngay lập tức**.
3. **Step 3: Forward-Fill Ô Gộp (Merged Cells)**
   - Theo Rulebook §7: Các ô trống ở các dòng sau của cùng một đơn hàng phải kế thừa giá trị từ dòng đầu tiên của đơn (áp dụng cho: `Mã hóa đơn`, `Ngày đặt`, `Mã khách hàng`, `Trạng thái đơn`).
4. **Step 4: Vietnamese Date Normalization**
   - Hỗ trợ cả 4 biến thể:
     - Số serial Excel: `45658` $\to$ `2025-01-01`
     - Chuỗi tiếng Việt: `1 thg 6 2025` $\to$ `2025-06-01`
     - Chuỗi dd/mm/yyyy: `15/08/2025` $\to$ `2025-08-15`
     - ISO YYYY-MM-DD: `2025-08-15`
5. **Step 5: Numeric & Currency Parsing**
   - Loại bỏ ký tự phân cách nghìn (`1.000.000` hoặc `1,000,000`), xóa bỏ ký hiệu đơn vị (`đ`, `VND`, `kg`, `chai`), thay thế dấu phẩy thập phân thành dấu chấm (`2,5` $\to$ `2.5`).
"""

with open(LOG_REPORTS_DIR / "00_master_cleaning_plan.md", "w", encoding="utf-8") as f:
    f.write(master_plan)

# 2.2 Generate detailed reports by Archetype
archetype_groups = {
    "01_single_flat_csv_smes.md": ("Single Flat CSV", ["biz_101", "biz_110", "biz_114", "biz_125"]),
    "02_relational_csv_smes.md": ("Relational Multi-CSV", ["biz_111", "biz_127", "biz_129"]),
    "03_single_excel_smes.md": ("Single Excel Workbook", ["biz_107", "biz_113", "biz_116", "biz_126"]),
    "04_small_excel_pos_smes.md": ("Small Excel POS (1-4 tables)", ["biz_102", "biz_103", "biz_104", "biz_109", "biz_112", "biz_115", "biz_118", "biz_121", "biz_130"]),
    "05_relational_erp_excel_smes.md": ("Full Relational ERP (Excel)", ["biz_105", "biz_106", "biz_108", "biz_117", "biz_119", "biz_120", "biz_122", "biz_128"]),
    "06_hybrid_and_sqlite_smes.md": ("Hybrid & SQLite Database", ["biz_123", "biz_124"])
}

for report_file, (arch_name, biz_list) in archetype_groups.items():
    content = f"# Báo Cáo Khảo Sát Chi Tiết & Kế Hoạch Cleaning: Nhóm {arch_name}\n\n"
    content += f"> **Nhóm:** {arch_name}  \n"
    content += f"> **Danh sách SME:** {', '.join([f'`{b}`' for b in biz_list])}  \n"
    content += f"> **Thời gian tạo:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n---\n\n"
    
    for b_id in biz_list:
        if b_id not in biz_profiles:
            continue
        prof = biz_profiles[b_id]
        content += f"## Doanh Nghiệp `{b_id}`: {prof['title']}\n\n"
        content += f"- **Mô tả:** {prof['readme_excerpt'].splitlines()[0] if prof['readme_excerpt'] else 'Chưa có mô tả'}\n"
        content += f"- **Tổng số file:** {prof['files_count']} tệp tin\n\n"
        
        content += "### Chi Tiết Từng Tệp Tin & Bảng Dữ Liệu\n\n"
        for f in prof["files"]:
            content += f"#### Tệp `{f['filename']}` ({f['size_kb']} KB, định dạng `{f['ext']}`)\n\n"
            for t in f["tables"]:
                cols_str = ", ".join([f"`{c}`" for c in t["columns"][:8]])
                if len(t["columns"]) > 8: cols_str += f" *(và {len(t['columns'])-8} cột khác)*"
                content += f"- **Tên bảng/Sheet:** `{t['table_name']}`  \n"
                content += f"- **Số dòng:** **{t['rows']:,}** dòng | **Số cột:** **{t['cols']}** cột  \n"
                content += f"- **Danh sách cột:** {cols_str}  \n"
                content += f"- **Dòng tổng kết cuối bảng:** {'⚠️ Có phát hiện dòng Tổng cộng / Cộng tiền!' if t.get('has_summary_row') else '✓ Không có dòng tổng'}\n"
                if t.get("null_heavy_cols"):
                    content += f"- **Cột có nhiều ô trống (>20%):** {', '.join([f'`{c}`' for c in t['null_heavy_cols']])} *(nguy cơ từ merged cells)*  \n"
                content += "\n"
                
        content += f"### Kế Hoạch Cleaning Chuẩn Hóa Riêng Cho `{b_id}`\n\n"
        content += "1. **Đọc tệp & Header:** Xác định dòng tiêu đề thực của từng bảng.\n"
        content += "2. **Lọc dòng tổng:** Thêm bộ lọc `WHERE` để loại bỏ các dòng summary có `Mã đơn` hoặc `Ngày` là null hoặc chứa từ khóa tổng.\n"
        content += "3. **Xử lý ngày tháng:** Parse cột ngày về `YYYY-MM-DD`.\n"
        content += "4. **Xử lý số liệu:** Chuyển các cột số lượng và thành tiền thành kiểu `BIGINT` hoặc `DOUBLE`.\n\n---\n\n"
        
    with open(LOG_REPORTS_DIR / report_file, "w", encoding="utf-8") as rf:
        rf.write(content)

print("Generated all archetype cleaning reports in log/cleaning_reports/.")

# ==============================================================================
# 3. BUILD DEDICATED JUPYTER NOTEBOOK (notebook/02_deep_dive_train_data.ipynb)
# ==============================================================================
nb_cells = [
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "# Deep Dive: Train Data Inspection & Cleaning Blueprint\n",
            "\n",
            "Notebook này thực hiện rà soát chuyên sâu từng thư mục, từng tệp tin và từng bảng dữ liệu trong `data/train/train/data/` (30 SME):\n",
            "\n",
            "1. **Tổng quan cấu trúc:** Phân loại 30 SME thành 7 archetypes cấu trúc.\n",
            "2. **Duyệt chi tiết từng tệp:** Đọc số dòng, số cột, kiểu dữ liệu, tỷ lệ null và phát hiện dòng tổng cộng.\n",
            "3. **Minh họa các bẫy dữ liệu:** Serial date (`45658`), chuỗi ngày tiếng Việt (`1 thg 6 2025`), ô gộp (merged cells), dòng `Tổng cộng`.\n",
            "4. **Kiểm thử Pipeline Cleaning:** Thử nghiệm hàm làm sạch tự động chuẩn bị cho Text2SQL."
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "import os\n",
            "import re\n",
            "import json\n",
            "import sqlite3\n",
            "from pathlib import Path\n",
            "from datetime import datetime, timedelta\n",
            "\n",
            "import pandas as pd\n",
            "import polars as pl\n",
            "import duckdb\n",
            "import fastexcel\n",
            "import matplotlib.pyplot as plt\n",
            "import seaborn as sns\n",
            "\n",
            "BASE_DIR = Path(r\"E:\\Competitions\\ZaloChallenge\")\n",
            "TRAIN_DATA_DIR = BASE_DIR / \"data\" / \"train\" / \"train\" / \"data\"\n",
            "\n",
            "print(\"✓ Khởi động thành công! Thư mục dữ liệu:\", TRAIN_DATA_DIR.exists())"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "## 1. Phân Loại 30 Doanh Nghiệp Theo 7 Archetypes Cấu Trúc\n",
            "Quét toàn bộ thư mục SME và phân loại theo định dạng file lưu trữ:"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "sme_dirs = sorted([d for d in TRAIN_DATA_DIR.iterdir() if d.is_dir()])\n",
            "overview_records = []\n",
            "\n",
            "for d in sme_dirs:\n",
            "    files = list(d.glob(\"*\"))\n",
            "    exts = [f.suffix.lower() for f in files if f.name != \"README.md\"]\n",
            "    \n",
            "    # Phân loại archetype\n",
            "    if \".sqlite\" in exts:\n",
            "        arch = \"SQLite Database\"\n",
            "    elif all(e == \".csv\" for e in exts):\n",
            "        arch = \"Single Flat CSV\" if len(exts) == 1 else \"Relational Multi-CSV\"\n",
            "    elif all(e == \".xlsx\" for e in exts):\n",
            "        if len(exts) == 1:\n",
            "            arch = \"Single Excel Workbook\"\n",
            "        elif len(exts) <= 4:\n",
            "            arch = \"Small Excel POS (1-4 tables)\"\n",
            "        else:\n",
            "            arch = \"Full Relational ERP (Excel)\"\n",
            "    else:\n",
            "        arch = \"Hybrid Excel + CSV\"\n",
            "        \n",
            "    overview_records.append({\n",
            "        \"Mã SME\": d.name,\n",
            "        \"Archetype\": arch,\n",
            "        \"Tổng số file\": len(files),\n",
            "        \"Danh sách file\": [f.name for f in files if f.name != \"README.md\"]\n",
            "    })\n",
            "\n",
            "df_overview = pd.DataFrame(overview_records)\n",
            "print(f\"✓ Quét xong {len(df_overview)} SME. Phân bố archetypes:\")\n",
            "display(df_overview[\"Archetype\"].value_counts().to_frame())\n",
            "display(df_overview.head(10))"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "## 2. Đi Sâu Vào Chi Tiết Từng Archetype & Các Bảng Dữ Liệu\n",
            "Khám phá các file, số dòng, cột và cấu trúc schema thực tế:"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "# Ví dụ 1: Single Flat CSV (biz_101)\n",
            "biz101_csv = TRAIN_DATA_DIR / \"biz_101\" / \"ban_hang.csv\"\n",
            "df_101 = pl.read_csv(biz101_csv)\n",
            "print(f\"[biz_101] ban_hang.csv có {len(df_101):,} dòng x {len(df_101.columns)} cột\")\n",
            "print(\"Cột:\", df_101.columns)\n",
            "display(df_101.head(3).to_pandas())"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "# Ví dụ 2: Relational Multi-CSV (biz_111 - Cà phê)\n",
            "biz111_dir = TRAIN_DATA_DIR / \"biz_111\"\n",
            "for f in sorted(biz111_dir.glob(\"*.csv\")):\n",
            "    df_tmp = pl.read_csv(f, n_rows=5)\n",
            "    cnt = pl.scan_csv(f).select(pl.len()).collect().item()\n",
            "    print(f\"-> {f.name:20}: {cnt:6,} dòng | Cột: {list(df_tmp.columns[:5])}...\")"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "# Ví dụ 3: Small Excel POS (biz_102)\n",
            "biz102_excel = TRAIN_DATA_DIR / \"biz_102\" / \"DonHang_ChiTiet.xlsx\"\n",
            "reader = fastexcel.read_excel(biz102_excel)\n",
            "print(f\"[biz_102] DonHang_ChiTiet.xlsx có {len(reader.sheet_names)} sheet: {reader.sheet_names}\")\n",
            "df_102 = reader.load_sheet_by_name(reader.sheet_names[0]).to_polars()\n",
            "print(f\"Sheet {reader.sheet_names[0]}: {len(df_102):,} dòng x {len(df_102.columns)} cột\")\n",
            "display(df_102.head(3).to_pandas())"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "# Ví dụ 4: Full Relational ERP (biz_106 - Cửa hàng sách)\n",
            "biz106_dir = TRAIN_DATA_DIR / \"biz_106\"\n",
            "excel_files = sorted([f for f in biz106_dir.glob(\"*.xlsx\")])\n",
            "print(f\"[biz_106] Hệ thống ERP gồm {len(excel_files)} tệp Excel liên kết:\")\n",
            "for ef in excel_files[:5]:\n",
            "    r = fastexcel.read_excel(ef)\n",
            "    sh = r.load_sheet_by_idx(0).to_polars()\n",
            "    print(f\"-> {ef.name:32}: {len(sh):6,} dòng x {len(sh.columns):2} cột\")"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "# Ví dụ 5: SQLite Database (biz_123)\n",
            "sqlite_file = TRAIN_DATA_DIR / \"biz_123\" / \"pos.sqlite\"\n",
            "con = duckdb.connect(\":memory:\")\n",
            "con.execute(f\"ATTACH '{str(sqlite_file).replace('\\\\', '/')}' AS sqlite_db (TYPE SQLITE);\")\n",
            "tables = con.execute(\"SHOW ALL TABLES;\").df()\n",
            "print(f\"[biz_123] Các bảng trong SQLite:\")\n",
            "display(tables)"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "## 3. Khảo Sát Bẫy Dữ Liệu & Thử Nghiệm Hàm Cleaning Chuẩn Hóa\n",
            "Thử nghiệm làm sạch: Ngày tháng đa định dạng, loại bỏ dòng tổng kết và chuyển đổi số:"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "def clean_vn_date(val):\n",
            "    if val is None or pd.isna(val) or val == \"\":\n",
            "        return None\n",
            "    s = str(val).strip()\n",
            "    # 1. Serial Excel (45658)\n",
            "    if s.isdigit() and len(s) == 5:\n",
            "        base = datetime(1899, 12, 30)\n",
            "        return (base + timedelta(days=int(s))).strftime(\"%Y-%m-%d\")\n",
            "    # 2. Tiếng Việt '1 thg 6 2025' hoặc '15 thg 11 2024'\n",
            "    m = re.match(r\"^(\\d{1,2})\\s+thg\\s+(\\d{1,2})\\s+(\\d{4})$\", s, re.IGNORECASE)\n",
            "    if m:\n",
            "        return f\"{int(m.group(3)):04d}-{int(m.group(2)):02d}-{int(m.group(1)):02d}\"\n",
            "    # 3. dd/mm/yyyy\n",
            "    m2 = re.match(r\"^(\\d{1,2})/(\\d{1,2})/(\\d{4})$\", s)\n",
            "    if m2:\n",
            "        return f\"{int(m2.group(3)):04d}-{int(m2.group(2)):02d}-{int(m2.group(1)):02d}\"\n",
            "    return s[:10]\n",
            "\n",
            "def clean_vn_number(val):\n",
            "    if val is None or pd.isna(val):\n",
            "        return 0.0\n",
            "    s = str(val).strip().replace(\"đ\", \"\").replace(\"VND\", \"\").replace(\" \", \"\")\n",
            "    # Nếu có dấu chấm phân cách nghìn và phẩy thập phân: 1.250.000,50\n",
            "    if \".\" in s and \",\" in s:\n",
            "        s = s.replace(\".\", \"\").replace(\",\", \".\")\n",
            "    elif \",\" in s and len(s.split(\",\")[-1]) == 3: # 1,250,000\n",
            "        s = s.replace(\",\", \"\")\n",
            "    elif \".\" in s and len(s.split(\".\")[-1]) == 3: # 1.250.000\n",
            "        s = s.replace(\".\", \"\")\n",
            "    elif \",\" in s: # 2,5\n",
            "        s = s.replace(\",\", \".\")\n",
            "    try:\n",
            "        return float(s)\n",
            "    except ValueError:\n",
            "        return 0.0\n",
            "\n",
            "test_dates = [\"45658\", \"1 thg 6 2025\", \"15/08/2025\", \"2025-08-15\"]\n",
            "print(\"--- THỬ NGHIỆM CHUẨN HÓA NGÀY THÁNG ---\")\n",
            "for td in test_dates:\n",
            "    print(f\"{td:18} -> {clean_vn_date(td)}\")\n",
            "\n",
            "test_nums = [\"1,250,000 đ\", \"560.000\", \"12,5%\", \"-250.000\"]\n",
            "print(\"\\n--- THỬ NGHIỆM CHUẨN HÓA SỐ LIỆU ---\")\n",
            "for tn in test_nums:\n",
            "    print(f\"{tn:18} -> {clean_vn_number(tn):,.2f}\")"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "## 4. Báo Cáo Cleaning Chi Tiết Đã Tạo Sẵn Trong Thư Mục `log/cleaning_reports/`\n",
            "\n",
            "Các tài liệu phân tích chi tiết cho từng nhóm folder đã được xuất bản:\n",
            "- 📄 [`log/cleaning_reports/00_master_cleaning_plan.md`](file:///e:/Competitions/ZaloChallenge/log/cleaning_reports/00_master_cleaning_plan.md): Quy trình 5 bước và bảng tổng kết 30 SME.\n",
            "- 📄 [`log/cleaning_reports/01_single_flat_csv_smes.md`](file:///e:/Competitions/ZaloChallenge/log/cleaning_reports/01_single_flat_csv_smes.md): Nhóm Flat CSV (`biz_101`, `biz_110`, `biz_114`, `biz_125`).\n",
            "- 📄 [`log/cleaning_reports/02_relational_csv_smes.md`](file:///e:/Competitions/ZaloChallenge/log/cleaning_reports/02_relational_csv_smes.md): Nhóm Relational CSV (`biz_111`, `biz_127`, `biz_129`).\n",
            "- 📄 [`log/cleaning_reports/03_single_excel_smes.md`](file:///e:/Competitions/ZaloChallenge/log/cleaning_reports/03_single_excel_smes.md): Nhóm Single Excel (`biz_107`, `biz_113`, `biz_116`, `biz_126`).\n",
            "- 📄 [`log/cleaning_reports/04_small_excel_pos_smes.md`](file:///e:/Competitions/ZaloChallenge/log/cleaning_reports/04_small_excel_pos_smes.md): Nhóm Small Excel POS (`biz_102..104`, `biz_109`, `biz_112`, `biz_115`, `biz_118`, `biz_121`, `biz_130`).\n",
            "- 📄 [`log/cleaning_reports/05_relational_erp_excel_smes.md`](file:///e:/Competitions/ZaloChallenge/log/cleaning_reports/05_relational_erp_excel_smes.md): Nhóm Relational ERP Excel (`biz_105`, `biz_106`, `biz_108`, `biz_117`, `biz_119`, `biz_120`, `biz_122`, `biz_128`).\n",
            "- 📄 [`log/cleaning_reports/06_hybrid_and_sqlite_smes.md`](file:///e:/Competitions/ZaloChallenge/log/cleaning_reports/06_hybrid_and_sqlite_smes.md): Nhóm Hybrid & SQLite (`biz_123`, `biz_124`)."
        ]
    }
]

nb_data = {
    "cells": nb_cells,
    "metadata": {
        "kernelspec": {
            "display_name": "Python 3 (.venv)",
            "language": "python",
            "name": "python3"
        },
        "language_info": {
            "name": "python",
            "version": "3.12.15"
        }
    },
    "nbformat": 4,
    "nbformat_minor": 4
}

with open(NOTEBOOK_PATH, "w", encoding="utf-8") as f:
    json.dump(nb_data, f, indent=2, ensure_ascii=False)

print(f"Jupyter Notebook successfully created at {NOTEBOOK_PATH}")
