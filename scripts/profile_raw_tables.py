#!/usr/bin/env python3
"""Aggregate structural profile of competition raw tables; never emits cell values.

Usage: .venv/bin/python scripts/profile_raw_tables.py > /tmp/raw-profile.json
Heuristics are descriptive estimates, not a preprocessing implementation.
"""
import collections
import csv
import datetime as dt
import json
import io
import re
import sqlite3
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles.numbers import is_date_format

ROOT = Path(__file__).resolve().parents[1]
SPLITS = {'train': ROOT / 'data/raw/train', 'public_test': ROOT / 'data/raw/public_test'}
C = collections.Counter

def populated(row):
    return [str(x).strip() for x in row if x is not None and str(x).strip()]

def header_index(rows):
    # A sparse title immediately before a wider row is a possible banner.
    i = next((i for i, row in enumerate(rows) if populated(row)), None)
    if i is not None and len(populated(rows[i])) <= 2 and i + 1 < len(rows) and len(populated(rows[i + 1])) >= 3:
        i += 1
    return i

def examine(rows, agg):
    first, tail = [], collections.deque(maxlen=5)
    for row in rows:
        if len(first) < 10: first.append(row)
        tail.append(row)
    idx = header_index(first)
    if idx is None: return ()
    agg['header_row'][str(idx + 1)] += 1
    headers = tuple(x.strip().lower() for x in populated(first[idx]))
    agg['headers'].update(headers)
    # These are candidates only: total may be legitimate data.
    if any(re.search(r'\b(tổng cộng|tổng kết|cộng|total|grand total)\b', x.lower()) for row in tail for x in populated(row)):
        agg['footer_candidate_tables'] += 1
    return headers

def classify(v, fmt, agg):
    if v is None: return
    if isinstance(v, (dt.datetime, dt.date, dt.time)):
        agg['cell_types']['excel_date_or_time'] += 1
    elif isinstance(v, bool): agg['cell_types']['boolean'] += 1
    elif isinstance(v, (int, float)):
        agg['cell_types']['numeric'] += 1
        if 20000 <= v <= 60000 and not is_date_format(fmt or ''):
            agg['possible_serial_numbers'] += 1
    elif isinstance(v, str):
        agg['cell_types']['text'] += 1
        s = v.strip()
        for name, pattern in {
            'group_dot_decimal_comma': r'^[+-]?\d{1,3}(?:\.\d{3})+,\d+\s*%?$',
            'group_comma_decimal_dot': r'^[+-]?\d{1,3}(?:,\d{3})+\.\d+\s*%?$',
            'group_dot': r'^[+-]?\d{1,3}(?:\.\d{3})+$',
            'group_comma': r'^[+-]?\d{1,3}(?:,\d{3})+$',
            'decimal_comma_percent': r'^[+-]?\d+,\d+\s*%$',
            'date_slash_dmy_or_mdy': r'^\d{1,2}/\d{1,2}/\d{4}(?:\s.*)?$',
            'date_iso': r'^\d{4}-\d{1,2}-\d{1,2}(?:[ T].*)?$'
        }.items():
            if re.match(pattern, s): agg['text_patterns'][name] += 1
        m = re.match(r'^(\d{1,2})/(\d{1,2})/\d{4}(?:\s.*)?$', s)
        if m:
            a,b = map(int,m.groups())
            if 1 <= a <= 12 and 1 <= b <= 12: agg['slash_date_order']['ambiguous'] += 1
            elif 13 <= a <= 31 and 1 <= b <= 12: agg['slash_date_order']['dmy_only'] += 1
            elif 1 <= a <= 12 and 13 <= b <= 31: agg['slash_date_order']['mdy_only'] += 1
    if fmt and fmt != 'General':
        if is_date_format(fmt): agg['excel_formats']['date_like'] += 1
        if '%' in fmt: agg['excel_formats']['percent'] += 1
        if any(x in fmt.lower() for x in ('₫', 'vnd', 'đ')): agg['excel_formats']['currency_marker'] += 1

