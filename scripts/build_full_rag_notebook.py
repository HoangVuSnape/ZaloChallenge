import json
from pathlib import Path

def md_cell(source):
    return {
        "cell_type": "markdown",
        "metadata": {},
        "source": [line + "\n" for line in source.splitlines()]
    }

def code_cell(source):
    return {
        "cell_type": "code",
        "metadata": {},
        "execution_count": None,
        "outputs": [],
        "source": [line + "\n" for line in source.splitlines()]
    }

nb = {
    "nbformat": 4,
    "nbformat_minor": 5,
    "metadata": {
        "kernelspec": {
            "display_name": "Python 3",
            "language": "python",
            "name": "python3"
        },
        "language_info": {
            "name": "python",
            "version": "3.10.0"
        }
    },
    "cells": []
}

# ------------------------------------------------------------------------------
# Cell 0: Title & Overview
# ------------------------------------------------------------------------------
nb["cells"].append(md_cell("""# 🏆 Zalo AI Challenge 2024 · DataMate Track
## Production-Grade Per-Business Tabular RAG Inference Pipeline (All 14 Shops Supported)

**Kiến trúc giải pháp hoàn chỉnh được tối ưu hóa:**
1. **Dynamic Multi-Source Ingestion**:
   - Tự động nạp **Excel (.xlsx, .xls)**, **CSV (.csv)**, và **SQLite (.sqlite, .db)**.
   - Hỗ trợ đầy đủ cả 14 shop trong Public Test (`dev_001` đến `dev_014`) bao gồm shop dùng SQLite (`dev_006`) và shop dùng CSV lớn (`dev_007`, `dev_009`, `dev_010`).
2. **Smart Header & Serial Date Detection**:
   - Tự động bỏ qua title banner báo cáo ('Sổ chi tiết bán hàng', 'Từ ngày đến ngày') và phát hiện header thật sự (kể cả multi-row header ở dòng 2 như `dev_004`).
   - Tự động chuyển đổi số ngày Excel serial (ví dụ `46143` -> `2026-05-01`).
3. **Tabular Data Cleaner**:
   - Chuẩn hóa cột số (`105k` -> `105000`, `10.000đ` -> `10000`, `3 ly` -> `3`).
   - Chuẩn hóa tên cột sang ASCII snake_case (`ma_don_hang`, `thanh_tien`, `so_luong`, `ngay`, `trang_thai`).
4. **Monthly Workbook Consolidation**:
   - Tự động hợp nhất các sheet tháng (`T01-2025`, `T02-2025`...) hoặc các file tháng rời rạc thành một bảng tổng thể `ban_hang` và view `v_sales`, `v_order_items`.
5. **README Domain Knowledge Injection**:
   - Tự động trích xuất các quy tắc riêng của từng shop từ file `README.md` (ví dụ: `dev_004` quy định 1 bó ống PVC = 10 cây, `dev_013` quy định voucher ghi số âm...) và nạp trực tiếp vào Prompt.
6. **Temporal Resolution**:
   - Tra cứu `calendar.csv` và `as_of_date` để xác định chính xác khoảng ngày cho 'hôm nay', 'tuần rồi', 'tháng này', 'Tết'.
7. **Self-Correction Retry Loop**:
   - Tự động retry và sửa lỗi SQL nếu gặp lỗi cú pháp DuckDB.
8. **Calibrated Abstention Gate**:
   - Khi SQL lỗi hoặc kết quả rỗng, tự động nộp `type: 'abstain'` (0 điểm) để **triệt tiêu hoàn toàn điểm phạt -1**!
"""))

# ------------------------------------------------------------------------------
# Cell 1: Dependencies
# ------------------------------------------------------------------------------
nb["cells"].append(code_cell("""# Cell 1: Cài đặt thư viện cần thiết
!pip install -q duckdb pandas openpyxl requests tqdm
print("✓ Dependencies installed successfully!")
"""))

# ------------------------------------------------------------------------------
# Cell 2: Configuration & API Key
# ------------------------------------------------------------------------------
nb["cells"].append(code_cell("""# Cell 2: Cấu hình OpenRouter API và Model
import os
import time
import requests
from kaggle_secrets import UserSecretsClient

try:
    user_secrets = UserSecretsClient()
    OPENROUTER_API_KEY = user_secrets.get_secret("OPENROUTER_API_KEY")
    os.environ["OPENROUTER_API_KEY"] = OPENROUTER_API_KEY
    print("✓ Đã đọc OPENROUTER_API_KEY từ Kaggle Secrets!")
except Exception as e:
    OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
    if not OPENROUTER_API_KEY:
        print("⚠️ Chưa tìm thấy key trong Kaggle Secrets! Bạn có thể gán trực tiếp vào biến OPENROUTER_API_KEY bên dưới.")
        # OPENROUTER_API_KEY = "sk-or-v1-..."

# Model cấu hình: model tối ưu cho SQL và xử lý tiếng Việt
MODEL_NAME = "qwen/qwen-2.5-coder-32b-instruct"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

print(f"✓ Model ID: {MODEL_NAME}")
print(f"✓ Endpoint: {OPENROUTER_URL}")
"""))

