"""Replay stored train QA outputs into a Langfuse dataset experiment.

No model/API inference occurs here. These are retrospective replay traces,
not the original model calls. True transport/provider-failure batches are excluded across conditions. A model
response that is not valid JSON remains an observed pipeline abstention.
"""
import argparse
import json
import os
import re
import subprocess
from pathlib import Path
from langfuse import Evaluation,Langfuse
from scripts.experiments.langfuse_publish_train_dataset import environment
from scripts.experiments.train_answer_score import outcome,load

CONDITIONS=('raw','rules','spell','diacritic')


def main():
    p=argparse.ArgumentParser();p.add_argument('--condition',choices=CONDITIONS,required=True);p.add_argument('--results',type=Path,required=True);p.add_argument('--dataset',required=True);p.add_argument('--sample',type=Path,required=True);p.add_argument('--run-label',required=True);p.add_argument('--spell',type=Path,required=True);p.add_argument('--diacritic',type=Path,required=True);p.add_argument('--validate-only',action='store_true');args=p.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,70}',args.run_label):raise ValueError('invalid run label')
    env=environment()
    for k in ('LANGFUSE_PUBLIC_KEY','LANGFUSE_SECRET_KEY','LANGFUSE_HOST'):os.environ[k]=env[k]
    grouped={}
    for path in args.results.glob('*.json'):
        obj=json.loads(path.read_text())
        if 'items' in obj:grouped.setdefault(obj['business'],{})[obj['condition']]=obj
    def observed(batch):
        return batch['api_error'] is None or (batch['api_error']=='JSONDecodeError' and bool(batch.get('raw_response')))
    sample=json.loads(args.sample.read_text())
    if sample.get('split')!='train':raise ValueError('train-only sample required')
    selected=sample['records']; sample_by_business={}
    questions=load(Path('data/train/train/questions.jsonl'))
    spell_rows=json.loads(args.spell.read_text())['records']; diacritic_rows=json.loads(args.diacritic.read_text())['records']
    if len(spell_rows)!=len(selected) or len(diacritic_rows)!=len(selected):raise ValueError('normalizer output length mismatch')
    variants={}
    for row,a,b in zip(selected,spell_rows,diacritic_rows):
        if a['id']!=row['id'] or b['id']!=row['id'] or a['raw']!=row['raw_question'] or b['raw']!=row['raw_question'] or a['rules']!=b['rules']:
            raise ValueError('normalizer output differs from sample')
        variants[row['id']]={'raw':a['raw'],'rules':a['rules'],'spell':a['model'],'diacritic':b['model']}
    for row in selected:sample_by_business.setdefault(row['business_id'],set()).add(row['id'])
    if len({row['id'] for row in selected})!=len(selected):raise ValueError('duplicate sample question IDs')
    def valid_batch(batch,business):
        ids=[x['answer']['id'] for x in batch['items']]
        requests=batch.get('request_questions',[])
        if not observed(batch) or len(ids)!=len(set(ids)) or set(ids)!=sample_by_business[business] or len(requests)!=len(ids):return False
        return all(request.get('item')==i and request.get('question')==variants[qid][batch['condition']] and request.get('as_of_date')==questions[qid]['as_of_date'] for i,(qid,request) in enumerate(zip(ids,requests)))
    paired_businesses={business for business,items in grouped.items() if business in sample_by_business and all(c in items and valid_batch(items[c],business) for c in CONDITIONS)}
    stored={}
    for business,items in grouped.items():
        batch=items.get(args.condition)
        if not batch:continue
        requests=batch.get('request_questions',[])
        for index,item in enumerate(batch['items']):
            request=requests[index] if index<len(requests) else {}
            stored[item['answer']['id']]={'answer':item['answer'],'submitted_question':request.get('question'),
                'submitted_as_of_date':request.get('as_of_date'),'condition':args.condition,
                'sql':(item.get('plan') or {}).get('sql'),'query_output':item['query_output'],
                'pipeline_error':item['error'],'api_error':batch['api_error'],
                'paired_eligible':business in paired_businesses,'model':batch['model']}
    lf=Langfuse(); dataset=lf.get_dataset(args.dataset)
    dataset_rows={}
    for item in dataset.items:
        if not isinstance(item.metadata,dict) or item.metadata.get('source')!='train':raise ValueError('dataset contains a non-train item')
        qid=item.metadata['question_id']
        if qid in dataset_rows:raise ValueError('duplicate dataset question ID')
        dataset_rows[qid]=item
    if set(dataset_rows)!={r['id'] for r in selected}:raise ValueError('dataset IDs differ from sample')
    refs=load(Path('data/train/train/answers.jsonl'))
    for row in selected:
        item=dataset_rows[row['id']];ref=refs[row['id']]
        if item.metadata['business_id']!=row['business_id'] or item.input.get('question')!=row['raw_question'] or item.input.get('as_of_date')!=questions[row['id']]['as_of_date'] or item.expected_output!={'type':ref['type'],'answer':ref.get('answer'),'alias':ref.get('alias',[])}:
            raise ValueError('dataset input, business, or expected answer differs from train')
    if args.validate_only:
        print('validated dataset items',len(dataset_rows),'paired businesses',len(paired_businesses));lf.flush();return
    run_name='qa-'+args.condition+'-'+args.run_label
    check=subprocess.run(['npx','--yes','langfuse-cli','api','experiments','list','--dataset-id',dataset.id,
        '--name',run_name,'--from-start-time','1970-01-01T00:00:00Z','--all','--json'],
        env=env,capture_output=True,text=True,timeout=60)
    if check.returncode:raise RuntimeError('unable to verify run uniqueness')
    response=json.loads(check.stdout)
    if response.get('status')!=200:raise RuntimeError('unable to verify run uniqueness')
    if any(row.get('name')==run_name for row in response['body']['data']):raise ValueError('run name already exists; use a new run label')
    def task(*,item,**kwargs):
        question_id=item.metadata['question_id'];record=stored.get(question_id)
        if record is None: return {'answer':None,'pipeline_error':'missing_batch','paired_eligible':False}
        return record
    def score(*,output,expected_output,**kwargs):
        if not output.get('paired_eligible'):
            return [Evaluation(name='paired_eligible',value=0,comment='Excluded from all conditions because at least one batch had no observed provider response.')]
        result=outcome(output['answer'],expected_output)
        return [Evaluation(name='paired_eligible',value=1), Evaluation(name='pa_contribution',value={'correct':1,'wrong':-1,'abstain':0}[result],comment=result)]
    try:
        result=dataset.run_experiment(name='DataMate QA feasibility replay',run_name=run_name,
            description='Corrected retrospective replay: malformed model content counts as pipeline abstention; unobserved provider failures are not scored.',
            task=task,evaluators=[score],max_concurrency=4,
            metadata={'condition':args.condition,'run_kind':'historical_replay','split':'train','scorer':'local approximation, not official',
                      'qa_model':'nvidia/nemotron-3-ultra-550b-a55b:free','paired_businesses':sorted(paired_businesses)})
        print('run',args.condition,'items',len(result.item_results),'paired businesses',len(paired_businesses),'url',result.experiment_url)
    finally:lf.flush()

if __name__=='__main__':main()
