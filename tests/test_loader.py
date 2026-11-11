"""
test_loader.py — kiểm tra DataLoader + Calendar
Chạy: python tests/test_loader.py
"""
import sys, os
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.data_prep.data_loader import BusinessDataLoader, compress_schema
from src.utils.calendar import LunarCalendar

DATA_ROOT = "public_test/data"


def test_all_shops():
    loader = BusinessDataLoader(DATA_ROOT)
    shops = sorted([d for d in os.listdir(DATA_ROOT)
                    if os.path.isdir(os.path.join(DATA_ROOT, d))])

    print(f"\n[TEST] DataLoader tren {len(shops)} shops\n")
    all_ok = True

    for shop in shops:
        try:
            dfs, readme = loader.load_all(shop)
            total_rows = sum(len(df) for df in dfs.values())
            tables = list(dfs.keys())
            status = "OK"
            detail = f"{len(tables)} bang, {total_rows:,} dong"
        except Exception as e:
            status = "FAIL"
            detail = str(e)[:80]
            all_ok = False
            dfs, tables = {}, []

        print(f"  [{status}] {shop:12s} | {detail}")
        # In 2 bảng đầu kèm columns đúng
        for t in tables[:2]:
            df = dfs[t]
            cols = list(df.columns)[:6]
            print(f"       - {t[:50]}: {len(df)} rows | cols={cols}")
        if len(tables) > 2:
            print(f"       - ... +{len(tables)-2} bang")
        print()

    print("=" * 65)
    result = "[PASS] Tat ca shops OK!" if all_ok else "[FAIL] Co loi!"
    print(result)
    assert all_ok, "Mot so shop khong load duoc!"


def test_schema_compress():
    print("\n[TEST] compress_schema dev_001")
    loader = BusinessDataLoader(DATA_ROOT)
    dfs, readme = loader.load_all("dev_001")
    schema = compress_schema(dfs, readme, max_total_chars=3000)
    print(schema[:1500])
    print(f"[PASS] Schema length: {len(schema)} chars")


def test_calendar():
    print("\n[TEST] LunarCalendar")
    cal_path = "public_test/calendar.csv"
    cal = LunarCalendar(cal_path)

    for year in [2025, 2026]:
        start, end = cal.get_tet_range(year)
        print(f"  Tet am {year}: {start} -> {end}")

    pre_start, pre_end = cal.get_tet_comparison_range(2026)
    print(f"  Truoc Tet 2026: {pre_start} -> {pre_end}")
    print("[PASS] LunarCalendar OK")


if __name__ == "__main__":
    ok1 = test_all_shops()
    test_schema_compress()
    test_calendar()
    sys.exit(0 if ok1 else 1)
