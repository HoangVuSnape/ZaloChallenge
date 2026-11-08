# scripts/audit_csv_sql_files.py
# -*- coding: utf-8 -*-
"""
Deep-Dive Reader & Auditor for ALL 21 CSV files and SQLite database in data/train.
Reads every file, computes full column-by-column statistics, value distributions,
date ranges, numeric statistics, and dirty anomalies.
Outputs log/07_csv_and_sql_deep_dive_audit.md and creates notebook/03_csv_and_sql_deep_dive.ipynb.
"""

import os
import re
import json
import sqlite3
from pathlib import Path
from datetime import datetime

import polars as pl
import duckdb

BASE_DIR = Path(r"E:\Competitions\ZaloChallenge")
TRAIN_ROOT = BASE_DIR / "data" / "train"
OUTPUT_REPORT = BASE_DIR / "log" / "07_csv_and_sql_deep_dive_audit.md"
NOTEBOOK_PATH = BASE_DIR / "notebook" / "03_csv_and_sql_deep_dive.ipynb"

print("Auditing all CSV and SQLite files in data/train...")

# 1. FIND ALL CSV & SQLITE FILES
csv_files = sorted(list(TRAIN_ROOT.rglob("*.csv")))
sqlite_files = sorted(list(TRAIN_ROOT.rglob("*.sqlite")) + list(TRAIN_ROOT.rglob("*.db")))

print(f"Found {len(csv_files)} CSV files and {len(sqlite_files)} SQLite files.")

csv_audit_results = []

for cf in csv_files:
    rel_path = cf.relative_to(BASE_DIR)
    file_size_kb = round(cf.stat().st_size / 1024, 1)
    print(f"Reading CSV: {rel_path} ({file_size_kb} KB)...")
    
    try:
        # Load with string schema to safely inspect all dirty characters
        df = pl.read_csv(cf, infer_schema_length=0)
        row_cnt = df.height
        col_cnt = df.width
        cols = df.columns
        
        # Null counts
        null_counts = {c: df[c].null_count() for c in cols}
        
        # Profile categorical columns
        cat_stats = {}
        date_stats = {}
        num_stats = {}
        
        for c in cols:
            series = df[c].drop_nulls()
            if series.len() == 0:
                continue
            unique_cnt = series.n_unique()
            sample_vals = series.unique().head(8).to_list()
            
            # Check if column looks like status, unit, or category
            if any(k in c.lower() for k in ['status', 'kết quả', 'xử lý', 'trạng thái', 'đơn vị', 'loại', 'nhóm', 'phương thức', 'pttt']):
                val_counts = df[c].value_counts().sort("count", descending=True).head(6).to_dicts()
                cat_stats[c] = val_counts
                
            # Check if column looks like date
            elif any(k in c.lower() for k in ['ngày', 'date', 'thời gian', 'time']):
                date_stats[c] = {
                    "unique_dates": unique_cnt,
                    "sample_values": sample_vals[:5]
                }
                
            # Check if column looks numeric (money, quantity, price)
            elif any(k in c.lower() for k in ['tiền', 'giá', 'số lượng', 'so_luong', 'sl', 'quy ra', 'total', 'chưa trả', 'đã trả', 'da tra']):
                # Clean numeric values
                def try_float(v):
                    if v is None: return None
                    s = str(v).replace(',', '').replace('.', '').replace('đ', '').replace('VND', '').strip()
                    try: return float(s)
                    except: return None
                nums = [try_float(v) for v in series.head(1000).to_list()]
                nums = [n for n in nums if n is not None]
                if nums:
                    num_stats[c] = {
                        "min": min(nums),
                        "max": max(nums),
                        "avg": round(sum(nums)/len(nums), 1),
                        "sample_raw": sample_vals[:3]
                    }
                    
        # Check summary rows
        summary_rows_found = []
        for c in cols:
            matches = df.filter(pl.col(c).cast(pl.String).str.to_lowercase().str.contains("tổng|cộng|total")).head(3)
            if matches.height > 0:
                summary_rows_found.append({"col": c, "count": matches.height, "sample": matches[c].to_list()})
                
        csv_audit_results.append({
            "path": str(rel_path).replace("\\", "/"),
            "filename": cf.name,
            "folder": cf.parent.name,
            "size_kb": file_size_kb,
            "rows": row_cnt,
            "cols": col_cnt,
            "columns": cols,
            "null_counts": null_counts,
            "cat_stats": cat_stats,
            "date_stats": date_stats,
            "num_stats": num_stats,
            "summary_rows": summary_rows_found,
            "sample_head": df.head(2).to_dicts()
        })
    except Exception as e:
        csv_audit_results.append({
            "path": str(rel_path).replace("\\", "/"),
            "filename": cf.name,
            "folder": cf.parent.name,
            "error": str(e)
        })