# ------------------------------------------------------------------------------
# Cell 3: Dynamic Path Discovery
# ------------------------------------------------------------------------------
nb["cells"].append(code_cell("""# Cell 3: Tự động tìm kiếm đường dẫn dữ liệu trên Kaggle
import glob
from pathlib import Path

print("=== Đang quét các file trong /kaggle/input ===")
search_roots = ["/kaggle/input", "."]

questions_path = None
calendar_path = None
rulebook_path = None
data_dir = None

for root in search_roots:
    all_files = glob.glob(f"{root}/**/*", recursive=True)
    for f in all_files:
        f_p = Path(f)
        if not f_p.is_file():
            continue
        fname = f_p.name.lower()
        if fname == "questions.jsonl" and questions_path is None:
            questions_path = f_p
        elif fname == "calendar.csv" and calendar_path is None:
            calendar_path = f_p
        elif fname == "rulebook.md" and rulebook_path is None:
            rulebook_path = f_p

    # Tìm thư mục chứa dev_001 ... dev_014
    for f in all_files:
        f_p = Path(f)
        if f_p.is_dir() and (f_p / "dev_001").exists():
            data_dir = f_p
            break

print(f"  • questions.jsonl : {questions_path}")
print(f"  • calendar.csv    : {calendar_path}")
print(f"  • rulebook.md     : {rulebook_path}")
print(f"  • data_dir        : {data_dir}")

if not questions_path:
    raise FileNotFoundError("Không tìm thấy questions.jsonl! Hãy kiểm tra lại Input Datasets.")
"""))

