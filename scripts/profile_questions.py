#!/usr/bin/env python3
"""Aggregate question-language patterns; no questions, IDs or entity values emitted.

Run: .venv/bin/python scripts/profile_questions.py > /tmp/question-profile.json
Pattern counts overlap and are candidates, not semantic annotations.
"""
import collections
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPLITS = {'train': ROOT / 'data/raw/train', 'public_test': ROOT / 'data/raw/public_test'}
TOKEN = re.compile(r'[^\W_]+', re.UNICODE)
# Fixed probes chosen before scanning; matches are not necessarily intended expansions.
ABBREVIATIONS = ('sp', 'dc', 'đc', 'ko', 'k', 'kh', 'sl', 'dt', 'tr', 'bao nhiu', 'bn', 'nv')
PATTERNS = {
    'amount_k_suffix': r'(?<!\w)\d+(?:[.,]\d+)?\s*[kK](?!\w)',
    'amount_tr_suffix': r'(?<!\w)\d+(?:[.,]\d+)?\s*tr(?:\d+)?(?!\w)',
    'amount_million_word': r'(?<!\w)\d+(?:[.,]\d+)?\s*(?:triệu|trieu)(?!\w)',
    'percent': r'(?<!\w)\d+(?:[.,]\d+)?\s*(?:%|phần trăm|phan tram)',
    'numeric_slash_date': r'(?<!\d)\d{1,2}/\d{1,4}(?:/\d{2,4})?(?!\d)',
    'relative_day': r'\b(?:hôm nay|hom nay|hôm qua|hom qua|ngày gần nhất|ngay gan nhat)\b',
    'week': r'\b(?:tuần|tuan)\b',
    'month': r'\b(?:tháng|thang)\b',
    'quarter': r'\b(?:quý|quy)\b',
    'year': r'\b(?:năm|nam)\b',
    # Conservative surface-form probe, not a Telex decoder.
    'telex_repeated_letter_candidate': r'\b\w*(?:dd|aa|aw|ee|oo|ow|uw)\w*\b',
    'telex_tone_suffix_candidate': r'\b[a-z]*(?:aa|aw|ee|oo|ow|uw|dd)[a-z]*[sf r x j]\b'.replace(' ', ''),
}

def no_marks(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text) if unicodedata.category(c) != 'Mn').replace('đ', 'd').replace('Đ', 'D')

def main():
    out = {}
    for split, base in SPLITS.items():
        counts = collections.Counter()
        tokens = collections.Counter()
        with (base / 'questions.jsonl').open(encoding='utf-8') as f:
            for line in f:
                q = unicodedata.normalize('NFC', json.loads(line)['question']).lower()
                counts['questions'] += 1
                counts['no_vietnamese_diacritics'] += q == no_marks(q)
                for token in ABBREVIATIONS:
                    matches = re.findall(r'(?<!\w)' + re.escape(token) + r'(?!\w)', q)
                    tokens[token] += len(matches)
                counts['abbreviation_probe_any'] += any(re.search(r'(?<!\w)' + re.escape(t) + r'(?!\w)', q) for t in ABBREVIATIONS)
                for name, pattern in PATTERNS.items():
                    matches = re.findall(pattern, q, flags=re.IGNORECASE)
                    counts[name + '_questions'] += bool(matches)
                    counts[name + '_matches'] += len(matches)
        out[split] = {'counts': dict(counts), 'fixed_token_occurrences': dict(tokens)}
    print(json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True))

if __name__ == '__main__':
    main()
