"""Train-development-only candidate normalizer, not a production normalizer.

No candidate is promoted to the primary text: absent source-backed entity
coverage, even familiar abbreviations can be names or codes. Positions index NFC text in Python Unicode code points. Raw offsets are
included only when normalization boundaries can be established unambiguously.
"""
from __future__ import annotations

import re
import unicodedata

from scripts.experiments.typing_candidates import candidates as typing_candidates

# Exploratory meanings; not validated dictionary entries or exhaustive senses.
# Each entry retains its source and must not become an automatic rewrite solely
# because it is present. Values are not ground-truth labels.
ENTRIES = {
    'bao nhiu': ('bao nhiêu',),
    'bnhiu': ('bao nhiêu',),
    'bn': ('bao nhiêu',),
    'dthu': ('doanh thu',),
    'hqua': ('hôm qua',),
    'dc': ('được', 'địa chỉ'),
    'đc': ('được', 'địa chỉ'),
    'k': ('không', 'nghìn'),
    'tr': ('triệu', 'trước'),
    'dt': ('doanh thu', 'điện thoại'),
    'thangs': ('tháng',),
    'bieets': ('biết',),
    'hangf': ('hàng',),
    'laij': ('lại',),
    'ddieenj': ('điện',),
    'vaayj': ('vậy',),
    'dduwowcj': ('được',),
}
TOKEN = re.compile(r'(?<!\w)(?:bao\s+nhiu|[\w]+)(?!\w)', re.IGNORECASE)
NUMBER_OR_CODE = re.compile(r'(?<!\w)(?:\d[\w.,/%-]*|[A-Za-zÀ-ỹ]+\d[\w.,/%-]*)(?!\w)')


def boundary_map(raw: str, nfc: str) -> dict[int, list[int]]:
    """Map NFC boundaries only where splitting raw cannot change normalization.

    Questions are short, so deliberately favor verifiable boundaries over speed.
    A missing or ambiguous boundary is not guessed. All offsets are code points.
    """
    result: dict[int, list[int]] = {}
    for i in range(len(raw) + 1):
        left = unicodedata.normalize('NFC', raw[:i])
        right = unicodedata.normalize('NFC', raw[i:])
        if left + right == nfc:
            result.setdefault(len(left), []).append(i)
    return result


def attach_raw_span(item: dict, raw: str, nfc: str, boundaries: dict) -> None:
    starts = boundaries.get(item['start'], [])
    ends = boundaries.get(item['end'], [])
    matches = [(a, b) for a in starts for b in ends if a <= b and
               unicodedata.normalize('NFC', raw[a:b]) == nfc[item['start']:item['end']]]
    if len(matches) == 1:
        start, end = matches[0]
        item['raw_span'] = {'start': start, 'end': end, 'text': raw[start:end]}
    else:
        item['raw_span'] = None


def normalize(raw: str) -> dict:
    nfc = unicodedata.normalize('NFC', raw)
    protected = [{'start': m.start(), 'end': m.end(), 'text': m.group(),
                  'kind': 'possible_number_or_code'} for m in NUMBER_OR_CODE.finditer(nfc)]
    candidates = []
    for match in TOKEN.finditer(nfc):
        key = re.sub(r'\s+', ' ', match.group().lower())
        typed = typing_candidates(key)
        meanings = list(ENTRIES.get(key, ()))
        for candidate in typed:
            if candidate['text'] not in meanings:
                meanings.append(candidate['text'])
        if not meanings:
            continue
        candidates.append({
            'start': match.start(), 'end': match.end(), 'text': match.group(),
            'meanings': meanings,
            'typing_system_candidates': typed,
            'status': 'unvalidated_candidate',
            'source': 'train-development probe and explicit typing examples',
            'primary_changed': False,
            'reason': 'entity/code identity and context not established',
        })
    boundaries = boundary_map(raw, nfc)
    for item in protected + candidates:
        attach_raw_span(item, raw, nfc, boundaries)
    return {'raw': raw, 'nfc': nfc, 'primary': nfc,
            'offset_basis': 'NFC code points; raw_span uses raw code points', 'protected_candidates': protected,
            'candidates': candidates}
