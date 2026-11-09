"""Generate narrow Telex/VNI candidates from an explicit reviewed syllable list.

This is a research instrument, not a comprehensive Vietnamese input method.
It retains collisions and never decides that a token is a typing error.
"""
from collections import defaultdict
import unicodedata

# Demonstration vocabulary of Vietnamese syllables; not mined from test inputs.
# The list is intentionally small; it must not be mistaken for a language model.
SYLLABLES = ('điện', 'vậy', 'được', 'tháng', 'biết', 'hàng', 'lại', 'doanh',
             'thu', 'tiền', 'không', 'số', 'lượng', 'ngày', 'tuần', 'trước',
             'khách', 'sản', 'phẩm', 'bán', 'nhập', 'giá')
TONE = {'\u0301': ('s', '1'), '\u0300': ('f', '2'), '\u0309': ('r', '3'),
        '\u0303': ('x', '4'), '\u0323': ('j', '5')}
SHAPE_TELEX = {('a','\u0306'): 'aw', ('a','\u0302'): 'aa',
               ('e','\u0302'): 'ee', ('o','\u0302'): 'oo',
               ('o','\u031b'): 'ow', ('u','\u031b'): 'uw'}
SHAPE_VNI = {('a','\u0306'): 'a8', ('a','\u0302'): 'a6',
             ('e','\u0302'): 'e6', ('o','\u0302'): 'o6',
             ('o','\u031b'): 'o7', ('u','\u031b'): 'u7'}


def variants(syllable: str, system: str) -> set[str]:
    """Encode tone at end or directly after the accented vowel; lowercase only."""
    shape = SHAPE_TELEX if system == 'telex' else SHAPE_VNI
    parts = []
    tone = None
    tone_index = None
    for char in unicodedata.normalize('NFC', syllable.lower()):
        if char == 'đ':
            parts.append('dd' if system == 'telex' else 'd9')
            continue
        decomposed = unicodedata.normalize('NFD', char)
        base, marks = decomposed[0], decomposed[1:]
        vowel_shapes = [m for m in marks if (base, m) in shape]
        tones = [m for m in marks if m in TONE]
        unsupported = [m for m in marks if m not in tones and m not in vowel_shapes]
        if unsupported or len(vowel_shapes) > 1 or len(tones) > 1:
            return set()
        parts.append(shape.get((base, vowel_shapes[0]), base) if vowel_shapes else base)
        if tones:
            if tone is not None:
                return set()
            tone = TONE[tones[0]][0 if system == 'telex' else 1]
            tone_index = len(parts)
    if not tone:
        return {''.join(parts)} if ''.join(parts) != syllable else set()
    at_end = ''.join(parts) + tone
    immediate = ''.join(parts[:tone_index]) + tone + ''.join(parts[tone_index:])
    return {at_end, immediate}


def build_index(syllables=SYLLABLES):
    index = defaultdict(set)
    for word in syllables:
        word = unicodedata.normalize('NFC', word.lower())
        for system in ('telex', 'vni'):
            for form in variants(word, system):
                index[form].add((word, system))
    return {form: sorted(values) for form, values in index.items()}


INDEX = build_index()


def candidates(token: str) -> list[dict]:
    return [{'text': word, 'system': system} for word, system in INDEX.get(token.lower(), [])]