# 2. AUDIT SQLITE DATABASE (pos.sqlite)
sqlite_audit_results = []
for sf in sqlite_files:
    rel_path = sf.relative_to(BASE_DIR)
    file_size_kb = round(sf.stat().st_size / 1024, 1)
    print(f"Auditing SQLite: {rel_path} ({file_size_kb} KB)...")
    
    conn = sqlite3.connect(sf)
    cur = conn.cursor()
    
    # Get all tables
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
    tables = [r[0] for r in cur.fetchall()]
    
    # Get all views
    cur.execute("SELECT name FROM sqlite_master WHERE type='view';")
    views = [r[0] for r in cur.fetchall()]
    
    tbl_details = []
    for t in tables:
        # Row count
        cur.execute(f"SELECT COUNT(*) FROM \"{t}\";")
        r_cnt = cur.fetchone()[0]
        
        # Columns & Types
        cur.execute(f"PRAGMA table_info(\"{t}\");")
        col_info = [{"name": r[1], "type": r[2], "notnull": bool(r[3]), "pk": bool(r[5])} for r in cur.fetchall()]
        col_names = [c["name"] for c in col_info]
        
        # Foreign keys
        cur.execute(f"PRAGMA foreign_key_list(\"{t}\");")
        fks = [{"from": r[3], "table": r[2], "to": r[4]} for r in cur.fetchall()]
        
        # Sample rows
        cur.execute(f"SELECT * FROM \"{t}\" LIMIT 2;")
        raw_samples = cur.fetchall()
        sample_dicts = [dict(zip(col_names, row)) for row in raw_samples]
        
        tbl_details.append({
            "table_name": t,
            "rows": r_cnt,
            "cols": len(col_names),
            "columns": col_info,
            "fks": fks,
            "sample_head": sample_dicts
        })
        
    conn.close()
    sqlite_audit_results.append({
        "path": str(rel_path).replace("\\", "/"),
        "filename": sf.name,
        "folder": sf.parent.name,
        "size_kb": file_size_kb,
        "total_tables": len(tables),
        "views": views,
        "tables": tbl_details
    })

print("Writing Markdown audit report...")

# 3. GENERATE MARKDOWN REPORT
report_md = f"""# Báo Cáo Khảo Sát Toàn Diện 21 Tệp CSV & Cơ Sở Dữ Liệu SQLite (data/train)

> **Thời điểm rà soát:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  
> **Phạm vi khảo sát:** 100% tệp tin `.csv` (21 tệp) và `.sqlite` (1 tệp) bên trong `data/train`.  
> **Mục tiêu:** Đi sâu vào từng cột, từng giá trị, phát hiện mọi bẫy dữ liệu (dòng rác, định dạng số, ngày tháng, khóa liên kết) để lập kế hoạch cleaning chuẩn xác.

---

## 1. Bảng Tổng Hợp 21 Tệp CSV

| STT | Thư Mục / Doanh Nghiệp | Tên Tệp CSV | Dung Lượng | Số Dòng | Số Cột | Bẫy Dữ Liệu / Điểm Lưu Ý |
|---|---|---|---:|---:|---:|---|
"""

