#!/usr/bin/env python3
"""Compare question substrings with raw text values in three train businesses.

Run: .venv/bin/python scripts/profile_question_entities.py > /tmp/entity-profile.json
Exploratory fixed sample; no IDs, questions, or cell values are emitted.
"""
import collections
import csv
import json
import re
import sqlite3
import unicodedata
from pathlib import Path
from python_calamine import CalamineWorkbook
from profile_questions import no_marks

BASE = Path(__file__).resolve().parents[1] / 'data/train/train'
WORD = re.compile(r'[^\W_]+', re.UNICODE)

def norm(s):
    return ' '.join(WORD.findall(unicodedata.normalize('NFC', s).lower()))

def rows(path):
    if path.suffix.lower() == '.xlsx':
        with CalamineWorkbook.from_path(str(path)) as wb:
            for sheet in wb.sheet_names:
                yield from wb.get_sheet_by_name(sheet).to_python()
    elif path.suffix.lower() == '.csv':
        with path.open(encoding='utf-8-sig', newline='') as f:
            yield from csv.reader(f)
    elif path.suffix.lower() == '.sqlite':
        con = sqlite3.connect(f'file:{path.resolve()}?mode=ro', uri=True)
        try:
            for (name,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
                yield from con.execute('SELECT * FROM "' + name.replace('"', '""') + '"')
        finally:
            con.close()

def main():
    by_business = collections.defaultdict(list)
    with (BASE / 'questions.jsonl').open(encoding='utf-8') as f:
        for line in f:
            item = json.loads(line)
            by_business[item['business_id']].append(item['question'])
    result = collections.Counter()
    for business in sorted(by_business)[:3]:
        questions = by_business[business][:20]
        # Generate only phrases present in questions: avoiding a full cell index.
        phrases = collections.defaultdict(list)
        for i, question in enumerate(questions):
            words = norm(question).split()
            for start in range(len(words)):
                for end in range(start + 2, min(len(words), start + 10) + 1):
                    phrase = ' '.join(words[start:end])
                    if len(phrase) >= 8:
                        phrases[no_marks(phrase)].append((i, phrase))
        exact, folded = set(), set()
        for path in sorted((BASE / 'data' / business).iterdir()):
            if path.suffix.lower() not in ('.xlsx', '.csv', '.sqlite'):
                continue
            for row in rows(path):
                for value in row:
                    if not isinstance(value, str) or len(value) < 8:
                        continue
                    value_norm = norm(value)
                    for i, phrase in phrases.get(no_marks(value_norm), ()):
                        (exact if phrase == value_norm else folded).add(i)
        result['questions'] += len(questions)
        result['exact_value_question'] += len(exact)
        result['diacritic_only_value_question'] += len(folded - exact)
        result['no_candidate_question'] += len(set(range(len(questions))) - exact - folded)
        result['businesses'] += 1
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()
