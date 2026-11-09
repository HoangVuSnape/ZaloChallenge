"""Create a source-first, train-only catalog for a QA experiment.

Rows are raw previews, not confirmed headers or business interpretations.
Never send a catalog or its previews to a provider without the intended data
scope and privacy settings. Output is forced outside the repository.
"""
import argparse
import csv
import json
import sqlite3
from pathlib import Path
from python_calamine import CalamineWorkbook

BASE=Path('data/train/train/data')


def string(value):
    if value is None or isinstance(value,(str,int,float,bool)): return value
    return str(value)


def preview(rows,limit=4):
    result=[]
    for i,row in enumerate(rows):
        if i>=limit: break
        result.append([string(x) for x in row])
    return result


def inspect(path):
    ext=path.suffix.lower()
    if ext=='.xlsx':
        with CalamineWorkbook.from_path(str(path)) as wb:
            return [{'unit':sheet,'kind':'xlsx_sheet','preview':preview(wb.get_sheet_by_name(sheet).iter_rows())} for sheet in wb.sheet_names]
    if ext=='.csv':
        with path.open(encoding='utf-8-sig',newline='') as f:
            return [{'unit':None,'kind':'csv','preview':preview(csv.reader(f))}]
    if ext=='.sqlite':
        db=sqlite3.connect(f'file:{path.resolve()}?mode=ro',uri=True)
        try:
            result=[]
            for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
                identifier='"'+name.replace('"','""')+'"'
                columns=[r[1] for r in db.execute('PRAGMA table_info('+identifier+')')]
                result.append({'unit':name,'kind':'sqlite_table','declared_columns':columns,'preview':preview(db.execute('SELECT * FROM '+identifier+' LIMIT 4'))})
            return result
        finally: db.close()
    return []


def main():
    p=argparse.ArgumentParser();p.add_argument('business');p.add_argument('output',type=Path);args=p.parse_args()
    if args.output.resolve().is_relative_to(Path.cwd().resolve()):p.error('write outside the repository')
    business=BASE/args.business
    if not business.is_dir() or business.resolve().parent!=BASE.resolve():p.error('business must be an existing train folder')
    readme=business/'README.md';result={'readme':readme.read_text() if readme.exists() else None,'files':[]}
    for path in sorted(business.iterdir()):
        if path.suffix.lower() not in ('.xlsx','.csv','.sqlite'): continue
        try: result['files'].append({'file':path.name,'units':inspect(path),'error':None})
        except Exception as e: result['files'].append({'file':path.name,'units':[],'error':str(e)})
    with args.output.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print('files',len(result['files']),'units',sum(len(x['units']) for x in result['files']),'errors',sum(x['error'] is not None for x in result['files']))

if __name__=='__main__': main()