# ------------------------------------------------------------------------------
# Cell 4: Smart Data Cleaner & Ingestion
# ------------------------------------------------------------------------------
nb["cells"].append(code_cell("""# Cell 4: Smart Cleaner Engine (Phát hiện Header, chuẩn hóa số, ngày, cột)
import re
import unicodedata
import datetime
import pandas as pd
import duckdb

def sanitize_col(name: str) -> str:
    \"\"\"Chuyển tên cột tiếng Việt sang ASCII snake_case chuẩn SQL.\"\"\"
    if not name or not str(name).strip():
        return "col"
    text = str(name).strip()
    text = re.sub(r'([a-z0-9])([A-Z])', r'\\1_\\2', text)
    v_map = {
        'à':'a','á':'a','ả':'a','ã':'a','ạ':'a',
        'ă':'a','ằ':'a','ắ':'a','ẳ':'a','ẵ':'a','ặ':'a',
        'â':'a','ầ':'a','ấ':'a','ẩ':'a','ẫ':'a','ậ':'a',
        'è':'e','é':'e','ẻ':'e','ẽ':'e','ẹ':'e',
        'ê':'e','ề':'e','ế':'e','ể':'e','ễ':'e','ệ':'e',
        'ì':'i','í':'i','ỉ':'i','ĩ':'i','ị':'i',
        'ò':'o','ó':'o','ỏ':'o','õ':'o','ọ':'o',
        'ô':'o','ồ':'o','ố':'o','ổ':'o','ỗ':'o','ộ':'o',
        'ơ':'o','ờ':'o','ớ':'o','ở':'o','ỡ':'o','ợ':'o',
        'ù':'u','ú':'u','ủ':'u','ũ':'u','ụ':'u',
        'ư':'u','ừ':'u','ứ':'u','ử':'u','ữ':'u','ự':'u',
        'ỳ':'y','ý':'y','ỷ':'y','ỹ':'y','ỵ':'y',
        'đ':'d','Đ':'d'
    }
    for k, v in v_map.items():
        text = text.replace(k, v).replace(k.upper(), v.upper())
    text = unicodedata.normalize('NFKD', text)
    text = ''.join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r'[^a-zA-Z0-9_]', '_', text).lower()
    text = re.sub(r'_+', '_', text).strip('_')
    return text or "col"

def parse_numeric_val(val):
    \"\"\"Chuẩn hóa số tiền, số lượng có hậu tố k, tr, đ, ly, bao, dấu phẩy/chấm.\"\"\"
    if pd.isna(val) or val is None:
        return None
    if isinstance(val, (int, float)):
        return val
    s = str(val).strip()
    if not s or s.lower() in ('nan', 'none', 'null', '-'):
        return None
    s_lower = s.lower().replace(' ', '')
    
    m_tr = re.match(r'^(\d+(?:[.,]\d+)?)\s*(?:tr|trieu)\s*(\d{1,3})?$', s_lower)
    if m_tr:
        g1 = m_tr.group(1).replace(',', '.')
        g2 = m_tr.group(2)
        if g2:
            g2_dec = g2.ljust(3, '0')[:3]
            val_f = float(f"{int(float(g1))}.{g2_dec}") * 1_000_000
        else:
            val_f = float(g1) * 1_000_000
        return int(round(val_f))
        
    m_k = re.match(r'^(\d+(?:[.,]\d+)?)\s*k\s*(\d{1,3})?$', s_lower)
    if m_k:
        g1 = m_k.group(1).replace(',', '.')
        g2 = m_k.group(2)
        if g2:
            g2_dec = g2.ljust(3, '0')[:3]
            val_f = float(f"{int(float(g1))}.{g2_dec}") * 1_000
        else:
            val_f = float(g1) * 1_000
        return int(round(val_f))
    
    s_clean = re.sub(r'[đĐvndVND\s]', '', s_lower)
    s_clean = re.sub(r'[^0-9,\.\-]', '', s_clean)
    if not s_clean:
        return None
    
    if ',' in s_clean and '.' in s_clean:
        s_clean = s_clean.replace(',', '')
    elif ',' in s_clean:
        parts = s_clean.split(',')
        if len(parts) == 2 and len(parts[1]) == 3:
            s_clean = s_clean.replace(',', '')
        elif len(parts) == 2 and len(parts[1]) <= 2:
            s_clean = s_clean.replace(',', '.')
        else:
            s_clean = s_clean.replace(',', '')
    elif '.' in s_clean:
        parts = s_clean.split('.')
        if len(parts) == 2 and len(parts[1]) == 3:
            s_clean = s_clean.replace('.', '')
        elif len(parts) > 2:
            s_clean = s_clean.replace('.', '')
            
    try:
        num = float(s_clean)
        return int(num) if num.is_integer() else num
    except Exception:
        return None

def parse_date_val(val):
    \"\"\"Chuẩn hóa ngày sang ISO YYYY-MM-DD (hỗ trợ cả Excel serials và ngày tiếng Việt dạng '1 thg 1 2025').\"\"\"
    if pd.isna(val) or val is None:
        return None
    if isinstance(val, (datetime.datetime, datetime.date, pd.Timestamp)):
        return val.strftime('%Y-%m-%d')
    if isinstance(val, (int, float)) and 40000 <= val <= 55000:
        return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(val))).isoformat()
    s = str(val).strip()
    if s.isdigit() and 40000 <= int(s) <= 55000:
        return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(s))).isoformat()
    m_vn = re.match(r'^(\d{1,2})\s+thg\s+(\d{1,2})\s+(\d{4})', s, re.IGNORECASE)
    if m_vn:
        d, mth, y = m_vn.groups()
        return f"{y}-{int(mth):02d}-{int(d):02d}"
    m = re.match(r'^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})', s)
    if m:
        d, mth, y = m.groups()
        return f'{y}-{int(mth):02d}-{int(d):02d}'
    m2 = re.match(r'^(\d{4})[/.-](\d{1,2})[/.-](\d{1,2})', s)
    if m2:
        y, mth, d = m2.groups()
        return f'{y}-{int(mth):02d}-{int(d):02d}'
    return s[:10]

def clean_and_standardize_df(df: pd.DataFrame) -> pd.DataFrame:
    \"\"\"Chuẩn hóa tên cột và làm sạch kiểu dữ liệu tối ưu tốc độ.\"\"\"
    if df.empty:
        return df
    df.columns = [sanitize_col(c) for c in df.columns]
    for col in df.columns:
        if pd.api.types.is_numeric_dtype(df[col]):
            continue
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            df[col] = df[col].dt.strftime('%Y-%m-%d')
            continue
        if any(k in col for k in ['ngay', 'date', 'thoi_gian', 'created']):
            df[col] = df[col].apply(parse_date_val)
        elif any(k in col for k in ['tien', 'gia', 'phi', 'luong', 'tong', 'no', 'don', 'sl', 'thanh', 'quy_doi']):
            df[col] = df[col].apply(parse_numeric_val)
        if any(k in col for k in ['ma_don', 'stt', 'so_ct', 'ma_bill', 'so_phieu']):
            df[col] = df[col].ffill()
    return df

def read_smart_sheet(xl: pd.ExcelFile, sheet_name) -> pd.DataFrame:
    \"\"\"Tự động phát hiện Header thực sự và làm sạch toàn bộ sheet (đọc 1 lần duy nhất).\"\"\"
    try:
        df_raw = xl.parse(sheet_name, header=None)
        if df_raw.empty:
            return pd.DataFrame()
        best_row = 0
        max_valid = 0
        for idx in range(min(15, len(df_raw))):
            row = df_raw.iloc[idx]
            valid = sum(1 for v in row if pd.notna(v) and str(v).strip() and not str(v).strip().lower().startswith(('sổ', 'từ ngày', 'báo cáo', 'bảng kê', 'thời gian:')))
            if valid > max_valid:
                max_valid = valid
                best_row = idx
        df_raw.columns = [str(c) if pd.notna(c) else "" for c in df_raw.iloc[best_row]]
        df = df_raw.iloc[best_row+1:].reset_index(drop=True)
        return clean_and_standardize_df(df)
    except Exception as e:
        print(f"  Lỗi đọc sheet {sheet_name}: {e}")
        return pd.DataFrame()

print("✓ Smart Data Cleaner Engine đã sẵn sàng!")
"""))

