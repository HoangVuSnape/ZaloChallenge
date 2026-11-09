"""Locate manually selected train-question surfaces in business data.

Exact NFC/casefold substring retrieval is not entity linking or semantic proof.
Write detailed results outside the repository; source values are not emitted.
"""
import argparse
import csv
import json
import sqlite3
import unicodedata
from collections import defaultdict
from pathlib import Path
from python_calamine import CalamineWorkbook

BASE = Path('data/train/train/data')


def key(s):
    return unicodedata.normalize('NFC', s).casefold()


def cells(path):
    if path.suffix.lower() == '.xlsx':
        with CalamineWorkbook.from_path(str(path)) as wb:
            for sheet in wb.sheet_names:
                for row_number, row in enumerate(wb.get_sheet_by_name(sheet).to_python(skip_empty_area=False), 1):
                    for col_number, value in enumerate(row, 1):
                        if isinstance(value, str):
                            yield sheet, row_number, col_number, value
    elif path.suffix.lower() == '.csv':
        with path.open(encoding='utf-8-sig', newline='') as f:
            for row_number, row in enumerate(csv.reader(f), 1):
                for col_number, value in enumerate(row, 1):
                    yield None, row_number, col_number, value
    elif path.suffix.lower() == '.sqlite':
        db = sqlite3.connect(f'file:{path.resolve()}?mode=ro', uri=True)
        try:
            for (table,) in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
                identifier = '"' + table.replace('"', '""') + '"'
                for row_number, row in enumerate(db.execute('SELECT * FROM ' + identifier), 1):
                    for col_number, value in enumerate(row, 1):
                        if isinstance(value, str):
                            yield table, row_number, col_number, value
        finally:
            db.close()


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('mentions', type=Path)
    ap.add_argument('output', type=Path)
    args=ap.parse_args()
    if args.output.resolve().is_relative_to(Path.cwd().resolve()):
        ap.error('detailed output must be outside repository')
    mentions=json.loads(args.mentions.read_text())
    groups=defaultdict(list)
    for item in mentions:
        groups[item['business']].append(item)
        item['matches'] = []
    coverage={}
    for business, items in groups.items():
        directory=BASE / business
        if not directory.is_dir() or directory.parent.resolve() != BASE.resolve():
            raise ValueError('invalid train business')
        files=sorted(p for p in directory.iterdir() if p.suffix.lower() in ('.xlsx','.csv','.sqlite'))
        errors=[]
        for path in files:
            try:
                for sheet, row, col, value in cells(path):
                    val=key(value)
                    for item in items:
                        surface=key(item['input_span'])
                        if surface in val and len(item['matches']) < 20:
                            item['matches'].append({'file':path.name,'sheet_or_table':sheet,'row':row,'column':col,
                                                    'exact_cell':surface == val})
            except Exception as exc:
                errors.append({'file':path.name,'error':str(exc)})
        coverage[business]={'files_discovered':len(files),'errors':errors,'per_mention_match_limit':20}
    with args.output.open('x', encoding='utf-8') as output:
        json.dump({'mentions':mentions,'coverage':coverage},output,ensure_ascii=False,indent=2)


if __name__ == '__main__':
    main()
