"""Conservative, literal protected-span checks for independently reviewed labels.

Input labels are review artifacts, not generated ground truth. The check counts
literal NFC-preserving alignments, not semantic entity-link correctness.
"""
import argparse
from collections import Counter,defaultdict
from difflib import SequenceMatcher
import json
import unicodedata
from pathlib import Path

KINDS=('entity','code','number','date','unit')


def safe_nfc_boundary(raw, index):
    if not isinstance(index,int) or not 0<=index<=len(raw): return None
    left=unicodedata.normalize('NFC',raw[:index]);right=unicodedata.normalize('NFC',raw[index:])
    return len(left) if left+right==unicodedata.normalize('NFC',raw) else None


def preserved(raw, output, start, end):
    if not isinstance(output,str) or not isinstance(start,int) or not isinstance(end,int) or not 0<=start<end<=len(raw):return None
    a=safe_nfc_boundary(raw,start);b=safe_nfc_boundary(raw,end)
    if a is None or b is None:return None
    source=unicodedata.normalize('NFC',raw);target=unicodedata.normalize('NFC',output)
    # Whole span must align contiguously as equal: insertions inside it count as changes.
    return any(tag=='equal' and i<=a and b<=j for tag,i,j,_,_ in SequenceMatcher(None,source,target,autojunk=False).get_opcodes())


def score(labels, variants):
    """Return aggregate per condition/kind; unreviewed and uncertain stay visible."""
    counts=defaultdict(Counter);seen=set()
    condition_sets={frozenset(value) for value in variants.values()}
    if len(condition_sets)!=1 or not next(iter(condition_sets),None):raise ValueError('conditions must be nonempty and identical across questions')
    if set(variants)!={item['id'] for item in labels['records']}:raise ValueError('variant IDs must match labels')
    for item in labels['records']:
        qid=item['id'];raw=item['raw_question']
        if qid in seen:raise ValueError('duplicate question ID')
        seen.add(qid)
        if qid not in variants:raise ValueError('missing variant output')
        for span in item.get('spans',[]):
            kind=span.get('kind');status=span.get('status');annotator=span.get('annotator');reviewer=span.get('reviewer')
            if kind not in KINDS:raise ValueError('invalid span kind')
            for condition,output in variants[qid].items():
                cell=counts[(condition,kind)];cell['proposed']+=1
                if status!='reviewed' or not reviewer or not annotator or reviewer==annotator:
                    cell['unreviewed_or_unresolved']+=1;continue
                if span.get('verdict')=='rejected':cell['reviewed_rejected']+=1;continue
                if span.get('verdict')!='accepted':cell['unreviewed_or_unresolved']+=1;continue
                result=preserved(raw,output,span.get('start'),span.get('end'))
                if result is None:cell['unmappable_or_invalid']+=1
                elif result:cell['preserved']+=1
                else:cell['changed']+=1
    return {condition:{kind:dict(counts[(condition,kind)]) for c,kind in counts if c==condition}
            for condition in sorted({c for c,_ in counts})}


def main():
    p=argparse.ArgumentParser();p.add_argument('labels',type=Path);p.add_argument('variants',type=Path);args=p.parse_args()
    labels=json.loads(args.labels.read_text());variants=json.loads(args.variants.read_text())
    if labels.get('split')!='train':p.error('only train labels are accepted')
    print(json.dumps(score(labels,variants),indent=2))

if __name__=='__main__':main()