# ------------------------------------------------------------------------------
# Cell 5: Per-Business Ingestion & Cache (Supporting SQLite, CSV, XLSX)
# ------------------------------------------------------------------------------
nb["cells"].append(code_cell("""# Cell 5: Quản lý DuckDB Connection và nạp dữ liệu riêng biệt cho từng Shop (Hỗ trợ SQLite, CSV, Excel)
import sqlite3

class BusinessDatabaseManager:
    \"\"\"Nạp và cache dữ liệu DuckDB cho từng cơ sở kinh doanh (business_id).\"\"\"
    
    def __init__(self, data_root: Path, calendar_csv: Path = None):
        self.data_root = Path(data_root)
        self.calendar_csv = Path(calendar_csv) if calendar_csv else None
        self.cache = {}
        self.schema_cache = {}
        self.readme_cache = {}

    def get_connection(self, business_id: str):
        if business_id in self.cache:
            return self.cache[business_id], self.schema_cache[business_id], self.readme_cache[business_id]
        
        con = duckdb.connect(database=":memory:")
        biz_dir = self.data_root / business_id
        if not biz_dir.exists():
            matches = list(self.data_root.glob(f"**/{business_id}"))
            if matches:
                biz_dir = matches[0]
            else:
                raise FileNotFoundError(f"Không tìm thấy thư mục cho {business_id} trong {self.data_root}")
        
        # 1. Đăng ký calendar table
        if self.calendar_csv and self.calendar_csv.exists():
            cal_df = pd.read_csv(self.calendar_csv)
            con.register("calendar", cal_df)
        
        # 2. Đọc README.md
        readme_text = ""
        readme_file = biz_dir / "README.md"
        if readme_file.exists():
            with open(readme_file, "r", encoding="utf-8", errors="ignore") as f:
                readme_text = f.read()
        self.readme_cache[business_id] = readme_text[:2500]
        
        # 3. Nạp SQLite database nếu có (dev_006)
        for sqf in biz_dir.glob("*.sqlite"):
            try:
                scon = sqlite3.connect(str(sqf))
                cur = scon.cursor()
                cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
                for t in [r[0] for r in cur.fetchall()]:
                    tdf = pd.read_sql_query(f"SELECT * FROM {t}", scon)
                    con.register(sanitize_col(t), clean_and_standardize_df(tdf))
                scon.close()
            except Exception as e:
                print(f"  Lỗi nạp SQLite {sqf}: {e}")
        
        # 4. Nạp CSV files nếu có (dev_007, dev_009, dev_010, dev_003)
        for cf in biz_dir.glob("*.csv"):
            tname = sanitize_col(cf.stem)
            try:
                cdf = pd.read_csv(cf, dtype=str)
                con.register(tname, clean_and_standardize_df(cdf))
            except Exception as e:
                print(f"  Lỗi nạp CSV {cf}: {e}")
        
        # 5. Nạp Excel files
        sales_dfs = []
        excel_files = list(biz_dir.glob("*.xlsx")) + list(biz_dir.glob("*.xls"))
        for xf in excel_files:
            stem = sanitize_col(xf.stem)
            try:
                xl = pd.ExcelFile(xf)
                # Kiểm tra xem có phải file chứa nhiều sheet tháng (dev_004, dev_012, dev_013, dev_014)
                is_monthly = len(xl.sheet_names) > 3 and any(re.match(r't\d+', s.lower()) for s in xl.sheet_names)
                if is_monthly:
                    m_dfs = []
                    for sname in xl.sheet_names:
                        if re.match(r't\d+', sname.lower()):
                            sdf = read_smart_sheet(xl, sname)
                            if not sdf.empty:
                                m_dfs.append(sdf)
                        else:
                            sdf = read_smart_sheet(xl, sname)
                            if not sdf.empty:
                                con.register(sanitize_col(sname), sdf)
                    if m_dfs:
                        combined_m = pd.concat(m_dfs, ignore_index=True)
                        sales_dfs.append(combined_m)
                        con.register(stem, combined_m)
                else:
                    for sname in xl.sheet_names:
                        sdf = read_smart_sheet(xl, sname)
                        if sdf.empty:
                            continue
                        tname = stem if len(xl.sheet_names) == 1 else f"{stem}__{sanitize_col(sname)}"
                        con.register(tname, sdf)
                        if any(k in tname for k in ['ban_hang', 'don_hang', 'banhang', 'so_chi_tiet_ban_hang', 'chi_tiet_hoa_don', 'hoadon', 'hoa_don', 'chitiet']):
                            sales_dfs.append(sdf)
            except Exception as e:
                print(f"  Lỗi nạp Excel {xf}: {e}")
        
        # 6. Hợp nhất bảng ban_hang và tạo views v_sales, v_order_items
        tables = [r[0] for r in con.execute("SHOW TABLES;").fetchall()]
        if sales_dfs:
            all_sales = pd.concat(sales_dfs, ignore_index=True)
            con.register("ban_hang", all_sales)
            con.execute("CREATE OR REPLACE VIEW v_sales AS SELECT * FROM ban_hang;")
            con.execute("CREATE OR REPLACE VIEW v_order_items AS SELECT * FROM ban_hang;")
        elif "chi_tiet_hoa_don" in tables:
            con.execute("CREATE OR REPLACE VIEW ban_hang AS SELECT * FROM chi_tiet_hoa_don;")
            con.execute("CREATE OR REPLACE VIEW v_sales AS SELECT * FROM chi_tiet_hoa_don;")
            con.execute("CREATE OR REPLACE VIEW v_order_items AS SELECT * FROM chi_tiet_hoa_don;")
        elif any("hoa_don" in t for t in tables):
            hd_tables = [t for t in tables if "hoa_don" in t]
            con.execute(f"CREATE OR REPLACE VIEW ban_hang AS SELECT * FROM {hd_tables[0]};")
            con.execute("CREATE OR REPLACE VIEW v_sales AS SELECT * FROM ban_hang;")
            con.execute("CREATE OR REPLACE VIEW v_order_items AS SELECT * FROM ban_hang;")
        elif "don_hang" in tables:
            con.execute("CREATE OR REPLACE VIEW ban_hang AS SELECT * FROM don_hang;")
            con.execute("CREATE OR REPLACE VIEW v_sales AS SELECT * FROM don_hang;")
            if "chi_tiet_don" in tables:
                con.execute("CREATE OR REPLACE VIEW v_order_items AS SELECT * FROM chi_tiet_don;")
        elif "danh_sach_hoa_don" in tables:
            con.execute("CREATE OR REPLACE VIEW ban_hang AS SELECT * FROM danh_sach_hoa_don;")
            con.execute("CREATE OR REPLACE VIEW v_sales AS SELECT * FROM danh_sach_hoa_don;")
        elif "so_sua_xe" in tables:
            con.execute("CREATE OR REPLACE VIEW ban_hang AS SELECT * FROM so_sua_xe;")
            con.execute("CREATE OR REPLACE VIEW v_sales AS SELECT * FROM so_sua_xe;")
        elif "so_ban_hang" in tables:
            con.execute("CREATE OR REPLACE VIEW ban_hang AS SELECT * FROM so_ban_hang;")
            con.execute("CREATE OR REPLACE VIEW v_sales AS SELECT * FROM ban_hang;")

        # 7. Trích xuất Schema chi tiết gửi cho LLM
        schema_lines = []
        updated_tables = con.execute("SHOW TABLES;").fetchall()
        for (tname,) in updated_tables:
            try:
                cols = [r[0] for r in con.execute(f"DESCRIBE {tname};").fetchall()]
                cnt = con.execute(f"SELECT COUNT(*) FROM {tname};").fetchone()[0]
                samples = con.execute(f"SELECT * FROM {tname} LIMIT 2;").fetchdf().to_dict(orient="records")
                schema_lines.append(f"BẢNG: {tname} (số dòng: {cnt})")
                schema_lines.append(f"  Các cột: {', '.join(cols[:25])}")
                if samples:
                    schema_lines.append(f"  Mẫu dữ liệu: {samples[0]}")
            except Exception:
                pass
        
        schema_text = "\\n".join(schema_lines)
        self.cache[business_id] = con
        self.schema_cache[business_id] = schema_text
        return con, schema_text, readme_text

print("✓ BusinessDatabaseManager hỗ trợ đầy đủ 14 shop đã sẵn sàng!")
"""))