for idx, r in enumerate(csv_audit_results, 1):
    if "error" in r:
        report_md += f"| {idx} | `{r['folder']}` | `{r['filename']}` | {r['size_kb']} KB | ⚠️ Lỗi | — | {r['error']} |\n"
        continue
    trap_note = []
    if r["summary_rows"]: trap_note.append(f"⚠️ Có {len(r['summary_rows'])} cột dính từ khóa tổng/cộng")
    if r.get("cat_stats"): trap_note.append(f"Phân loại: {list(r['cat_stats'].keys())[0]}")
    trap_str = "; ".join(trap_note) if trap_note else "✓ Cấu trúc chuẩn"
    report_md += f"| {idx} | `{r['folder']}` | `{r['filename']}` | {r['size_kb']} KB | **{r['rows']:,}** | **{r['cols']}** | {trap_str} |\n"

report_md += """
---

## 2. Khảo Sát Chi Tiết Từng Tệp CSV

"""

for r in csv_audit_results:
    if "error" in r:
        continue
    report_md += f"### Tệp: `{r['path']}` ({r['size_kb']} KB)\n\n"
    report_md += f"- **Quy mô:** **{r['rows']:,}** dòng x **{r['cols']}** cột\n"
    report_md += f"- **Danh sách cột & Tỷ lệ Null:**\n"
    for col in r["columns"]:
        n_cnt = r["null_counts"].get(col, 0)
        n_pct = (n_cnt / r["rows"] * 100) if r["rows"] > 0 else 0
        report_md += f"  - `{col}`: {n_cnt:,} null ({n_pct:.1f}%)\n"
        
    if r["cat_stats"]:
        report_md += "\n- **Phân bố giá trị các cột phân loại (Categorical Distributions):**\n"
        for col, dist in r["cat_stats"].items():
            dist_str = ", ".join([f"`{d[col]}` ({d['count']:,})" for d in dist])
            report_md += f"  - **{col}:** {dist_str}\n"
            
    if r["date_stats"]:
        report_md += "\n- **Đặc điểm cột Ngày tháng:**\n"
        for col, dinfo in r["date_stats"].items():
            report_md += f"  - **{col}:** {dinfo['unique_dates']:,} ngày khác nhau | Mẫu: {dinfo['sample_values']}\n"
            
    if r["num_stats"]:
        report_md += "\n- **Thống kê các cột Số / Tiền (Numeric Profile):**\n"
        for col, ninfo in r["num_stats"].items():
            report_md += f"  - **{col}:** Min = `{ninfo['min']:,.0f}`, Max = `{ninfo['max']:,.0f}`, Avg = `{ninfo['avg']:,.0f}` | Dạng chuỗi gốc: `{ninfo['sample_raw']}`\n"
            
    if r["summary_rows"]:
        report_md += "\n- **⚠️ CẢNH BÁO DÒNG RÁC / DÒNG TỔNG CỘNG PHÁT HIỆN:**\n"
        for sr in r["summary_rows"]:
            report_md += f"  - Cột `{sr['col']}` xuất hiện các giá trị: `{sr['sample']}`\n"
            
    report_md += "\n- **Mẫu 2 bản ghi đầu tiên (JSON):**\n```json\n"
    report_md += json.dumps(r["sample_head"], ensure_ascii=False, indent=2, default=str)
    report_md += "\n```\n\n---\n\n"

