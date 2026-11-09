"""Aggregate numeric-surface proxy metrics from the saved development pilot.

A digit sequence is not a semantic number label. No entity quality is measured.
Confidence intervals describe a binomial calculation, not population inference.
"""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
from scripts.experiments.normalization_guard_probe import digit_sequences, gate


def interval(successes, total):
    if total == 0:
        return None
    z = 1.959963984540054
    p = successes / total
    denominator = 1 + z*z/total
    center = (p + z*z/(2*total))/denominator
    margin = z*math.sqrt(p*(1-p)/total + z*z/(4*total*total))/denominator
    return [round(center-margin, 4), round(center+margin, 4)]


def measure(records):
    result = {}
    for variant in ('raw', 'rules', 'model', 'gated'):
        changed = removed = added = source_spans = output_spans = 0
        for r in records:
            predicted = gate(r['rules'], r['model']) if variant == 'gated' else r[variant]
            source, target = Counter(digit_sequences(r['raw'])), Counter(digit_sequences(predicted))
            changed += source != target
            removed += sum((source-target).values())
            added += sum((target-source).values())
            source_spans += sum(source.values())
            output_spans += sum(target.values())
        result[variant] = {'questions': len(records), 'questions_with_digit_multiset_change': changed,
                           'wilson_95_conditional': interval(changed, len(records)),
                           'input_digit_sequences': source_spans, 'output_digit_sequences': output_spans,
                           'removed_sequences': removed, 'added_sequences': added}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('pilot_json', type=Path)
    args = parser.parse_args()
    records = json.loads(args.pilot_json.read_text())['records']
    grouped = defaultdict(list)
    for r in records:
        grouped[r['business']].append(r)
    print(json.dumps({'aggregate': measure(records), 'by_business': {b: measure(grouped[b]) for b in sorted(grouped)}}, indent=2))


if __name__ == '__main__':
    main()