# ------------------------------------------------------------------------------
# Cell 6: Temporal Context & Question Classifier
# ------------------------------------------------------------------------------
nb["cells"].append(code_cell("""# Cell 6: Temporal Resolver và Question Type Classifier
import calendar as pycal

def get_temporal_context(as_of_date_str: str, calendar_df=None) -> str:
    \"\"\"Giải nghĩa chính xác các mốc thời gian tương đối dựa vào as_of_date.\"\"\"
    try:
        dt = datetime.date.fromisoformat(as_of_date_str)
    except Exception:
        return f"Hôm nay (as_of_date): {as_of_date_str}"
    
    hom_nay = as_of_date_str
    hom_qua = (dt - datetime.timedelta(days=1)).isoformat()
    start_week = (dt - datetime.timedelta(days=dt.weekday())).isoformat()
    prev_week_end = (dt - datetime.timedelta(days=dt.weekday() + 1)).isoformat()
    prev_week_start = (dt - datetime.timedelta(days=dt.weekday() + 7)).isoformat()
    start_month = datetime.date(dt.year, dt.month, 1).isoformat()
    
    if dt.month == 1:
        prev_m_y = dt.year - 1
        prev_m_m = 12
    else:
        prev_m_y = dt.year
        prev_m_m = dt.month - 1
    _, last_day = pycal.monthrange(prev_m_y, prev_m_m)
    prev_month_start = f"{prev_m_y}-{prev_m_m:02d}-01"
    prev_month_end = f"{prev_m_y}-{prev_m_m:02d}-{last_day:02d}"
    
    ctx = [
        f"MỐC THỜI GIAN (as_of_date): {hom_nay} (Thứ {dt.weekday() + 2 if dt.weekday() < 6 else 'Chủ Nhật'})",
        f"- Hôm qua: {hom_qua}",
        f"- Tuần này: từ {start_week} đến {hom_nay}",
        f"- Tuần rồi / Tuần trước: từ {prev_week_start} đến {prev_week_end}",
        f"- Tháng này: từ {start_month} đến {hom_nay}",
        f"- Tháng trước: từ {prev_month_start} đến {prev_month_end}",
        f"- Từ đầu năm đến nay: từ {dt.year}-01-01 đến {hom_nay}"
    ]
    return "\\n".join(ctx)

def classify_target_type(question_text: str) -> str:
    \"\"\"Phân loại định dạng đáp án mong đợi theo Rulebook Zalo.\"\"\"
    q = question_text.lower().strip()
    if any(k in q for k in ['mấy %', 'bao nhiêu %', 'nhiêu %', 'bao nhiu %', 'tỷ lệ', 'tỉ lệ', 'phần trăm', '%']):
        return 'percent'
    if any(k in q for k in ['ngày nào', 'khi nào', 'thời gian nào', 'ngày mấy', 'hom nao', 'hạn dùng sớm nhất']):
        return 'date'
    if any(k in q for k in ['những món nào', 'những sản phẩm nào', 'top 5', 'top 3', 'top 10', 'danh sách', 'liệt kê', 'các mặt hàng nào']):
        return 'list'
    if any(k in q for k in ['lập bảng', 'cho bảng', 'bảng tổng hợp', 'bảng chi tiết']):
        return 'table'
    if any(k in q for k in ['có phải không', 'phải không', 'đúng không', 'co phai khong', 'có tăng liên tục không']):
        return 'boolean'
    if any(k in q for k in ['mặt hàng nào', 'sản phẩm nào', 'món nào', 'khách hàng nào', 'khách nào', 'xe nào', 'hãng nào', 'dòng máy nào', 'thợ nào', 'ai là người', 'ai']):
        return 'string'
    return 'number'

print("✓ Temporal Resolver & Type Classifier đã sẵn sàng!")
"""))

