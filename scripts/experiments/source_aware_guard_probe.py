"""Post-hoc source-surface gate experiment, not an entity safety guarantee.

Uses input/source matches produced before output checks. Missing source surfaces
and accidental matches can respectively cause false negatives and false positives.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from scripts.experiments.pilot_source_surface_scan import norm
from scripts.experiments.normalization_guard_probe import digit_sequences


def contains(text, phrase):
    return (' '+phrase+' ') in (' '+norm(text)+' ')


def guard(raw, baseline, output, source_phrases):
    """Fall back if a known phrase or the ordered digit sequence is changed."""
    def safe(candidate):
        return (digit_sequences(raw) == digit_sequences(candidate) and
                all(contains(candidate, phrase) for phrase in source_phrases))
    if safe(output):
        return output
    return baseline if safe(baseline) else raw


def run(first, second, surface_data):
    a, b = first['records'], second['records']
    if len(a)!=len(b) or any(x['id']!=y['id'] or x['raw']!=y['raw'] or x['rules']!=y['rules'] for x,y in zip(a,b)):
        raise ValueError('unpaired pilots')
    if any(v['errors'] for v in surface_data['coverage'].values()):
        raise ValueError('source scan reported errors')
    if surface_data['questions'] != len(a):
        raise ValueError('source scan does not cover same question count')
    known_ids={r['id'] for r in a}
    phrases=defaultdict(list)
    for m in surface_data['matches']:
        if m['id'] not in known_ids:
            raise ValueError('source scan refers to unknown question')
        phrases[m['id']].append(m['matched_surface'])
    result={}
    for name, rows in [('spell',a),('diacritic',b)]:
        accepted=changed=retained=total=0
        for r in rows:
            protected=phrases.get(r['id'], [])
            chosen=guard(r['raw'],r['rules'],r['model'],protected)
            accepted+=chosen==r['model'] and chosen!=r['rules']
            changed+=chosen!=r['raw']
            total+=len(protected)
            retained+=sum(contains(chosen,phrase) for phrase in protected)
        result[name]={'questions':len(rows),'questions_with_protected_source_surface':len(phrases),
                      'accepted_model_changes':accepted,'changed_from_raw':changed,
                      'protected_surface_pairs':total,'retained_surface_pairs':retained}
    return result


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('first',type=Path); ap.add_argument('second',type=Path); ap.add_argument('surface_data',type=Path)
    args=ap.parse_args()
    inputs=[json.loads(p.read_text()) for p in (args.first,args.second,args.surface_data)]
    print(json.dumps(run(*inputs),indent=2))


if __name__=='__main__': main()
