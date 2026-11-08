import os
import glob
import re
import json
import sys
from pathlib import Path
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding='utf-8')

dir_path = Path(r"E:\Competitions\ZaloChallenge\log\sme_deep_dive")
biz_files = sorted(dir_path.glob("biz_*.md"))

results = []

for f in biz_files:
    content = f.read_text(encoding="utf-8")
    biz_id = f.stem

    # Extract SME description
    desc_match = re.search(r"Đặc tả nghiệp vụ từ README:\*\*\s*\n+> ([^\n]+)(?:\n+([^\n]+))?", content)
    desc = ""
    if desc_match:
        d1 = desc_match.group(1).strip()
        d2 = desc_match.group(2).strip() if desc_match.group(2) else ""
        desc = f"{d1} | {d2}" if d2 and d2 != d1 else d1

    # Extract files table
    # | `file` | `.ext` | size | sheets | note |
    files_info = re.findall(r"\|\s*`([^`]+)`\s*\|\s*`\.([a-zA-Z0-9]+)`\s*\|\s*([0-9\.]+\s*[KMGT]?B)\s*\|\s*(\d+)\s*\|\s*([^|]*)\|", content)

    # Headers
    header_indices = re.findall(r"Vị trí dòng Header:\*\*\s*\*\*([^\*]+)\*\*", content)

    # Summary rows
    summary_matches = re.findall(r"Dòng Tổng cộng / Summary:\*\*\s*([^\n]+)", content)

    # Sheets
    sheets = re.findall(r"#### Bảng / Sheet:\s*`([^`]+)`", content)

    # Dimensions
    dims = re.findall(r"Kích thước thực tế:\*\*\s*\*\*([0-9,]+)\*\*\s*dòng\s*x\s*\*\*(\d+)\*\*\s*cột", content)

    # Has unnamed columns
    unnamed_matches = re.findall(r"__UNNAMED__", content)

    # Sample rows / json snippets
    json_snippets = re.findall(r"```json\s*(.*?)\s*```", content, re.DOTALL)

    # Anomalies detected in samples
    anomalies = set()
    for snippet in json_snippets:
        if "đ" in snippet or "k" in snippet or "tr" in snippet:
            anomalies.add("currency_symbols_or_slang")
        if re.search(r'"-?\d+,\d{3}', snippet):
            anomalies.add("comma_thousands")
        if re.search(r'"-?\d+\.\d{3}', snippet):
            anomalies.add("dot_thousands")
        if re.search(r'"\d{5}"', snippet): # Excel serial date
            anomalies.add("excel_serial_date")
        if re.search(r'thg \d+', snippet): # Vietnamese date like '1 thg 6 2025'
            anomalies.add("vn_text_date")
        if "Cộng" in snippet or "Tổng" in snippet:
            anomalies.add("summary_in_data")
        if re.search(r'"\d+\s*(?:ly|hộp|gói|lon|chai|cái|kg|bao)"', snippet, re.IGNORECASE):
            anomalies.add("unit_attached_to_quantity")

    results.append({
        "biz": biz_id,
        "desc": desc,
        "files": files_info,
        "headers": list(set(header_indices)),
        "summaries": list(set(summary_matches)),
        "sheets": sheets,
        "dims": dims,
        "unnamed": len(unnamed_matches) > 0,
        "anomalies": list(anomalies)
    })

print(f"Parsed {len(results)} SME files.")
print("=" * 80)

# Summary by header offset
header_counts = Counter()
for r in results:
    for h in r["headers"]:
        header_counts[h] += 1
print("Header positions distribution:", dict(header_counts))

# Multi-sheet vs single sheet
multi_sheet_smes = [r["biz"] for r in results if len(r["sheets"]) > 1]
print(f"SMEs with multiple sheets / tables ({len(multi_sheet_smes)}): {multi_sheet_smes}")

# Anomalies distribution
anomaly_counts = Counter()
for r in results:
    for a in r["anomalies"]:
        anomaly_counts[a] += 1
print("Detected anomaly types across SMEs:", dict(anomaly_counts))

# Print details of each SME
print("\n" + "=" * 80)
print(f"{'SME':<8} | {'#Files':<6} | {'#Sheets':<7} | {'Headers':<20} | {'Formats':<12} | {'Desc / Traps'}")
print("-" * 80)
for r in results:
    exts = "/".join(sorted(set(f[1] for f in r["files"])))
    headers_str = ", ".join(r["headers"]) if r["headers"] else "Dòng 0"
    num_files = len(r["files"])
    num_sheets = len(r["sheets"])
    anom_str = ", ".join(r["anomalies"])
    desc_short = r["desc"][:45] if r["desc"] else ""
    print(f"{r['biz']:<8} | {num_files:<6} | {num_sheets:<7} | {headers_str:<20} | {exts:<12} | {desc_short} [{anom_str}]")