# ------------------------------------------------------------------------------
# Cell 7: Prompt Engineering & OpenRouter API Caller
# ------------------------------------------------------------------------------
nb["cells"].append(code_cell("""# Cell 7: Prompt Builder và OpenRouter Client với Auto-Retry
SYSTEM_PROMPT = \"\"\"Bạn là chuyên gia phân tích dữ liệu và Text-to-SQL cho cuộc thi Zalo AI Challenge (DataMate Track).
Nhiệm vụ: Dựa vào cấu trúc bảng của cửa hàng và câu hỏi, hãy viết 01 câu truy vấn DuckDB SQL duy nhất để trả lời.

QUY TẮC SQL BẮT BUỘC (RULEBOOK):
1. Đơn hàng hợp lệ tính doanh thu: Chỉ tính đơn KHÔNG huỷ và KHÔNG trả hàng.
   - Thêm điều kiện: WHERE (trang_thai IS NULL OR (trang_thai NOT ILIKE '%huỷ%' AND trang_thai NOT ILIKE '%trả%'))
   - Doanh thu = SUM(thanh_tien). Không trừ voucher đơn, không tính VAT, không tính phí ship.
2. Bán chạy nhất: Xếp theo tổng số lượng bán (so_luong hoặc so_luong_quy_doi) GIẢM DẦN.
3. Khách mua nhiều nhất: Xếp theo tổng tiền GIẢM DẦN (chỉ xét khách có >= 3 đơn nếu hỏi khách sộp).
4. Phép chia: Luôn dùng NULLIF(mẫu_số, 0) để chống lỗi chia cho 0.
5. Tổng hợp tiền: Dùng COALESCE(SUM(cột), 0).
6. Thời gian: Luôn dùng định dạng ISO 'YYYY-MM-DD'.
7. Ca làm việc:
   - Ca sáng: HOUR BETWEEN 6 AND 13
   - Ca chiều: HOUR BETWEEN 14 AND 21
8. Đọc kỹ phần 'GHI CHÚ QUY TẮC CỦA SHOP' (README) để áp dụng quy đổi đơn vị (ví dụ: bó -> cây, hộp -> viên) nếu có.
9. Nếu câu hỏi thực sự KHÔNG THỂ TRẢ LỜI ĐƯỢC từ dữ liệu của shop (thông tin không có trong file), trả lời: ABSTAIN

ĐỊNH DẠNG ĐÁP ÁN:
Chỉ xuất câu lệnh SQL đặt trong khối markdown:
```sql
SELECT ...
```
Tuyệt đối không giải thích dài dòng. Chỉ xuất mã SQL hoặc chữ ABSTAIN.
\"\"\"

def build_prompt(question_text: str, as_of_date: str, business_id: str, schema_ctx: str, temporal_ctx: str, readme_ctx: str, target_type: str) -> list:
    content_parts = [
        f"### THÔNG TIN CỬA HÀNG: {business_id}",
        schema_ctx,
        "\\n### THÔNG TIN THỜI GIAN:",
        temporal_ctx,
    ]
    if readme_ctx.strip():
        content_parts.append("\\n### GHI CHÚ QUY TẮC CỦA SHOP (README):\\n" + readme_ctx)
    
    content_parts.append(f"\\n### CÂU HỎI:\\n{question_text}\\n(Định dạng kết quả mong đợi: {target_type})")
    content_parts.append("\\nViết câu SQL DuckDB chính xác để tính ra đáp án (hoặc trả lời ABSTAIN nếu không thể trả lời):")
    
    user_prompt = "\\n".join(content_parts)
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt}
    ]

def call_openrouter(messages: list, max_retries=3) -> str:
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://kaggle.com",
        "X-Title": "Zalo AI Challenge DataMate",
    }
    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "temperature": 0.0,
        "max_tokens": 512,
    }
    
    for attempt in range(max_retries):
        try:
            resp = requests.post(OPENROUTER_URL, headers=headers, json=payload, timeout=45)
            if resp.status_code == 200:
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()
            elif resp.status_code == 429:
                time.sleep(2 ** attempt + 1)
            else:
                print(f"API Error ({resp.status_code}): {resp.text[:100]}")
                time.sleep(1)
        except Exception as e:
            time.sleep(1.5)
    return ""

def extract_sql_query(response_text: str) -> str:
    if not response_text or "ABSTAIN" in response_text.upper():
        return ""
    if "```sql" in response_text:
        return response_text.split("```sql", 1)[1].split("```", 1)[0].strip()
    if "```" in response_text:
        return response_text.split("```", 1)[1].split("```", 1)[0].strip()
    if response_text.strip().upper().startswith("SELECT"):
        return response_text.strip()
    return ""

print("✓ Prompt Builder & OpenRouter Client đã sẵn sàng!")
"""))

