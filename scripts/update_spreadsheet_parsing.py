from pathlib import Path

f = Path(r"E:\Competitions\ZaloChallenge\docs\02_data_normalization\00_spreadsheet_parsing.md")
c = f.read_text(encoding="utf-8")

target = "| `.csv` encoding legacy (TCVN3/Windows-1258) | Mojibake → sai mọi so khớp | Thử decode có kiểm tra, flag khi nghi ngờ |"
addition = target + "\n| Workbook chia nhỏ theo tháng (10–28 sheets) | Bùng nổ context prompt, model query nhầm sheet | Tự động gom dọc theo thời gian (pl.concat) thành 1 Fact Table duy nhất (`04_semantic_cube_and_metric_layer.md` §2.4) |"

if target in c:
    c = c.replace(target, addition)
    f.write_text(c, encoding="utf-8")
    print("Successfully updated 00_spreadsheet_parsing.md!")
else:
    print("Target not found!")
