"""Score a conservative whole-output accent-only gate on saved pilot results.

This exploratory gate does not identify entities and is not production code.
"""
import argparse
import json
import re
import statistics
import unicodedata
from pathlib import Path


def base_chars(text):
    text = unicodedata.normalize('NFD', text.replace('đ', 'd').replace('Đ', 'D'))
    return ''.join(char for char in text if unicodedata.category(char) != 'Mn')


def gate(baseline, model):
    """Accept only changes to accent marks, retaining case, spaces and punctuation."""
    if base_chars(baseline) == base_chars(model):
        return model
    return baseline


def digit_sequences(text):
    return re.findall(r'\d+(?:[.,/]\d+)*', text)


def summarize(records, synthetic=False):
    accepted = [r for r in records if gate(r['rules'], r['model']) != r['rules']]
    result = {'n': len(records), 'accepted_changes': len(accepted)}
    for variant in ('raw', 'rules', 'model', 'gated'):
        output = lambda r: gate(r['rules'], r['model']) if variant == 'gated' else r[variant]
        row = {'digit_sequence_changes_vs_raw': sum(digit_sequences(output(r)) != digit_sequences(r['raw']) for r in records)}
        if synthetic:
            row['exact_original'] = sum(output(r) == r['target'] for r in records)
        result[variant] = row
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('pilot_json')
    args = parser.parse_args()
    data = json.loads(Path(args.pilot_json).read_text())
    print(json.dumps({'real': summarize(data['records']), 'synthetic': summarize(data['synthetic'], True)}, indent=2))


if __name__ == '__main__':
    main()