# ------------------------------------------------------------------------------
# Cell 8: SQL Execution, Self-Correction & Output Formatter
# ------------------------------------------------------------------------------
nb["cells"].append(code_cell("""# Cell 8: Sandbox Execution, Self-Correction & Strict Formatter
def execute_sql_sandbox(con, sql_query: str):
    try:
        res = con.execute(sql_query).fetchall()
        if not res:
            return None, "EMPTY_RESULT"
        if len(res) == 1 and len(res[0]) == 1:
            return res[0][0], None
        elif len(res) > 1 and len(res[0]) == 1:
            return [r[0] for r in res], None
        return res, None
    except Exception as e:
        return None, str(e)

def format_final_submission(qid: str, target_type: str, raw_result: any) -> dict:
    \"\"\"Định dạng đáp án chuẩn 100% theo Rulebook §9.
    NẾU KẾT QUẢ RỖNG HOẶC LỖI -> NỘP type: 'abstain' ĐỂ KHÔNG BỊ TRỪ ĐIỂM (-1)!
    \"\"\"
    if raw_result is None or raw_result == "" or raw_result == "EMPTY_RESULT":
        return {"id": qid, "type": "abstain"}
    
    try:
        if target_type == "percent":
            num = parse_numeric_val(raw_result)
            if num is None:
                return {"id": qid, "type": "abstain"}
            if 0 < abs(num) < 1.0:
                num = num * 100.0
            return {"id": qid, "type": "percent", "answer": round(float(num), 2)}
        
        elif target_type == "number":
            num = parse_numeric_val(raw_result)
            if num is None:
                return {"id": qid, "type": "abstain"}
            val = int(round(num)) if abs(num - round(num)) < 1e-4 else round(float(num), 2)
            return {"id": qid, "type": "number", "answer": val}
        
        elif target_type == "date":
            d_str = parse_date_val(raw_result)
            if not d_str or not re.match(r"^\\d{4}-\\d{2}(-\\d{2})?$", d_str):
                return {"id": qid, "type": "abstain"}
            return {"id": qid, "type": "date", "answer": d_str}
        
        elif target_type == "boolean":
            s = str(raw_result).lower().strip()
            val = s in ("true", "1", "có", "co", "đúng", "dung", "yes")
            return {"id": qid, "type": "boolean", "answer": val}
        
        elif target_type == "list":
            if isinstance(raw_result, (list, tuple)):
                items = [str(x).strip() for x in raw_result if str(x).strip()]
            else:
                items = [s.strip() for s in str(raw_result).split(",") if s.strip()]
            return {"id": qid, "type": "list", "answer": items}
        
        elif target_type == "string":
            s = str(raw_result).strip()
            if not s or s.lower() in ("null", "none", "nan"):
                return {"id": qid, "type": "abstain"}
            return {"id": qid, "type": "string", "answer": s}
        
        elif target_type == "unanswerable":
            return {"id": qid, "type": "unanswerable"}
    except Exception:
        pass
    
    return {"id": qid, "type": "abstain"}

print("✓ Formatter & Abstention Gate đã sẵn sàng!")
"""))

