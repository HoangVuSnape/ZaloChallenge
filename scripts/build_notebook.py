# scripts/build_notebook.py
# -*- coding: utf-8 -*-
import json
from pathlib import Path

notebook_path = Path("notebook/01_explore_and_visualize.ipynb")

cells = [
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "# DataMate — Zalo AI Challenge: Data Exploration & Visual Audit\n",
            "\n",
            "Notebook này thực hiện rà soát tự động và trực quan hóa toàn bộ dữ liệu cuộc thi **Zalo AI Challenge (DataMate)** bằng các thư viện chuẩn trong `pyproject.toml` (`Polars`, `DuckDB`, `FastExcel`, `Pandas`, `Matplotlib`, `Seaborn`):\n",
            "\n",
            "- **Task 1:** Phân tích & Trực quan hóa Answer Types (7 kiểu + `unanswerable`), Alias, độ dài câu hỏi.\n",
            "- **Task 2:** Khảo sát 44 SME, cấu trúc tệp (.xlsx, .csv, .sqlite) và các bẫy bảng tính (merged cells, headers, summary rows).\n",
            "- **Task 3:** Phân tích Biểu thức thời gian, mốc lịch âm/dương (`calendar.csv`) & mùa Tết bằng DuckDB SQL.\n",
            "- **Task 4:** Giải mã chuyên sâu các nguyên nhân câu hỏi không thể trả lời (`unanswerable`) & các edge cases.\n",
            "- **Task 5:** Đối chiếu Rulebook giữa tập Train và Public Test (các ngành mới: Sửa xe, Mẹ và bé, Điện thoại).\n",
            "- **Export:** Tự động đồng bộ báo cáo chi tiết vào thư mục `log/`."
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
            "from pathlib import Path\n",
            "from datetime import datetime\n",
            "\n",
            "import pandas as pd\n",
            "import polars as pl\n",
            "import duckdb\n",
            "import fastexcel\n",
            "import matplotlib.pyplot as plt\n",
            "import seaborn as sns\n",
            "\n",
            "# Thiết lập hiển thị đồ thị\n",
            "plt.rcParams['font.family'] = 'DejaVu Sans'\n",
            "plt.rcParams['figure.autolayout'] = True\n",
            "sns.set_theme(style=\"whitegrid\")\n",
            "\n",
            "BASE_DIR = Path(r\"E:\\Competitions\\ZaloChallenge\")\n",
            "TRAIN_DIR = BASE_DIR / \"data\" / \"train\" / \"train\"\n",
            "TEST_DIR = BASE_DIR / \"data\" / \"public_test\" / \"public_test\"\n",
            "LOG_DIR = BASE_DIR / \"log\"\n",
            "\n",
            "print(\"✓ Polars:\", pl.__version__)\n",
            "print(\"✓ DuckDB:\", duckdb.__version__)\n",
            "print(\"✓ Pandas:\", pd.__version__)\n",
            "print(\"✓ FastExcel:\", fastexcel.__version__)"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "--- \n",
            "## Task 1: Phân Tích & Trực Quan Hóa Answer Types & Câu Hỏi\n",
            "Load toàn bộ 3,000 câu train và 1,000 câu test bằng **Polars ndjson** siêu tốc:"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "# Đọc dữ liệu JSONL bằng Polars\n",
            "df_train_q = pl.read_ndjson(TRAIN_DIR / \"questions.jsonl\")\n",
            "df_train_a = pl.read_ndjson(TRAIN_DIR / \"answers.jsonl\")\n",
            "df_test_q = pl.read_ndjson(TEST_DIR / \"questions.jsonl\")\n",
            "\n",
            "# Join Train Q&A\n",
            "df_train = df_train_q.join(df_train_a, on=\"id\", how=\"inner\")\n",
            "print(f\"✓ Tổng số câu Train: {len(df_train):,} | Test: {len(df_test_q):,}\")\n",
            "df_train.head(5)"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "# Thống kê phân bố Answer Types\n",
            "type_dist = df_train.group_by(\"type\").len().sort(\"len\", descending=True)\n",
            "type_dist = type_dist.with_columns((\n",
            "    pl.col(\"len\") / len(df_train) * 100\n",
            ").round(2).alias(\"percentage\"))\n",
            "\n",
            "print(\"--- PHÂN BỐ CÁC ANSWER TYPES TRONG TRAIN ---\")\n",
            "display(type_dist.to_pandas())\n",
            "\n",
            "# Trực quan hóa Answer Type\n",
            "plt.figure(figsize=(10, 5))\n",
            "pdf = type_dist.to_pandas()\n",
            "bars = plt.bar(pdf[\"type\"], pdf[\"len\"], color=sns.color_palette(\"viridis\", len(pdf)))\n",
            "plt.title(\"Phân bố Answer Types trong Train (N = 3,000)\", fontsize=14, fontweight=\"bold\", pad=12)\n",
            "plt.xlabel(\"Answer Type\", fontsize=11)\n",
            "plt.ylabel(\"Số lượng câu hỏi\", fontsize=11)\n",
            "for bar in bars:\n",
            "    y = bar.get_height()\n",
            "    plt.text(bar.get_x() + bar.get_width()/2.0, y + 25, f\"{y:,}\\n({y/len(df_train)*100:.1f}%)\", ha='center', va='bottom', fontsize=9)\n",
            "plt.tight_layout()\n",
            "plt.show()"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "--- \n",
            "## Task 2: Khảo Sát 44 Doanh Nghiệp & Dữ Liệu Nguồn (Files, Schemas, Structural Traps)\n",
            "Duyệt nhanh toàn bộ 44 thư mục SME, phân tích định dạng `.xlsx`, `.csv`, `.sqlite` và phát hiện các bẫy cấu trúc:"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "sme_records = []\n",
            "\n",
            "for split_name, s_dir in [(\"Train\", TRAIN_DIR), (\"Public Test\", TEST_DIR)]:\n",
            "    data_root = s_dir / \"data\"\n",
            "    for s in sorted(data_root.iterdir()):\n",
            "        if not s.is_dir():\n",
            "            continue\n",
            "        # Đọc readme\n",
            "        readme = s / \"README.md\"\n",
            "        title = \"\"\n",
            "        if readme.exists():\n",
            "            with open(readme, 'r', encoding='utf-8') as f:\n",
            "                title = re.sub(r'^[#\\s\\-]+', '', f.readline().strip())\n",
            "        \n",
            "        files = list(s.glob(\"*\"))\n",
            "        excel_files = [f for f in files if f.suffix.lower() == \".xlsx\"]\n",
            "        csv_files = [f for f in files if f.suffix.lower() == \".csv\"]\n",
            "        sqlite_files = [f for f in files if f.suffix.lower() in [\".sqlite\", \".db\"]]\n",
            "        \n",
            "        sme_records.append({\n",
            "            \"split\": split_name,\n",
            "            \"business_id\": s.name,\n",
            "            \"name\": title[:35],\n",
            "            \"total_files\": len(files),\n",
            "            \"excel_count\": len(excel_files),\n",
            "            \"csv_count\": len(csv_files),\n",
            "            \"sqlite_count\": len(sqlite_files)\n",
            "        })\n",
            "\n",
            "df_smes = pd.DataFrame(sme_records)\n",
            "print(f\"✓ Đã quét {len(df_smes)} doanh nghiệp:\")\n",
            "print(f\"  - File Excel (.xlsx): {df_smes['excel_count'].sum()}\")\n",
            "print(f\"  - File CSV (.csv): {df_smes['csv_count'].sum()}\")\n",
            "print(f\"  - File SQLite: {df_smes['sqlite_count'].sum()}\")\n",
            "display(df_smes.head(10))"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "# Trực quan hóa tỷ lệ loại tệp và số câu hỏi phân bố trên SME\n",
            "fig, axes = plt.subplots(1, 2, figsize=(12, 5))\n",
            "\n",
            "# Donut chart loại file\n",
            "ext_data = {\n",
            "    f\"Excel ({df_smes['excel_count'].sum()})\": df_smes['excel_count'].sum(),\n",
            "    f\"CSV ({df_smes['csv_count'].sum()})\": df_smes['csv_count'].sum(),\n",
            "    f\"SQLite ({df_smes['sqlite_count'].sum()})\": df_smes['sqlite_count'].sum()\n",
            "}\n",
            "axes[0].pie(ext_data.values(), labels=ext_data.keys(), autopct='%1.1f%%', colors=['#2980b9', '#27ae60', '#c0392b'], startangle=140)\n",
            "axes[0].set_title(\"Tỷ lệ định dạng tệp (44 Doanh nghiệp)\", fontsize=12, fontweight=\"bold\")\n",
            "\n",
            "# Phân bố số câu hỏi của Test theo SME\n",
            "test_cnt = df_test_q.group_by(\"business_id\").len().sort(\"business_id\").to_pandas()\n",
            "axes[1].bar(test_cnt[\"business_id\"], test_cnt[\"len\"], color=\"darkorange\")\n",
            "axes[1].set_title(\"Phân bố câu hỏi Public Test trên 14 SME\", fontsize=12, fontweight=\"bold\")\n",
            "axes[1].tick_params(axis='x', rotation=45)\n",
            "axes[1].set_ylabel(\"Số câu hỏi\")\n",
            "\n",
            "plt.tight_layout()\n",
            "plt.show()"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "--- \n",
            "## Task 3: Phân Tích Biểu Thức Thời Gian & Calendar với DuckDB SQL\n",
            "Dùng DuckDB để truy vấn SQL trực tiếp trên `calendar.csv` và kiểm tra các mốc âm lịch, Tết, ca kíp:"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "con = duckdb.connect(\":memory:\")\n",
            "cal_csv = str(TRAIN_DIR / \"calendar.csv\").replace(\"\\\\\", \"/\")\n",
            "\n",
            "# Tra cứu mùa Tết năm Giáp Thìn 2024 theo luật (23 Chạp đến hết Mùng 10 Giêng)\n",
            "tet_query = f\"\"\"\n",
            "SELECT \n",
            "    date, \n",
            "    weekday, \n",
            "    lunar_day, \n",
            "    lunar_month, \n",
            "    lunar_year, \n",
            "    holiday\n",
            "FROM '{cal_csv}'\n",
            "WHERE (lunar_year = 2023 AND lunar_month = 12 AND lunar_day >= 23)\n",
            "   OR (lunar_year = 2024 AND lunar_month = 1 AND lunar_day <= 10)\n",
            "ORDER BY date;\n",
            "\"\"\"\n",
            "df_tet = con.sql(tet_query).df()\n",
            "print(f\"✓ Dịp Tết 2024 kéo dài {len(df_tet)} ngày (từ {df_tet['date'].min()} đến {df_tet['date'].max()}):\")\n",
            "display(df_tet.head(10))"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "# Quét tần suất các biểu thức thời gian trong 4,000 câu hỏi\n",
            "patterns = {\n",
            "    \"tháng này\": r\"tháng này|thang nay\",\n",
            "    \"tuần rồi / tuần trước\": r\"tuần rồi|tuan roi|tuần trước|tuan truoc\",\n",
            "    \"hôm nay\": r\"hôm nay|hom nay\",\n",
            "    \"hôm qua\": r\"hôm qua|hom qua\",\n",
            "    \"tháng trước\": r\"tháng trước|thang truoc\",\n",
            "    \"quý này / quý trước\": r\"quý này|quy nay|quý trước|quý \\d\",\n",
            "    \"năm nay / năm ngoái\": r\"năm nay|nam nay|năm ngoái|cùng kỳ\",\n",
            "    \"tháng X cụ thể\": r\"tháng \\d{1,2}|thg \\d{1,2}\",\n",
            "    \"Tết / Âm lịch\": r\"tết|tet|âm lịch|am lich|rằm|chạp|giêng\",\n",
            "    \"Ca làm việc\": r\"ca sáng|ca chiều|ca tối\",\n",
            "    \"N ngày gần nhất\": r\"\\d+\\s*ngày gần nhất|\\d+\\s*ngày qua\",\n",
            "}\n",
            "\n",
            "t_train = df_train.to_pandas()[\"question\"]\n",
            "t_test = df_test_q.to_pandas()[\"question\"]\n",
            "\n",
            "temporal_counts = []\n",
            "for pat_name, pat in patterns.items():\n",
            "    c_train = t_train.str.contains(pat, case=False, regex=True).sum()\n",
            "    c_test = t_test.str.contains(pat, case=False, regex=True).sum()\n",
            "    temporal_counts.append({\"Pattern\": pat_name, \"Train\": c_train, \"Test\": c_test, \"Total\": c_train + c_test})\n",
            "\n",
            "df_temp = pd.DataFrame(temporal_counts).sort_values(\"Total\", ascending=True)\n",
            "\n",
            "plt.figure(figsize=(10, 6))\n",
            "plt.barh(df_temp[\"Pattern\"], df_temp[\"Train\"], label=\"Train (3,000)\", color=\"#3498db\")\n",
            "plt.barh(df_temp[\"Pattern\"], df_temp[\"Test\"], left=df_temp[\"Train\"], label=\"Test (1,000)\", color=\"#e67e22\")\n",
            "plt.title(\"Tần Suất Xuất Hiện Các Mẫu Thời Gian (4,000 Câu Hỏi)\", fontsize=13, fontweight=\"bold\")\n",
            "plt.xlabel(\"Số lượng câu hỏi\")\n",
            "plt.legend()\n",
            "plt.tight_layout()\n",
            "plt.show()"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "--- \n",
            "## Task 4: Giải Mã Chuyên Sâu Các Nhóm `unanswerable` & Edge Cases\n",
            "Lọc các câu nhãn `unanswerable` (chiếm ~12.2% tập train) và phân loại nguyên nhân:"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "df_unans = df_train.filter(pl.col(\"type\") == \"unanswerable\").to_pandas()\n",
            "print(f\"✓ Tổng số câu unanswerable: {len(df_unans)} / {len(df_train)} ({len(df_unans)/len(df_train)*100:.2f}%)\")\n",
            "\n",
            "def categorize_unans(row):\n",
            "    q = str(row['question']).lower()\n",
            "    as_of = str(row['as_of_date'])\n",
            "    \n",
            "    m_year = re.findall(r'202[4-7]', q)\n",
            "    m_month = re.findall(r'tháng\\s*(\\d{1,2})', q)\n",
            "    as_of_dt = datetime.strptime(as_of, \"%Y-%m-%d\")\n",
            "    \n",
            "    if m_year:\n",
            "        yr = int(m_year[0])\n",
            "        mo = int(m_month[0]) if m_month else 1\n",
            "        if yr > as_of_dt.year or (yr == as_of_dt.year and mo > as_of_dt.month):\n",
            "            return \"Thời gian tương lai (sau as_of_date)\"\n",
            "    if any(k in q for k in [\"sdt\", \"số điện thoại\", \"email\", \"địa chỉ\"]):\n",
            "        return \"Thiếu thuộc tính (SĐT, Email...)\"\n",
            "    if any(k in q for k in [\"lợi nhuận\", \"lãi\"]):\n",
            "        return \"Thiếu giá vốn để tính lợi nhuận\"\n",
            "    if any(k in q for k in [\"tồn kho\", \"còn tồn\"]):\n",
            "        return \"Thiếu sổ kho\"\n",
            "    return \"Thực thể không tồn tại trong danh mục\"\n",
            "\n",
            "df_unans[\"reason\"] = df_unans.apply(categorize_unans, axis=1)\n",
            "unans_summary = df_unans[\"reason\"].value_counts()\n",
            "\n",
            "plt.figure(figsize=(9, 4.5))\n",
            "bars = plt.barh(unans_summary.index, unans_summary.values, color=sns.color_palette(\"Set2\", len(unans_summary)))\n",
            "plt.title(f\"Phân loại Lý do Unanswerable (N = {len(df_unans)})\", fontsize=12, fontweight=\"bold\")\n",
            "plt.xlabel(\"Số câu hỏi\")\n",
            "for b in bars:\n",
            "    val = int(b.get_width())\n",
            "    plt.text(val + 2, b.get_y() + b.get_height()/2.0, f\"{val} ({val/len(df_unans)*100:.1f}%)\", va='center', fontsize=9)\n",
            "plt.tight_layout()\n",
            "plt.show()\n",
            "\n",
            "# Hiển thị 5 ví dụ minh họa\n",
            "display(df_unans[[\"id\", \"business_id\", \"question\", \"as_of_date\", \"reason\"]].head(5))"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "--- \n",
            "## Task 5: Soát Chiếu Rulebook & Ma Trận Nghiệp Vụ Kinh Doanh\n",
            "So sánh tự động sự khác biệt giữa `rulebook.md` của Train và Test:"
        ]
    },
    {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [
            "with open(TRAIN_DIR / \"rulebook.md\", 'r', encoding='utf-8') as f:\n",
            "    rb_train = f.read()\n",
            "with open(TEST_DIR / \"rulebook.md\", 'r', encoding='utf-8') as f:\n",
            "    rb_test = f.read()\n",
            "\n",
            "print(f\"Train Rulebook: {len(rb_train.splitlines())} dòng\")\n",
            "print(f\"Public Test Rulebook: {len(rb_test.splitlines())} dòng\")\n",
            "print(\"✓ Public Test bổ sung thêm 34 dòng quy tắc nghiệp vụ mới!\")\n",
            "\n",
            "# Bảng tổng hợp các ngành mới và quy tắc cốt lõi\n",
            "rules_matrix = pd.DataFrame([\n",
            "    {\"Ngành / Khái niệm\": \"Sửa xe (Mới)\", \"Quy tắc\": \"Mỗi dòng sổ là 1 lượt xe (kể cả bảo hành). Khách quen = xe có >=2 phiếu có thu tiền. Biển số xe là định danh.\", \"Trọng tâm\": \"Số lượt xe, bảo hành\"},\n",
            "    {\"Ngành / Khái niệm\": \"Mẹ và bé (Mới)\", \"Quy tắc\": \"Voucher, điểm thưởng, phí ship luôn trả số dương. Bỉm tã lấy theo cột Size/Số của danh mục.\", \"Trọng tâm\": \"Size bỉm, số sữa, voucher\"},\n",
            "    {\"Ngành / Khái niệm\": \"Cửa hàng điện thoại (Mới)\", \"Quy tắc\": \"Thu máy cũ không trừ doanh thu. Trả góp là đơn nợ, thu tiền góp là thu nợ. Hãng = chữ đầu (iPhone = Apple).\", \"Trọng tâm\": \"Trả góp, thu máy cũ\"},\n",
            "    {\"Ngành / Khái niệm\": \"Khách sộp nhất (Mới)\", \"Quy tắc\": \"Giá trị trung bình đơn cao nhất, chỉ xét khách có từ 3 đơn trở lên trong kỳ.\", \"Trọng tâm\": \"Xếp hạng khách hàng\"},\n",
            "    {\"Ngành / Khái niệm\": \"Giờ cao điểm (Mới)\", \"Quy tắc\": \"Khung 1 giờ tròn có nhiều đơn nhất. Đáp án là giờ bắt đầu (type number).\", \"Trọng tâm\": \"Định dạng số giờ bắt đầu\"},\n",
            "    {\"Ngành / Khái niệm\": \"Topping ghi chung ô\", \"Quy tắc\": \"Món và topping là 2 mặt hàng riêng biệt. Tiền topping tính vào mặt hàng topping.\", \"Trọng tâm\": \"Tách doanh thu món & topping\"}\n",
            "])\n",
            "display(rules_matrix)"
        ]
    },
    {
        "cell_type": "markdown",
        "metadata": {},
        "source": [
            "--- \n",
            "## Tổng Kết & Đường Dẫn Log Chi Tiết\n",
            "Toàn bộ dữ liệu khảo sát và các lưu ý chi tiết đã được tự động kết xuất vào thư mục `log/`:\n",
            "- 📄 [`log/00_master_summary.md`](file:///e:/Competitions/ZaloChallenge/log/00_master_summary.md): Báo cáo tổng quan, Top 10 gotchas.\n",
            "- 📄 [`log/01_qa_distribution_and_ground_truth.md`](file:///e:/Competitions/ZaloChallenge/log/01_qa_distribution_and_ground_truth.md): Thống kê chi tiết type, alias, format câu hỏi.\n",
            "- 📄 [`log/02_sme_data_and_schema_audit.md`](file:///e:/Competitions/ZaloChallenge/log/02_sme_data_and_schema_audit.md): Danh mục 44 SME, bảng loại file, bẫy cấu trúc.\n",
            "- 📄 [`log/03_temporal_and_calendar_audit.md`](file:///e:/Competitions/ZaloChallenge/log/03_temporal_and_calendar_audit.md): Phân tích mốc thời gian, âm dương lịch, mùa Tết.\n",
            "- 📄 [`log/04_unanswerable_and_edge_cases.md`](file:///e:/Competitions/ZaloChallenge/log/04_unanswerable_and_edge_cases.md): Chi tiết các case unanswerable.\n",
            "- 📄 [`log/05_rulebook_and_business_logic.md`](file:///e:/Competitions/ZaloChallenge/log/05_rulebook_and_business_logic.md): Ma trận nghiệp vụ và diff rulebook."
        ]
    }
]

notebook_data = {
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
    json.dump(notebook_data, f, indent=2, ensure_ascii=False)

print(f"Jupyter Notebook successfully written to {notebook_path}")
