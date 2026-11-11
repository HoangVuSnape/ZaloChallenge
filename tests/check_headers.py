import pandas as pd, os, sys
sys.stdout.reconfigure(encoding='utf-8')

tests = [
    ('public_test/data/dev_002/BanHang_T10_2025.xlsx', 'DonHang_ChiTiet'),
    ('public_test/data/dev_004/SoBanHang.xlsx', None),
    ('public_test/data/dev_012/SoSuaXe.xlsx', None),
    ('public_test/data/dev_001/So_chi_tiet_ban_hang.xlsx', None),
]

os.chdir(r"c:\Users\ACER\Downloads\Zalo_Challange")

for fpath, sheet in tests:
    name = fpath.split('/')[-1]
    df = pd.read_excel(fpath, sheet_name=sheet or 0, header=None, nrows=8)
    print(f"=== {name} (sheet={sheet}) ===")
    print(df.iloc[:8, :6].to_string())
    print()