# 4. SECTION 3: SQLITE AUDIT
report_md += """## 3. Khảo Sát Chi Tiết Cơ Sở Dữ Liệu SQLite (`biz_123/pos.sqlite`)

"""
for s in sqlite_audit_results:
    report_md += f"- **Đường dẫn:** `{s['path']}` ({s['size_kb']} KB, ~18 MB)\n"
    report_md += f"- **Tổng số bảng quan hệ:** **{s['total_tables']} bảng**\n"
    report_md += f"- **Views:** {s['views'] if s['views'] else 'Không có views'}\n\n"
    
    report_md += "| Bảng SQLite | Số Dòng | Số Cột | Khóa Chính (PK) | Khóa Ngoại (Foreign Keys) |\n"
    report_md += "|---|---:|---:|---|---|\n"
    for t in s["tables"]:
        pk_cols = [c["name"] for c in t["columns"] if c["pk"]]
        pk_str = ", ".join(pk_cols) if pk_cols else "—"
        fk_str = ", ".join([f"{fk['from']} -> {fk['table']}({fk['to']})" for fk in t["fks"]]) if t["fks"] else "—"
        report_md += f"| `{t['table_name']}` | **{t['rows']:,}** | {t['cols']} | `{pk_str}` | `{fk_str}` |\n"
        
    report_md += "\n### Chi Tiết Cột & Mẫu Dữ Liệu Từng Bảng Trong SQLite\n\n"
    for t in s["tables"]:
        report_md += f"#### Bảng `{t['table_name']}` ({t['rows']:,} dòng)\n"
        col_desc = ", ".join([f"`{c['name']}` ({c['type']})" for c in t["columns"]])
        report_md += f"- **Cột:** {col_desc}\n"
        report_md += "- **Mẫu bản ghi:**\n```json\n"
        report_md += json.dumps(t["sample_head"], ensure_ascii=False, indent=2, default=str)
        report_md += "\n```\n\n"

with open(OUTPUT_REPORT, "w", encoding="utf-8") as f:
    f.write(report_md)

print(f"Report written to {OUTPUT_REPORT}")

