"""Prepare blinded, unreviewed span proposals from a train-only source scan.

Proposals are not labels: names and numeric-looking codes can be ambiguous. The
reviewer sees no model outputs. All detailed files must remain outside the repo.
"""
import argparse
from collections import defaultdict
import json
import random
import re
import unicodedata
from pathlib import Path
from scripts.experiments.rule_candidates import boundary_map,attach_raw_span

WORD = re.compile(r'[^\W_]+', re.UNICODE)
NUMBER = re.compile(r'\d+(?:[.,/]\d+)*')


def raw_occurrences(text, phrase):
    # Match on NFC, then map only uniquely separable boundaries to raw code points.
    # Never guess offsets where normalization crossed a boundary.
    nfc=unicodedata.normalize('NFC',text)
    tokens=list(WORD.finditer(nfc))
    words=[m.group().lower() for m in tokens]
    target=phrase.split();boundaries=boundary_map(text,nfc);result=[]
    for i in range(len(words)-len(target)+1):
        if words[i:i+len(target)]!=target:continue
        candidate={'start':tokens[i].start(),'end':tokens[i+len(target)-1].end()}
        attach_raw_span(candidate,text,nfc,boundaries)
        if candidate['raw_span'] is not None:result.append(candidate['raw_span'])
    return result


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('template',type=Path); ap.add_argument('source_scan',type=Path); ap.add_argument('output',type=Path)
    ap.add_argument('--review-seed',type=int,default=20261110)
    args=ap.parse_args()
    if args.output.resolve().is_relative_to(Path.cwd().resolve()): ap.error('write outside the repository')
    template=json.loads(args.template.read_text()); scan=json.loads(args.source_scan.read_text())
    if template.get('split')!='train' or scan['questions']!=len(template['records']): raise ValueError('sample mismatch')
    if any(x['errors'] for x in scan['coverage'].values()): raise ValueError('source scan incomplete')
    source=defaultdict(list)
    for m in scan['matches']: source[m['id']].append(m)
    ids=[r['id'] for r in template['records']]
    if len(ids)!=len(set(ids)) or any(i not in ids for i in source): raise ValueError('sample IDs do not match')
    reviewed=set(random.Random(args.review_seed).sample(ids, max(1,(len(ids)+4)//5)))
    out=[]
    for r in template['records']:
        text=r['raw_question']; proposals=[]
        for m in source[r['id']]:
            for span in raw_occurrences(text,m['matched_surface']):
                proposals.append({'kind':'possible_source_entity','span':span,
                                  'source_example':m['source_example'],'status':'unreviewed'})
        for m in NUMBER.finditer(text):
            proposals.append({'kind':'possible_number_or_code','span':{'start':m.start(),'end':m.end(),'text':m.group()},'status':'unreviewed'})
        out.append({'id':r['id'],'business_id':r['business_id'],'raw_question':text,
                    'proposals':proposals,'independent_review_sample':r['id'] in reviewed,
                    'annotation_status':'unreviewed','review_notes':''})
    with args.output.open('x',encoding='utf-8') as f:
        json.dump({'split':'train','review_seed':args.review_seed,'offset_basis':'raw code points, end exclusive',
                   'status':'unreviewed proposals, not ground truth','records':out},f,ensure_ascii=False,indent=2)
    print('questions',len(out),'review_sample',len(reviewed),'entity_proposals',sum(p['kind']=='possible_source_entity' for r in out for p in r['proposals']),
          'numeric_proposals',sum(p['kind']=='possible_number_or_code' for r in out for p in r['proposals']))

if __name__=='__main__': main()
