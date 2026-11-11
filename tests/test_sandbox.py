# -*- coding: utf-8 -*-
"""Test PythonSandbox executor."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, '.')

from src.data_prep.data_loader import BusinessDataLoader
from src.inference.executor import PythonSandbox

print('[TEST] PythonSandbox executor...')
loader = BusinessDataLoader('public_test/data')
dfs, readme = loader.load_all('dev_001')
print(f'  Loaded dev_001: {len(dfs)} tables')

sandbox = PythonSandbox(timeout=15)

# Test 1: Simple calculation with output function
code1 = 'output("number", 42)'
result1, error1 = sandbox.execute(code1, dfs, '2026-05-01')
print(f'  Test1 output(): result={result1}, error={error1}')
assert result1 is not None and result1.get('answer') == 42, f'Test1 FAIL: {result1}'
print('  [PASS] Test1')

# Test 2: Pandas query on actual data with proper string-to-number conversion
code2 = """
import pandas as pd
df = dfs['So_chi_tiet_ban_hang__Sheet1']
col = 'Số lượng' if 'Số lượng' in df.columns else df.columns[4]
s = pd.to_numeric(df[col].astype(str).str.replace(',', '').str.strip(), errors='coerce').fillna(0)
output("number", int(s.sum()))
"""
result2, error2 = sandbox.execute(code2, dfs, '2026-05-01')
print(f'  Test2 pandas sum: result={result2}, error={error2}')
assert result2 is not None and result2.get('type') == 'number' and result2.get('answer') > 0, f'Test2 FAIL: {result2}'
print('  [PASS] Test2')

# Test 3: Unanswerable case
code3 = 'output("unanswerable", "")'
result3, error3 = sandbox.execute(code3, dfs, '2026-05-01')
print(f'  Test3 unanswerable: result={result3}, error={error3}')
assert result3 is not None and result3.get('type') == 'unanswerable', f'Test3 FAIL: {result3}'
print('  [PASS] Test3')

# Test 4: Syntax error in code (sandbox should catch)
code4 = 'this is not valid python code!!!'
result4, error4 = sandbox.execute(code4, dfs, '2026-05-01')
print(f'  Test4 syntax error: result={result4}, error={error4}')
assert result4 is None and error4 is not None, 'Test4 FAIL: should have error'
print('  [PASS] Test4 (error caught correctly)')

print()
print('=' * 50)
print('[PASS] All sandbox tests passed successfully!')