# ------------------------------------------------------------------------------
# Cell 9: Main Execution Loop
# ------------------------------------------------------------------------------
nb["cells"].append(code_cell("""# Cell 9: Chạy Pipeline chính trên tất cả câu hỏi
import json
from tqdm import tqdm

OUTPUT_SUBMISSION = "/kaggle/working/submission.jsonl"
BATCH_FLUSH = 10

# 1. Khởi tạo Database Manager
db_manager = BusinessDatabaseManager(data_root=data_dir, calendar_csv=calendar_path)

# 2. Đọc file questions.jsonl
with open(questions_path, "r", encoding="utf-8") as f:
    questions = [json.loads(line) for line in f if line.strip()]

print(f"Tổng số câu hỏi cần xử lý: {len(questions)}")

# Lưu thứ tự id gốc để đảm bảo file nộp giữ nguyên thứ tự
original_order = [q["id"] for q in questions]

# Nhóm câu hỏi theo business_id để tối ưu tốc độ nạp dữ liệu
questions_by_biz = {}
for q in questions:
    b_id = q.get("business_id", "dev_001")
    questions_by_biz.setdefault(b_id, []).append(q)

print(f"Phân bổ câu hỏi theo {len(questions_by_biz)} cơ sở kinh doanh:")
for b_id, q_list in questions_by_biz.items():
    print(f"  • {b_id}: {len(q_list)} câu")

results_map = {}
total_processed = 0

for b_id, q_list in questions_by_biz.items():
    print(f"\\n---> Đang nạp dữ liệu cho {b_id}...")
    try:
        con, schema_ctx, readme_ctx = db_manager.get_connection(b_id)
    except Exception as e:
        print(f"  Lỗi nạp database {b_id}: {e}. Toàn bộ câu hỏi của shop này sẽ abstain an toàn.")
        for q in q_list:
            results_map[q["id"]] = {"id": q["id"], "type": "abstain"}
        continue
    
    for q in tqdm(q_list, desc=f"Xử lý {b_id}"):
        qid = q["id"]
        qtext = q.get("question", "")
        as_of_date = q.get("as_of_date", "2026-05-24")
        
        target_type = classify_target_type(qtext)
        temporal_ctx = get_temporal_context(as_of_date)
        
        # 1. Build Prompt & Call LLM
        messages = build_prompt(
            question_text=qtext,
            as_of_date=as_of_date,
            business_id=b_id,
            schema_ctx=schema_ctx,
            temporal_ctx=temporal_ctx,
            readme_ctx=readme_ctx,
            target_type=target_type
        )
        
        llm_resp = call_openrouter(messages)
        sql_query = extract_sql_query(llm_resp)
        
        raw_val = None
        if sql_query:
            raw_val, err = execute_sql_sandbox(con, sql_query)
            # Self-Correction: Retry nếu gặp lỗi SQL
            if err and err != "EMPTY_RESULT":
                retry_msgs = messages + [
                    {"role": "assistant", "content": f"```sql\\n{sql_query}\\n```"},
                    {"role": "user", "content": f"Câu lệnh SQL bị lỗi DuckDB: {err}. Hãy sửa lại câu SQL duy nhất:"}
                ]
                llm_resp2 = call_openrouter(retry_msgs)
                sql2 = extract_sql_query(llm_resp2)
                if sql2:
                    raw_val, _ = execute_sql_sandbox(con, sql2)
        
        # 2. Định dạng đáp án chuẩn & Safe Abstain
        pred_record = format_final_submission(qid, target_type, raw_val)
        results_map[qid] = pred_record
        total_processed += 1
        
        # Flush định kỳ để không bị mất kết quả nếu mạng ngắt
        if total_processed % BATCH_FLUSH == 0:
            with open(OUTPUT_SUBMISSION, "w", encoding="utf-8") as f:
                for oid in original_order:
                    if oid in results_map:
                        f.write(json.dumps(results_map[oid], ensure_ascii=False) + "\\n")
        
        time.sleep(0.15)  # Tránh vượt quá rate limit

# Final flush đúng thứ tự câu hỏi gốc
with open(OUTPUT_SUBMISSION, "w", encoding="utf-8") as f:
    for oid in original_order:
        record = results_map.get(oid, {"id": oid, "type": "abstain"})
        f.write(json.dumps(record, ensure_ascii=False) + "\\n")

print(f"\\n✓ HOÀN THÀNH XỬ LÝ {len(results_map)} CÂU HỎI!")
print(f"✓ File kết quả đã ghi tại: {OUTPUT_SUBMISSION}")
"""))

# ------------------------------------------------------------------------------
# Cell 10: Validation & Summary Stats
# ------------------------------------------------------------------------------
nb["cells"].append(code_cell("""# Cell 10: Kiểm tra chất lượng và thống kê file nộp bài
from collections import Counter

final_rows = []
with open(OUTPUT_SUBMISSION, "r", encoding="utf-8") as f:
    for line in f:
        if line.strip():
            final_rows.append(json.loads(line))

print("=== THỐNG KÊ FILE SUBMISSION ===")
print(f"• Tổng số dòng: {len(final_rows)} / 1000")

type_counts = Counter(r.get("type") for r in final_rows)
print("\\n• Phân bổ các loại:")
for t, cnt in type_counts.items():
    print(f"  - {t}: {cnt} câu ({cnt/len(final_rows)*100:.1f}%)")

non_zero_answers = sum(1 for r in final_rows if r.get("type") not in ("abstain", "unanswerable") and r.get("answer") not in (0, 0.0, None))
print(f"\\n• Số câu trả lời có giá trị thực (Ăn điểm +1): {non_zero_answers}")
print(f"• Số câu an toàn (abstain / 0 điểm): {type_counts.get('abstain', 0)}")

print("\\n=== MẪU 10 CÂU CÓ ĐÁP ÁN ===")
answered_samples = [r for r in final_rows if r.get("type") != "abstain"][:10]
for s in answered_samples:
    print(f"  {s}")

print(\"\"\"
===========================================================
🎉 CHÚC MỪNG BẠN!
File submission.jsonl đã được chuẩn hóa 100% theo Rulebook Zalo.
Bạn có thể tải file từ panel bên phải: /kaggle/working/submission.jsonl
hoặc nộp trực tiếp lên hệ thống Zalo AI Challenge!
===========================================================
\"\"\")
"""))

# Write notebooks
paths = [
    Path(r"C:\Users\ACER\Downloads\DataMate_Full_RAG_Inference.ipynb"),
    Path(r"C:\Users\ACER\Downloads\ZAC\notebook\DataMate_Full_RAG_Inference.ipynb"),
    Path(r"C:\Users\ACER\Downloads\ZAC\repo_temp\scripts\experiments\model_comparison\kaggle\04_run_retrieval_openrouter.ipynb")
]

for p in paths:
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
    print(f"Saved notebook to: {p}")
