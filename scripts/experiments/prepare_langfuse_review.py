"""Prepare, without creating it, a normalization review queue draft.

The selected traces are historical QA replays and are not original model calls.
"""
import argparse
import json
import random
import subprocess
from collections import defaultdict
from pathlib import Path
from scripts.experiments.langfuse_publish_train_dataset import environment
from scripts.experiments.rule_candidates import normalize


def main():
    p=argparse.ArgumentParser();p.add_argument('--sample',type=Path,required=True);p.add_argument('--runs',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--seed',type=int,default=20261113);p.add_argument('--targeted',type=int,default=3);args=p.parse_args()
    if args.output.resolve().is_relative_to(Path.cwd().resolve()):p.error('draft output must be outside repo')
    sample=json.loads(args.sample.read_text());runs=json.loads(args.runs.read_text())
    if sample.get('split')!='train' or set(runs)!={'rules','spell','diacritic'}:raise ValueError('invalid sample or conditions')
    groups=defaultdict(list)
    for row in sample['records']:groups[row['business_id']].append(row['id'])
    rng=random.Random(args.seed);selected=[]
    for business in sorted(groups):
        if len(groups[business])<2:raise ValueError('each business needs two sample questions')
        selected.extend(rng.sample(groups[business],2))
    if len(set(selected))!=len(selected):raise ValueError('duplicate selected question IDs')
    random_ids=set(selected)
    targeted=[r['id'] for r in sample['records'] if r['id'] not in selected and any(len(c['meanings'])>1 for c in normalize(r['raw_question'])['candidates'])][:args.targeted]
    selected.extend(targeted)
    requests=[];env=environment()
    for condition,run in runs.items():
        cmd=['npx','--yes','langfuse-cli','api','experiment-items','list','--experiment-id',run,
             '--from-start-time','1970-01-01T00:00:00Z','--fields','core,metadata,io','--all','--json']
        response=subprocess.run(cmd,env=env,capture_output=True,text=True,timeout=60)
        if response.returncode:raise RuntimeError('experiment item lookup failed')
        envelope=json.loads(response.stdout)
        if envelope.get('status')!=200:raise RuntimeError('experiment item lookup failed')
        rows=envelope['body']['data']; by_id={x['metadata']['question_id']:x for x in rows}
        if len(rows)!=len(by_id) or any(q not in by_id for q in selected):raise ValueError('experiment missing or duplicate question IDs')
        for qid in selected:
            item=by_id[qid];output=json.loads(item['output']) if isinstance(item['output'],str) else item['output']
            if output.get('condition')!=condition or not output.get('submitted_question'):raise ValueError('trace lacks submitted question')
            requests.append({'condition':condition,'question_id':qid,'trace_id':item['traceId'],
                             'sample_group':'random' if qid in random_ids else 'targeted_ambiguous'})
    draft={'status':'draft; no queue created','seed':args.seed,'selection':'two random train questions per sampled business',
      'random_question_count':len(selected)-len(targeted),'targeted_ambiguous_count':len(targeted),'question_count':len(selected),'trace_count':len(requests),'traces':requests,
      'score_dimensions':[{'name':'normalization_meaning','categories':['preserved','corrupted','uncertain'],
        'guidance':'Compare original input and submitted question; do not judge SQL or final answer.'},
       {'name':'normalization_protected_spans','categories':['preserved','corrupted','uncertain','not_applicable'],
        'guidance':'Check names, codes, numbers, dates and units; choose uncertain when source evidence is insufficient.'}]}
    with args.output.open('x',encoding='utf-8') as f:json.dump(draft,f,indent=2)
    print('draft questions',len(selected),'traces',len(requests),'no Langfuse queue created')

if __name__=='__main__':main()
