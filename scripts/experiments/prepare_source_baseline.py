"""Prepare source-scoped rule inputs for train-only development experiments."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from scripts.experiments.contextual_rule_baseline import apply
from scripts.experiments.source_protection_scan import scan


def main():
    p=argparse.ArgumentParser();p.add_argument('--sample',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    if args.output.resolve().is_relative_to(Path.cwd().resolve()):p.error('output must remain outside repository')
    sample=json.loads(args.sample.read_text())
    if sample.get('split')!='train':p.error('only train sample allowed')
    originals={}
    for line in Path('data/train/train/questions.jsonl').read_text().splitlines():
        q=json.loads(line);originals[q['id']]=q
    groups=defaultdict(dict)
    for row in sample['records']:
        q=originals.get(row['id'])
        if not q or (q['business_id'],q['question'])!=(row['business_id'],row['raw_question']):raise ValueError('sample does not match train')
        if row['id'] in groups[row['business_id']]:raise ValueError('duplicate question')
        groups[row['business_id']][row['id']]=row['raw_question']
    output={};coverage={}
    for business,questions in groups.items():
        scanned=scan(business,questions);coverage[business]=scanned['coverage']
        for qid,raw in questions.items():
            matches=scanned['questions'][qid]['matches'];rule=apply(raw,source_protected_spans=matches,source_coverage=scanned['coverage']['status'])
            output[qid]={'id':qid,'business_id':business,'raw':raw,'rules':rule['primary'],'changes':rule['changes'],
                         'source_matches':matches,'coverage_status':scanned['coverage']['status']}
    if len(output)!=len(sample['records']):raise ValueError('duplicate sample IDs')
    records=[output[r['id']] for r in sample['records']]
    with args.output.open('x',encoding='utf-8') as f:json.dump({'split':'train','records':records,'coverage':coverage},f,ensure_ascii=False,indent=2)
    print('records',len(records),'changed',sum(bool(r['changes']) for r in records),'businesses',len(coverage),'incomplete',sum(x['status']!='complete' for x in coverage.values()))

if __name__=='__main__':main()
