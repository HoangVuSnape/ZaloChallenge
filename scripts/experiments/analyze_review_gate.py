"""Post-hoc analysis of a whole-output accent gate using existing human scores.

A gated output inherits an annotation only when it equals the exact annotated
model or rules output. This is exploratory and not a held-out evaluation.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
from scripts.experiments.normalization_guard_probe import gate

DIMENSIONS = ('normalization_meaning', 'normalization_protected_spans')
CONDITIONS = ('rules', 'spell', 'diacritic')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--draft', type=Path, required=True)
    p.add_argument('--scores', type=Path, required=True)
    p.add_argument('--spell', type=Path, required=True)
    p.add_argument('--diacritic', type=Path, required=True)
    args = p.parse_args()
    traces = json.loads(args.draft.read_text())['traces']
    scores = json.loads(args.scores.read_text())
    spell = {x['id']: x for x in json.loads(args.spell.read_text())['records']}
    diacritic = {x['id']: x for x in json.loads(args.diacritic.read_text())['records']}
    by_pair = {(x['question_id'], x['condition']): x for x in traces}
    if len(by_pair) != len(traces) or len({x['trace_id'] for x in traces}) != len(traces):
        raise ValueError('duplicate trace or condition')
    label = {}
    for score in scores:
        key = (score['subject']['id'], score['name'])
        if key in label or score['name'] not in DIMENSIONS or score['source'] != 'ANNOTATION':
            raise ValueError('duplicate or unexpected score')
        label[key] = score['value']
    if set(label) != {(t['trace_id'], d) for t in traces for d in DIMENSIONS}:
        raise ValueError('missing or extra annotations')
    counts = Counter()
    for qid in sorted({x['question_id'] for x in traces}):
        row = spell[qid]
        other = diacritic[qid]
        if row['raw'] != other['raw'] or row['rules'] != other['rules']:
            raise ValueError('underlying normalization inputs differ')
        if any((qid, condition) not in by_pair for condition in CONDITIONS):
            raise ValueError('missing condition')
        for condition, model in (('spell', row['model']), ('diacritic', other['model'])):
            trace = by_pair[(qid, condition)]
            rules = by_pair[(qid, 'rules')]
            if trace['sample_group'] != rules['sample_group']:
                raise ValueError('inconsistent sample group')
            gated = gate(row['rules'], model)
            # The gate always returns one of the already-annotated texts.
            selected = trace if gated == model else rules
            group = trace['sample_group']
            counts[(group, condition, 'n')] += 1
            counts[(group, condition, 'fallback_to_rules')] += gated != model
            counts[(group, condition, 'model_changed_rules')] += gated != row['rules']
            for dimension in DIMENSIONS:
                counts[(group, condition, dimension, label[(selected['trace_id'], dimension)])] += 1
    result = {}
    for key, value in sorted(counts.items()):
        group, condition, *rest = key
        result.setdefault(group, {}).setdefault(condition, {})['.'.join(rest)] = value
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
