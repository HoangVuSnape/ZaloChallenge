"""Experimental read-only SQLite query gate for already-loaded in-memory tables.

This is not a complete security boundary against a malicious model or denial of
service, and must not run arbitrary SQL on an environment with sensitive data.
"""
import sqlite3

# Deliberately small; extend only after a specific evaluated use requires it.
FUNCTIONS={'abs','avg','coalesce','count','date','datetime','ifnull','instr','length',
           'lower','ltrim','max','min','nullif','replace','round','rtrim','strftime',
           'substr','sum','total','trim','upper','excel_date_1900','excel_date_1904'}


def query(connection, sql, *, max_steps=100_000, max_rows=100):
    if not isinstance(sql,str) or not sql.strip() or len(sql)>10_000:
        raise ValueError('invalid SQL')
    def authorizer(action,arg1,arg2,database,trigger):
        if action in (sqlite3.SQLITE_SELECT,sqlite3.SQLITE_READ): return sqlite3.SQLITE_OK
        if action==sqlite3.SQLITE_FUNCTION and (arg2 or '').lower() in FUNCTIONS: return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    calls=0
    def progress():
        nonlocal calls
        calls+=1000
        return int(calls>max_steps)
    # SQLite otherwise treats an unknown quoted identifier as a string literal.
    if not hasattr(connection,'setconfig') or not hasattr(sqlite3,'SQLITE_DBCONFIG_DQS_DML'):
        raise RuntimeError('SQLite strict quoted identifier configuration unavailable')
    previous_dqs=connection.getconfig(sqlite3.SQLITE_DBCONFIG_DQS_DML)
    connection.setconfig(sqlite3.SQLITE_DBCONFIG_DQS_DML,False)
    connection.set_authorizer(authorizer)
    connection.set_progress_handler(progress,1000)
    try:
        cursor=connection.execute(sql)
        rows=cursor.fetchmany(max_rows+1)
        return {'columns':[column[0] for column in cursor.description],
                'rows':[list(row) for row in rows[:max_rows]],'truncated':len(rows)>max_rows}
    finally:
        connection.set_progress_handler(None,0)
        connection.set_authorizer(None)
        connection.setconfig(sqlite3.SQLITE_DBCONFIG_DQS_DML,previous_dqs)
