"""Offline train-only answer comparison for exploratory QA experiments.

Implements documented matching rules for the observed train alias shapes. This is
not the organizer scorer; cases involving an underspecified interpretation should
be checked against it before using scores for a submission decision.
"""
import argparse
import collections
import json
import math
import unicodedata
from pathlib import Path


def normalize(text):
    text=unicodedata.normalize('NFC',text).lower()
    return ' '.join(''.join(ch if ch.isalnum() or ch.isspace() else ' ' for ch in text).split())


def number(value):
    return isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value)


def value_matches(pred, ref, aliases=(), percent=False):
    if isinstance(ref,str):
        return isinstance(pred,str) and normalize(pred) in {normalize(v) for v in [ref,*aliases] if isinstance(v,str)}
    if isinstance(ref,bool): return isinstance(pred,bool) and pred==ref
    if number(ref):
        if not number(pred): return False
        if percent: return round(pred,2)==round(ref,2)
        return math.isclose(pred,ref,rel_tol=0,abs_tol=1e-9)
    return False


def table_matches(pred, ref, aliases):
    if not isinstance(pred,dict) or not isinstance(ref,dict): return False
    pc,pr,rc,rr=pred.get('columns'),pred.get('rows'),ref.get('columns'),ref.get('rows')
    if not all(isinstance(x,list) for x in (pc,pr,rc,rr)) or len(pc)!=len(rc) or len(pr)!=len(rr): return False
    if not all(isinstance(x,str) for x in pc+rc): return False
    pn,rn=list(map(normalize,pc)),list(map(normalize,rc))
    # Match names when a unique permutation exists; otherwise use stated positions.
    mapping=[pn.index(name) for name in rn] if len(set(pn))==len(pn) and sorted(pn)==sorted(rn) else list(range(len(rc)))
    if any(not isinstance(row,list) or len(row)!=len(rc) for row in pr+rr): return False
    # The official format requires the entity name in the first column.
    if any(not row or not isinstance(row[0],str) for row in pr): return False
    edges=[]
    for i,ref_row in enumerate(rr):
        row_alias=aliases[i] if i<len(aliases) and isinstance(aliases[i],list) else []
        edges.append([j for j,pred_row in enumerate(pr) if all(value_matches(pred_row[mapping[k]],cell,row_alias if k==0 else ()) for k,cell in enumerate(ref_row))])
    assigned={}
    def augment(i,seen):
        for j in edges[i]:
            if j in seen: continue
            seen.add(j)
            if j not in assigned or augment(assigned[j],seen): assigned[j]=i; return True
        return False
    return all(augment(i,set()) for i in range(len(rr)))


def outcome(pred,ref):
    if pred is None or pred.get('type')=='abstain': return 'abstain'
    typ=ref['type']
    if pred.get('type')!=typ: return 'wrong'
    if typ=='unanswerable': return 'correct'
    if 'answer' not in pred: return 'wrong'
    value=ref.get('answer'); actual=pred['answer']; aliases=ref.get('alias') or []
    if typ=='date': ok=isinstance(actual,str) and actual==value
    elif typ=='table': ok=table_matches(actual,value,aliases)
    elif typ=='list':
        ok=isinstance(actual,list) and isinstance(value,list) and len(actual)==len(value) and all(value_matches(a,v,aliases[i] if i<len(aliases) and isinstance(aliases[i],list) else ()) for i,(a,v) in enumerate(zip(actual,value)))
    else: ok=value_matches(actual,value,aliases if typ=='string' else (),percent=typ=='percent')
    return 'correct' if ok else 'wrong'


def load(path):
    result={}
    for line in path.read_text().splitlines():
        item=json.loads(line)
        if item['id'] in result: raise ValueError('duplicate id')
        result[item['id']]=item
    return result


def main():
    p=argparse.ArgumentParser();p.add_argument('predictions',type=Path);p.add_argument('--reference',type=Path,default=Path('data/train/train/answers.jsonl'));p.add_argument('--sample-template',type=Path);args=p.parse_args()
    refs=load(args.reference);preds=load(args.predictions)
    if args.sample_template:
        sample=json.loads(args.sample_template.read_text())
        if sample.get('split')!='train': raise ValueError('sample must be train')
        ids=[r['id'] for r in sample['records']]
        if len(set(ids))!=len(ids) or not set(ids)<=set(refs): raise ValueError('invalid sample ids')
        refs={id_:refs[id_] for id_ in ids}
    if set(preds)-set(refs): raise ValueError('prediction contains unknown IDs')
    counts=collections.Counter(outcome(preds.get(id_),ref) for id_,ref in refs.items())
    n=len(refs)
    print(json.dumps({'questions':n,'correct':counts['correct'],'wrong':counts['wrong'],'abstain':counts['abstain'],'penalized_accuracy':(counts['correct']-counts['wrong'])/n if n else None}))

if __name__=='__main__': main()