def main():
    out = {}
    for split, base in SPLITS.items():
        if not (base / 'data').is_dir(): raise SystemExit(f'Missing split: {base / "data"}')
        a = {k:C() for k in ('files','files_per_business','sheets_per_workbook','header_row','headers','cell_types','text_patterns','slash_date_order','excel_formats','csv_encodings','csv_delimiters','sqlite_declared_types','readme_lines','schema_similarity','readme_markers','errors')}
        a.update(businesses=0, tables=0, footer_candidate_tables=0, possible_serial_numbers=0, sqlite_tables=0, rows=0)
        for biz in sorted((base/'data').iterdir()):
            if not biz.is_dir(): continue
            a['businesses'] += 1
            files = [p for p in biz.iterdir() if p.suffix.lower() in ('.xlsx','.csv','.sqlite')]
            a['files_per_business'][str(len(files))] += 1
            readme = biz/'README.md'
            readme_text = readme.read_text(encoding='utf-8').lower() if readme.exists() else ''
            n = len(readme_text.splitlines()) if readme.exists() else -1
            if 'cột' in readme_text or 'trường' in readme_text: a['readme_markers']['mentions_column_or_field'] += 1
            if any(ext in readme_text for ext in ('.xlsx', '.csv', '.sqlite')): a['readme_markers']['mentions_file'] += 1
            a['readme_lines']['missing' if n < 0 else '0-5' if n <= 5 else '6-20' if n <= 20 else '21-50' if n <= 50 else '51+'] += 1
            for p in sorted(files):
                ext=p.suffix.lower(); a['files'][ext] += 1
                try:
                    if ext == '.xlsx':
                        wb=load_workbook(p, read_only=True, data_only=True)
                        a['sheets_per_workbook'][str(len(wb.sheetnames))] += 1
                        schemas=[]
                        for ws in wb:
                            a['tables'] += 1
                            def xrows():
                                for row in ws.iter_rows():
                                    vals=[]
                                    for cell in row:
                                        v=cell.value; vals.append(v); classify(v, getattr(cell,'number_format',None),a)
                                    a['rows'] += 1
                                    yield vals
                            schemas.append(examine(xrows(),a))
                        if len(schemas)>1:
                            sets=[set(s) for s in schemas]
                            if all(s==sets[0] for s in sets): key='identical_header_sets'
                            elif all(sets[0] & s for s in sets[1:]): key='overlap_with_first'
                            else: key='some_no_overlap_with_first'
                            a['schema_similarity'][key]+=1
                        wb.close()
                    elif ext == '.csv':
                        raw=p.read_bytes()
                        for enc in ('utf-8-sig','cp1258','latin-1'):
                            try: content=raw.decode(enc); break
                            except UnicodeDecodeError: continue
                        a['csv_encodings'][enc]+=1
                        try: dialect=csv.Sniffer().sniff(content[:65536], delimiters=',;\t|'); delim=dialect.delimiter
                        except csv.Error: delim=','; a['errors']['csv_dialect_fallback']+=1
                        a['csv_delimiters'][repr(delim)]+=1; a['tables']+=1
                        def crows():
                            for row in csv.reader(io.StringIO(content, newline=""),delimiter=delim):
                                a['rows']+=1
                                for v in row: classify(v,None,a)
                                yield row
                        examine(crows(),a)
                    else:
                        con=sqlite3.connect(f'file:{p.resolve()}?mode=ro',uri=True)
                        for (name,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
                            quoted='"'+name.replace('"','""')+'"'
                            cols=con.execute(f'PRAGMA table_info({quoted})').fetchall()
                            a['sqlite_declared_types'].update((c[2] or '(unspecified)').upper() for c in cols)
                            a['headers'].update(c[1].lower() for c in cols); a['sqlite_tables']+=1; a['tables']+=1
                            for row in con.execute(f'SELECT * FROM {quoted}'):
                                a['rows']+=1
                                for v in row: classify(v,None,a)
                        con.close()
                except Exception as exc:
                    a['errors'][f'{ext}: {type(exc).__name__}']+=1
                    print(f'ERROR {split}/{biz.name}/{p.name}: {exc}',file=__import__('sys').stderr)
        out[split]=a
    print(json.dumps(out,ensure_ascii=False,indent=2,sort_keys=True))

if __name__ == '__main__': main()