# ==============================================================================
# 4. BUILD DEDICATED JUPYTER NOTEBOOK (notebook/03_csv_and_sql_deep_dive.ipynb)
# ==============================================================================
nb_cells = [
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "# Khảo Sát Chuyên Sâu 21 Tệp CSV & Cơ Sở Dữ Liệu SQLite (data/train)\n",
            "\n",
            "Notebook này đọc trực tiếp và kiểm chứng từng tệp tin `.csv` (21 tệp) và `.sqlite` (1 tệp) của tập Train:\n",
            "1. **21 tệp CSV:** Đọc bằng Polars, tính toán thống kê cột, phân bố giá trị categorical, dải ngày và phân tích dòng rác.\n",
            "2. **SQLite Database (`biz_123/pos.sqlite`):** Truy vấn toàn bộ 17 bảng quan hệ bằng DuckDB SQL."
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "import os\n",
            "import sqlite3\n",
            "from pathlib import Path\n",
            "import polars as pl\n",
            "import duckdb\n",
            "import pandas as pd\n",
            "import matplotlib.pyplot as plt\n",
            "import seaborn as sns\n",
            "\n",
            "BASE_DIR = Path(r\"E:\\Competitions\\ZaloChallenge\")\n",
            "TRAIN_DIR = BASE_DIR / \"data\" / \"train\"\n",
            "print(\"✓ Khởi động thành công! Đường dẫn dữ liệu train:\", TRAIN_DIR)"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "## 1. Đọc và Kiểm Tra Chi Tiết Nhóm Tệp CSV\n",
            "Load danh sách 21 tệp CSV bằng Polars và tổng hợp quy mô:"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "csv_paths = sorted(list(TRAIN_DIR.rglob(\"*.csv\")))\n",
            "csv_summary = []\n",
            "\n",
            "for p in csv_paths:\n",
            "    df = pl.read_csv(p, infer_schema_length=0)\n",
            "    csv_summary.append({\n",
            "        \"Doanh nghiệp\": p.parent.name,\n",
            "        \"Tên file\": p.name,\n",
            "        \"Dung lượng (KB)\": round(p.stat().st_size / 1024, 1),\n",
            "        \"Số dòng\": df.height,\n",
            "        \"Số cột\": df.width,\n",
            "        \"Cột đầu\": list(df.columns[:4])\n",
            "    })\n",
            "\n",
            "df_csv_sum = pd.DataFrame(csv_summary)\n",
            "print(f\"✓ Đã nạp thành công 21 tệp CSV (Tổng {df_csv_sum['Số dòng'].sum():,} dòng dữ liệu):\")\n",
            "display(df_csv_sum)"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "### Xem chi tiết dữ liệu mẫu của các CSV giao dịch lớn (`biz_101`, `biz_111`, `biz_125`):"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "# biz_101 (56,501 dòng)\n",
            "df_101 = pl.read_csv(TRAIN_DIR / \"train\" / \"data\" / \"biz_101\" / \"ban_hang.csv\", infer_schema_length=0)\n",
            "print(\"--- [biz_101] ban_hang.csv (5 dòng đầu) ---\")\n",
            "display(df_101.head(5).to_pandas())\n",
            "print(\"Phân bố trạng thái:\", df_101['Kết quả'].value_counts().to_dicts())\n",
            "\n",
            "# biz_111: Hệ thống POS nhiều bảng CSV (đơn hàng, chi tiết, khách hàng, sản phẩm, thanh toán)\n",
            "df_111_don = pl.read_csv(TRAIN_DIR / \"train\" / \"data\" / \"biz_111\" / \"don_hang.csv\", infer_schema_length=0)\n",
            "df_111_ct = pl.read_csv(TRAIN_DIR / \"train\" / \"data\" / \"biz_111\" / \"chi_tiet_don.csv\", infer_schema_length=0)\n",
            "print(\"\\n--- [biz_111] don_hang.csv (3 dòng đầu) ---\")\n",
            "display(df_111_don.head(3).to_pandas())\n",
            "print(\"--- [biz_111] chi_tiet_don.csv (3 dòng đầu) ---\")\n",
            "display(df_111_ct.head(3).to_pandas())"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "## 2. Khảo Sát Cơ Sở Dữ Liệu SQLite (`biz_123/pos.sqlite`)\n",
            "Dùng DuckDB kết nối trực tiếp vào file SQLite để truy vấn cấu trúc bảng và khóa liên kết:"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "sqlite_file = TRAIN_DIR / \"train\" / \"data\" / \"biz_123\" / \"pos.sqlite\"\n",
            "con = duckdb.connect(\":memory:\")\n",
            "con.execute(f\"ATTACH '{str(sqlite_file).replace('\\\\', '/')}' AS pos (TYPE SQLITE);\")\n",
            "\n",
            "# Danh sách bảng trong pos.sqlite\n",
            "tbl_df = con.sql(\"\"\"\n",
            "SELECT table_name, estimated_size AS approx_rows\n",
            "FROM duckdb_tables()\n",
            "WHERE database_name = 'pos'\n",
            "ORDER BY table_name;\n",
            "\"\"\").df()\n",
            "\n",
            "print(f\"✓ pos.sqlite gồm {len(tbl_df)} bảng:\")\n",
            "display(tbl_df)"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "# Truy vấn mẫu kết hợp giữa Hóa đơn, Chi tiết hóa đơn và Hàng hóa trong SQLite bằng SQL\n",
            "sql_sample = con.sql(\"\"\"\n",
            "SELECT \n",
            "    hd.MaHoaDon, \n",
            "    hd.NgayLap, \n",
            "    hd.TinhTrang, \n",
            "    hd.TongThanhToan,\n",
            "    ct.SL, \n",
            "    ct.TriGia,\n",
            "    sp.TenGoi,\n",
            "    sp.DanhMuc\n",
            "FROM pos.don_hang hd\n",
            "JOIN pos.chi_tiet_don ct ON hd.MaHoaDon = ct.MaHoaDon\n",
            "JOIN pos.san_pham sp ON ct.MaHangHoa = sp.MaHangHoa\n",
            "LIMIT 10;\n",
            "\"\"\").df()\n",
            "\n",
            "print(\"--- KẾT QUẢ TRUY VẤN LIÊN BẢNG TRONG SQLITE ---\")\n",
            "display(sql_sample)"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "--- \n",
            "## 3. Xem Báo Cáo Phân Tích Chi Tiết 21 Tệp CSV & SQLite\n",
            "Tài liệu phân tích chi tiết toàn bộ từng cột, tỷ lệ null và các giá trị phân loại đã được lưu tại:\n",
            "📄 [`log/07_csv_and_sql_deep_dive_audit.md`](file:///e:/Competitions/ZaloChallenge/log/07_csv_and_sql_deep_dive_audit.md)"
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
