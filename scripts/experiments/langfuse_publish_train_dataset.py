"""Publish an explicitly approved train sample to a self-hosted Langfuse project.

Runs Langfuse CLI with credentials supplied via environment, never CLI arguments.
Inputs and answer references stay local to the user's configured Langfuse server.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
import subprocess
from pathlib import Path


def environment():
    env=os.environ.copy()
    for line in Path('.env').read_text().splitlines():
        if '=' not in line or line.lstrip().startswith('#'):continue
        key,value=line.split('=',1);key=key.strip()
        if key in ('LANGFUSE_PUBLIC_KEY','LANGFUSE_SECRET_KEY','LANGFUSE_BASE_URL','LANGFUSE_HOST'):
            env[key]=value.strip().strip('"\'')
    if 'LANGFUSE_HOST' not in env and 'LANGFUSE_BASE_URL' in env:env['LANGFUSE_HOST']=env['LANGFUSE_BASE_URL']
    if not all(env.get(k) for k in ('LANGFUSE_PUBLIC_KEY','LANGFUSE_SECRET_KEY','LANGFUSE_HOST')):raise ValueError('Langfuse configuration missing')
    return env


def cli(resource,action,body,env):
    result=subprocess.run(['npx','--yes','langfuse-cli','api',resource,action,'--body-file','-','--json'],
                          input=json.dumps(body,ensure_ascii=False),capture_output=True,text=True,env=env,timeout=60)
    if result.returncode: return False, 'CLI exit '+str(result.returncode)
    try: response=json.loads(result.stdout)
    except ValueError: return False, 'non-JSON response'
    status=response.get('status') if isinstance(response,dict) else None
    if not isinstance(status,int) or not 200<=status<300: return False, 'HTTP status '+str(status)
    return True,None


def main():
    p=argparse.ArgumentParser();p.add_argument('--sample',type=Path,required=True);p.add_argument('--dataset',required=True);p.add_argument('--approved',action='store_true',help='confirm that this dataset and its draft were approved');args=p.parse_args()
    if not args.approved:p.error('dataset creation requires prior approval; pass --approved only after approval')
    sample=json.loads(args.sample.read_text())
    if sample.get('split')!='train':raise ValueError('train-only dataset')
    questions={};answers={}
    for path,target in ((Path('data/train/train/questions.jsonl'),questions),(Path('data/train/train/answers.jsonl'),answers)):
        for line in path.read_text().splitlines():
            item=json.loads(line);target[item['id']]=item
    selected=[]
    for row in sample['records']:
        q=questions[row['id']];a=answers[row['id']]
        if q['question']!=row['raw_question'] or q['business_id']!=row['business_id']:raise ValueError('sample mismatch')
        identity=hashlib.sha256((args.dataset+'\0'+q['id']).encode()).hexdigest()[:32]
        selected.append({'datasetName':args.dataset,'id':identity,'input':{'question':q['question'],'as_of_date':q['as_of_date']},
                         'expectedOutput':{'type':a['type'],'answer':a.get('answer'),'alias':a.get('alias',[])},
                         'metadata':{'source':'train','business_id':q['business_id'],'question_id':q['id']}})
    if not selected or len({x['id'] for x in selected})!=len(selected):raise ValueError('sample must have unique nonempty IDs')
    env=environment();ok,error=cli('datasets','create',{'name':args.dataset,'description':'Train-only exploratory normalization and QA comparison; no public/private answers.',
        'metadata':{'split':'train','count':len(selected),'sampling_seed':sample['seed'],'status':'experimental'}},env)
    if not ok: raise RuntimeError('dataset create failed: '+str(error))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(lambda item:cli('dataset-items','create',item,env),selected))
    failed=sum(not ok for ok,_ in results)
    print('requested',len(selected),'successful',len(selected)-failed,'failed',failed)
    if failed: raise SystemExit(1)

if __name__=='__main__':main()
