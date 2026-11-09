"""Materialize bounded raw train source units into an in-memory SQLite DB.

Provisional QA experiment: generic ordinal columns preserve raw row position;
no guessed header is removed, no source units are merged, and no business rules
are applied. Truncated/error coverage must never be treated as complete.
"""
import csv
import datetime
import math
import sqlite3
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from python_calamine import CalamineWorkbook

BASE=Path('data/train/train/data')


def value(x):
    if x is None or isinstance(x,(str,int,float,bytes)): return x
    if isinstance(x,(datetime.date,datetime.datetime,datetime.time)): return x.isoformat()
    return str(x)


def workbook_date_system(path):
    """Read workbook setting, not a claim that any particular cell is a date."""
    try:
        with zipfile.ZipFile(path) as z:
            root=ET.fromstring(z.read('xl/workbook.xml'))
        node=next((x for x in root if x.tag.rsplit('}',1)[-1]=='workbookPr'),None)
        flag=node.get('date1904','0').lower() if node is not None else '0'
        if flag in ('1','true'): return 1904
        if flag in ('0','false'): return 1900
    except (OSError,KeyError,ET.ParseError,zipfile.BadZipFile): pass
    return None


def source_units(path):
    ext=path.suffix.lower()
    if ext=='.xlsx':
        with CalamineWorkbook.from_path(str(path)) as wb:
            for name in wb.sheet_names:
                yield name, wb.get_sheet_by_name(name).iter_rows()
    elif ext=='.csv':
        with path.open(encoding='utf-8-sig',newline='') as f:
            yield None, csv.reader(f)
    elif ext=='.sqlite':
        source=sqlite3.connect(f'file:{path.resolve()}?mode=ro',uri=True)
        try:
            for (name,) in source.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
                ident='"'+name.replace('"','""')+'"'
                yield name, source.execute('SELECT * FROM '+ident)
        finally: source.close()


def quoted(name):
    return '"'+name.replace('"','""')+'"'


def add_header_candidate_view(db, unit):
    """Expose raw first-row strings as optional SQL names without deleting data."""
    table=unit['table']; width=unit['columns']
    row=db.execute('SELECT * FROM '+quoted(table)+' ORDER BY row_number LIMIT 1').fetchone()
    if row is None or not width:
        return None
    used={'row_number'}; names=[]
    for index,cell in enumerate(row[1:],1):
        candidate=str(cell).strip() if isinstance(cell,str) else ''
        # Unbounded or empty labels are not usable SQL names.
        if not candidate or len(candidate)>100 or '\x00' in candidate: candidate='column_'+str(index).zfill(3)
        base=candidate; suffix=2
        while candidate.casefold() in used:
            candidate=base+'_'+str(suffix); suffix+=1
        used.add(candidate.casefold()); names.append(candidate)
    view='v_'+table[2:]
    projections=[quoted('row_number')]+[quoted('c'+str(i).zfill(3))+' AS '+quoted(name) for i,name in enumerate(names,1)]
    db.execute('CREATE VIEW '+quoted(view)+' AS SELECT '+', '.join(projections)+' FROM '+quoted(table))
    return {'view':view,'candidate_headers':names,'interpretation':'first row is unverified; source row 1 remains present'}


def excel_date(serial, system):
    """Return an ISO date for an explicit Excel system; reject fictitious 1900-02-29."""
    if not isinstance(serial,(int,float)) or isinstance(serial,bool) or not math.isfinite(serial):
        return None
    whole=math.floor(serial)
    if whole < (61 if system == 1900 else 0):
        return None
    base=datetime.date(1899,12,30) if system == 1900 else datetime.date(1904,1,1)
    try:
        return (base+datetime.timedelta(days=whole)).isoformat()
    except OverflowError:
        return None


def materialize(business, max_rows=100_000, max_columns=256):
    if max_rows < 1 or max_columns < 1: raise ValueError('limits must be positive')
    folder=BASE/business
    if folder.resolve().parent!=BASE.resolve() or not folder.is_dir(): raise ValueError('invalid train business')
    db=sqlite3.connect(':memory:')
    db.create_function('excel_date_1900',1,lambda x: excel_date(x,1900),deterministic=True)
    db.create_function('excel_date_1904',1,lambda x: excel_date(x,1904),deterministic=True)
    units=[]; failures=[]; truncated=False
    try:
        for path in sorted(folder.iterdir()):
            if path.suffix.lower() not in ('.xlsx','.csv','.sqlite'): continue
            try:
                date_system=workbook_date_system(path) if path.suffix.lower()=='.xlsx' else None
                for name, rows in source_units(path):
                    # Buffering bounded rows determines maximum width without dropping sparse cells.
                    buffered=[]; width=0; cut=False
                    for row in rows:
                        if len(buffered)>=max_rows: cut=True; break
                        if len(row)>max_columns: raise ValueError('source exceeds column limit')
                        width=max(width,len(row));buffered.append([value(v) for v in row])
                    ident='t_'+str(len(units)+1).zfill(4)
                    columns=['row_number']+['c'+str(i).zfill(3) for i in range(1,width+1)]
                    db.execute('CREATE TABLE "'+ident+'" ('+', '.join('"'+c+'"' for c in columns)+')')
                    placeholders=','.join('?' for _ in columns)
                    db.executemany('INSERT INTO "'+ident+'" VALUES ('+placeholders+')',([i]+r+[None]*(width-len(r)) for i,r in enumerate(buffered,1)))
                    units.append({'table':ident,'file':path.name,'source_unit':name,'rows':len(buffered),'columns':width,'truncated':cut,'row_number_kind':'scan_ordinal','xlsx_date_system':date_system})
                    truncated |= cut
            except Exception as exc:
                failures.append({'file':path.name,'error':str(exc)})
        return db, {'units':units,'failures':failures,'truncated':truncated}
    except Exception:
        db.close();raise
