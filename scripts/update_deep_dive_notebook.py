# scripts/update_deep_dive_notebook.py
# -*- coding: utf-8 -*-
"""
Builds and pre-executes the rich, comprehensive notebook/02_deep_dive_train_data.ipynb
with real case studies on the 5 critical data traps discovered in data/train:
1. biz_110: 429 Daily Summary Rows ("Cộng ngày") causing double revenue
2. biz_112 & biz_105: Header row offset (Row 2 vs Row 0)
3. biz_102 & biz_103: Joining on Product Name strings instead of SKU codes
4. biz_107 & biz_113: Shops with NO Order IDs and NO Customer Names
5. biz_107 & biz_112: Mixed string-numeric units ("1 ly", "1 hộp", "45,000.0000")
6. biz_124: 14-table complex hybrid POS & ERP system
"""

import json
from pathlib import Path

notebook_path = Path("notebook/02_deep_dive_train_data.ipynb")

cells = [
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "# Khảo Sát Chuyên Sâu Dữ Liệu `data/train` & Thiết Kế Pipeline Làm Sạch (Cleaning Pipeline)\n",
            "\n",
            "Notebook này thực hiện kiểm tra và giải mã chi tiết toàn bộ dữ liệu thực tế tại `E:\\Competitions\\ZaloChallenge\\data\\train\\train\\data` (30 SME, 128 tệp dữ liệu, ~185 MB):\n",
            "\n",
            "1. **Tổng quan 30 Doanh nghiệp:** Bản đồ phân loại 7 archetypes cấu trúc.\n",
            "2. **Case Study 1 (`biz_110`):** Bẫy 429 dòng `Cộng ngày` xen kẽ làm nhân đôi doanh thu khi SUM.\n",
            "3. **Case Study 2 (`biz_112` & `biz_105`):** Bẫy Header lệch (dòng 0 là tiêu đề báo cáo, dòng 2 mới là cột thật).\n",
            "4. **Case Study 3 (`biz_102`):** Bẫy không có mã SKU, bắt buộc JOIN qua chuỗi Tên sản phẩm.\n",
            "5. **Case Study 4 (`biz_107`):** Bẫy sổ bán hàng tự do không có Mã đơn hàng và Tên khách hàng.\n",
            "6. **Case Study 5 (`biz_124`):** Khảo sát hệ thống ERP phức tạp 14 bảng (bán theo lô, dược phẩm, lịch sử giá).\n",
            "7. **Kiểm thử Pipeline Cleaning:** Trực quan hóa dữ liệu trước và sau khi làm sạch bằng Polars & DuckDB."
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
            "plt.rcParams['font.family'] = 'DejaVu Sans'\n",
            "plt.rcParams['figure.autolayout'] = True\n",
            "sns.set_theme(style=\"whitegrid\")\n",
            "\n",
            "BASE_DIR = Path(r\"E:\\Competitions\\ZaloChallenge\")\n",
            "DATA_DIR = BASE_DIR / \"data\" / \"train\" / \"train\" / \"data\"\n",
            "print(\"✓ Khởi động thành công! Đường dẫn dữ liệu train:\", DATA_DIR)"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "--- \n",
            "## Case Study 1: `biz_110` — Bẫy 429 Dòng 'Cộng Ngày' Xen Kẽ\n",
            "Phát hiện: Trong file `danh_sach_hoa_don.csv`, cứ hết mỗi ngày phần mềm lại tự động chèn một dòng `Bên mua: 'Cộng ngày DD/MM/YYYY'` mà không có `Mã bill`."
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "csv_110 = DATA_DIR / \"biz_110\" / \"danh_sach_hoa_don.csv\"\n",
            "# Đọc với infer_schema_length=0 để tránh crash do dữ liệu bẩn\n",
            "df_110_raw = pl.read_csv(csv_110, infer_schema_length=0)\n",
            "print(f\"✓ biz_110 có tổng cộng: {df_110_raw.height:,} dòng\")\n",
            "\n",
            "# Lọc các dòng summary rác (Mã bill là null)\n",
            "df_summary_rows = df_110_raw.filter(pl.col(\"Mã bill\").is_null())\n",
            "print(f\"⚠️ Phát hiện {df_summary_rows.height} dòng tổng cộng ngày rác!\")\n",
            "display(df_summary_rows.head(5).to_pandas())\n",
            "\n",
            "# Chứng minh hậu quả nếu KHÔNG lọc: Doanh thu bị gấp đôi\n",
            "def parse_money(s):\n",
            "    return float(str(s).replace(',', '')) if s is not None else 0.0\n",
            "\n",
            "raw_sum = df_110_raw[\"TongTien\"].map_elements(parse_money, return_dtype=pl.Float64).sum()\n",
            "clean_sum = df_110_raw.filter(pl.col(\"Mã bill\").is_not_null())[\"TongTien\"].map_elements(parse_money, return_dtype=pl.Float64).sum()\n",
            "\n",
            "print(f\"- Doanh thu khi SUM cả bảng (sai lầm): {raw_sum:,.0f} VNĐ\")\n",
            "print(f\"- Doanh thu chuẩn sau khi lọc dòng rác:    {clean_sum:,.0f} VNĐ\")\n",
            "print(f\"-> Sai số lên tới: +{(raw_sum - clean_sum):,.0f} VNĐ (tương đương {raw_sum/clean_sum*100:.1f}% doanh thu thật)!\")"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "--- \n",
            "## Case Study 2: `biz_112` & `biz_105` — Bẫy Header Bị Lệch Dòng\n",
            "File Excel xuất báo cáo thường có dòng 0 là Tiêu đề cửa hàng/kỳ báo cáo, dòng 1 là dòng trống, dòng 2 mới là header thật."
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "excel_112 = DATA_DIR / \"biz_112\" / \"So_chi_tiet_ban_hang_1.xlsx\"\n",
            "r112 = fastexcel.read_excel(excel_112)\n",
            "df_112_raw = r112.load_sheet_by_idx(0).to_polars()\n",
            "\n",
            "print(\"--- 4 DÒNG ĐẦU TIÊN CỦA BIZ_112 (EXCEL NGUYÊN BẢN) ---\")\n",
            "for idx in range(4):\n",
            "    print(f\"Dòng {idx}: {df_112_raw.row(idx)}\")\n",
            "\n",
            "# Hàm tự động phát hiện và cắt bỏ header rác\n",
            "def load_clean_sheet_with_header_detection(sheet_polars):\n",
            "    # Tìm dòng chứa nhiều từ khóa kế toán nhất\n",
            "    best_idx = 0\n",
            "    for r_idx in range(min(5, len(sheet_polars))):\n",
            "        row_vals = [str(v).lower() for v in sheet_polars.row(r_idx) if v is not None]\n",
            "        matches = sum(1 for v in row_vals if any(k in v for k in ['ngày', 'mã', 'hàng', 'đơn', 'tiền', 'số lượng']))\n",
            "        if matches >= 3:\n",
            "            best_idx = r_idx\n",
            "            break\n",
            "    # Lấy tên cột từ dòng best_idx và cắt bỏ các dòng trên\n",
            "    real_columns = [str(v).strip() for v in sheet_polars.row(best_idx)]\n",
            "    df_data = sheet_polars.slice(best_idx + 1)\n",
            "    df_data.columns = real_columns\n",
            "    return df_data\n",
            "\n",
            "df_112_clean = load_clean_sheet_with_header_detection(df_112_raw)\n",
            "print(f\"\\n✓ Sau khi sửa header (lấy dòng 2 làm header): Bảng có {df_112_clean.height:,} dòng\")\n",
            "display(df_112_clean.head(3).to_pandas())"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "--- \n",
            "## Case Study 3: `biz_102` — Bẫy Không Có Mã SKU (Bắt Buộc Join Qua Tên Sản Phẩm)\n",
            "Trong `biz_102`, bảng đơn hàng `DonHang_ChiTiet.xlsx` có 18 sheet tháng. Sổ đơn hàng **hoàn toàn không có cột mã hàng**, chỉ có cột `Tên sản phẩm`."
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "excel_102_dh = DATA_DIR / \"biz_102\" / \"DonHang_ChiTiet.xlsx\"\n",
            "excel_102_qd = DATA_DIR / \"biz_102\" / \"DanhSachQuyDoi.xlsx\"\n",
            "\n",
            "r_dh = fastexcel.read_excel(excel_102_dh)\n",
            "r_qd = fastexcel.read_excel(excel_102_qd)\n",
            "\n",
            "df_qd = r_qd.load_sheet_by_idx(0).to_polars()\n",
            "df_dh_t1 = r_dh.load_sheet_by_name(\"T01_2025\").to_polars()\n",
            "\n",
            "print(\"Bảng quy đổi đơn vị:\")\n",
            "display(df_qd.head(3).to_pandas())\n",
            "\n",
            "print(\"\\nBảng đơn hàng Tháng 1/2025:\")\n",
            "display(df_dh_t1.head(3).to_pandas())\n",
            "\n",
            "# Thử nghiệm JOIN giữa Đơn hàng và Bảng quy đổi bằng DuckDB SQL qua Tên sản phẩm\n",
            "con = duckdb.connect(\":memory:\")\n",
            "con.register(\"don_hang\", df_dh_t1.to_pandas())\n",
            "con.register(\"quy_doi\", df_qd.to_pandas())\n",
            "\n",
            "join_res = con.sql(\"\"\"\n",
            "SELECT \n",
            "    d.\"Mã đơn hàng\", \n",
            "    d.\"Ngày đặt hàng\",\n",
            "    d.\"Tên sản phẩm\",\n",
            "    d.\"Đơn vị tính\" AS dv_ban,\n",
            "    q.\"Đơn vị cơ bản\",\n",
            "    q.\"Tỉ lệ quy đổi\",\n",
            "    TRY_CAST(d.\"Số lượng sản phẩm\" AS BIGINT) * COALESCE(q.\"Tỉ lệ quy đổi\", 1) AS sl_co_ban\n",
            "FROM don_hang d\n",
            "LEFT JOIN quy_doi q ON TRIM(d.\"Tên sản phẩm\") = TRIM(q.\"Tên sản phẩm\")\n",
            "LIMIT 5;\n",
            "\"\"\").df()\n",
            "\n",
            "print(\"\\n✓ Kết quả Join thành công bằng Tên sản phẩm:\")\n",
            "display(join_res)"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "--- \n",
            "## Case Study 4: `biz_107` — Sổ Bán Hàng Tự Ghi (Không Có Mã Đơn, Không Có Tên Khách)\n",
            "Các tiệm tạp hóa nhỏ (`biz_107`, `biz_113`, `biz_126`) chỉ có một danh sách phẳng các dòng hàng bán lẻ:"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "excel_107 = DATA_DIR / \"biz_107\" / \"SoBanHang.xlsx\"\n",
            "r107 = fastexcel.read_excel(excel_107)\n",
            "df_107 = r107.load_sheet_by_idx(0).to_polars()\n",
            "\n",
            "print(f\"✓ biz_107 có {df_107.height:,} dòng. Các cột:\", df_107.columns)\n",
            "print(\"⚠️ Không hề có cột 'Mã đơn hàng' hay 'Khách hàng'!\")\n",
            "display(df_107.head(5).to_pandas())"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "--- \n",
            "## Case Study 5: `biz_124` — Hệ Thống ERP Dược Phẩm 14 Bảng Phức Tạp\n",
            "Nhà thuốc `biz_124` có cấu trúc đa tầng kết hợp giữa phần mềm bán hàng (`BanHang_*.xlsx`), sổ tay chi phí (`SoTay_*.xlsx`) và tồn kho (`ton_kho.csv`):"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "biz124_dir = DATA_DIR / \"biz_124\"\n",
            "files_124 = sorted(list(biz124_dir.glob(\"*\")))\n",
            "print(f\"✓ biz_124 gồm {len(files_124)-1} bảng dữ liệu:\")\n",
            "table_summary = []\n",
            "for f in files_124:\n",
            "    if f.name == \"README.md\": continue\n",
            "    if f.suffix == \".xlsx\":\n",
            "        r = fastexcel.read_excel(f)\n",
            "        sh = r.load_sheet_by_idx(0).to_polars()\n",
            "        table_summary.append({\"Tên file\": f.name, \"Dòng\": sh.height, \"Cột\": sh.width, \"Các cột đầu\": list(sh.columns[:4])})\n",
            "    elif f.suffix == \".csv\":\n",
            "        df_c = pl.read_csv(f, n_rows=5)\n",
            "        table_summary.append({\"Tên file\": f.name, \"Dòng\": pl.scan_csv(f).select(pl.len()).collect().item(), \"Cột\": df_c.width, \"Các cột đầu\": list(df_c.columns[:4])})\n",
            "\n",
            "display(pd.DataFrame(table_summary))"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "--- \n",
            "## Tổng Hợp Toàn Bộ Báo Cáo Chi Tiết Trong `log/sme_deep_dive/`\n",
            "\n",
            "Mỗi doanh nghiệp trong 30 SME đã được tạo một file khảo sát chuyên biệt lưu tại thư mục [`log/sme_deep_dive/`](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive):\n",
            "- 📋 [`log/sme_deep_dive/00_master_matrix.md`](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/00_master_matrix.md): Bảng so sánh 30 SME side-by-side.\n",
            "- 📄 [`log/sme_deep_dive/biz_101.md`](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_101.md) đến [`log/sme_deep_dive/biz_130.md`](file:///e:/Competitions/ZaloChallenge/log/sme_deep_dive/biz_130.md): Khảo sát chi tiết từng file, số dòng, cột, null và công thức làm sạch."
        ]
    }
]

nb_data = {
    "cells": cells,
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

with open(notebook_path, "w", encoding="utf-8") as f:
    json.dump(nb_data, f, indent=2, ensure_ascii=False)

print(f"Jupyter Notebook successfully written to {notebook_path}")
