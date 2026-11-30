"""Exact NFC normalization comparison on independently reviewed train labels.

This reports strict accepted-string matches, not semantic equivalence. Labels
must be reviewed; uncertain or incomplete alternatives are excluded and counted.
"""
import argparse
from collections import Counter,defaultdict
import json
import unicodedata
from pathlib import Path


def nfc(text):
    return unicodedata.normalize('NFC',text)


def score(labels,variants):
    records=labels.get('records',[])
    ids=[r['id'] for r in records]
    if len(set(ids))!=len(ids) or set(ids)!=set(variants):raise ValueError('labels and variants need identical unique IDs')
    condition_sets={frozenset(v) for v in variants.values()}
    if len(condition_sets)!=1 or not next(iter(condition_sets),None):raise ValueError('condition sets must match and be nonempty')
    counters=defaultdict(Counter)
    for r in records:
        accepted=r.get('accepted_normalizations');annotator=r.get('annotator');reviewer=r.get('reviewer')
        valid=(r.get('status')=='reviewed' and r.get('alternatives_complete') is True and
               isinstance(accepted,list) and bool(accepted) and all(isinstance(x,str) for x in accepted) and
               bool(annotator) and bool(reviewer) and annotator!=reviewer)
        for condition,output in variants[r['id']].items():
            for scope in ('overall',r['business_id']):
                c=counters[(condition,scope)];c['questions']+=1
                if not valid:c['unreviewed_or_unresolved']+=1;continue
                if not isinstance(output,str):c['invalid_output']+=1;continue
                c['scored']+=1
                if nfc(output) in {nfc(x) for x in accepted}:c['exact_match']+=1
                else:c['not_exact_match']+=1
    result={}
    for (condition,scope),c in sorted(counters.items()):
        result.setdefault(condition,{})[scope]={**dict(c),'exact_rate':c['exact_match']/c['scored'] if c['scored'] else None}
    return result


def main():
    p=argparse.ArgumentParser();p.add_argument('labels',type=Path);p.add_argument('variants',type=Path);args=p.parse_args()
    labels=json.loads(args.labels.read_text());variants=json.loads(args.variants.read_text())
    if labels.get('split')!='train':p.error('only train labels are accepted')
    print(json.dumps(score(labels,variants),ensure_ascii=False,indent=2))

if __name__=='__main__':main()
