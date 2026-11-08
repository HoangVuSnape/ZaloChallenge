import sys
from pathlib import Path
import fastexcel
import sqlite3

sys.stdout.reconfigure(encoding='utf-8')
train_dir = Path(r"E:\Competitions\ZaloChallenge\data\train\train\data")

for biz in ["biz_105", "biz_119", "biz_120", "biz_123", "biz_124"]:
    b_dir = train_dir / biz
    print(f"\n==================== {biz} ====================")
    files = sorted(b_dir.glob("*.*"))
    for f in files:
        if f.suffix in (".xlsx", ".xls"):
            try:
                reader = fastexcel.read_excel(str(f))
                print(f"  [Excel: {f.name}] ({len(reader.sheet_names)} sheets): {reader.sheet_names}")
            except Exception as e:
                print(f"  [Excel: {f.name}] error: {e}")
        elif f.suffix == ".csv":
            print(f"  [CSV: {f.name}]")
        elif f.suffix in (".sqlite", ".db"):
            conn = sqlite3.connect(str(f))
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = [r[0] for r in cur.fetchall()]
            print(f"  [SQLite: {f.name}] ({len(tables)} tables): {tables}")
