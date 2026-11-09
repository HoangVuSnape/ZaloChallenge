"""Model review of selected train label proposals, blind to candidate outputs.

Only train questions and proposed labels go to the provider. This model review
is not human adjudication and does not establish benchmark independence alone.
"""
import argparse
import json
import urllib.request
from pathlib import Path
from scripts.experiments.openrouter_qa_probe import api_key,parse_json

MODEL='nvidia/nemotron-3.5-lightning:free'

def main():
    p=argparse.ArgumentParser()
    p.add_argument('labels',type=Path);p.add_argument('review_sample',type=Path);p.add_argument('output',type=Path)
    args=p.parse_args()
    if args.output.resolve().is_relative_to(Path.cwd().resolve()):p.error('output must be outside repository')
    labels=json.loads(args.labels.read_text())['annotations']; sample=json.loads(args.review_sample.read_text())['records']
    selected={r['id'] for r in sample if r['independent_review_sample']}
    items=[{'item':i,'raw':r['raw_question'],'proposed':r.get('proposed_normalization') or r.get('partial_candidate'),'marked_unresolved':r.get('proposed_normalization') is None}
           for i,r in enumerate(labels) if r['id'] in selected]
    if len(items)!=len(selected):raise ValueError('review sample mismatch')
    prompt=('Review Vietnamese business-question normalization. For each item judge whether the proposed text preserves the question meaning, names, numbers, dates and units. '
            'Do not fix or infer a product name unless clear. A partial candidate marked unresolved is not a complete gold label. '
            'Return JSON only: {"reviews":[{"item":integer,"status":"accept"|"revise"|"uncertain","reason":string}]}. '
            'Mark uncertain when more context is necessary. Never infer answers to the business question.\n'+json.dumps(items,ensure_ascii=False))
    payload={'model':MODEL,'temperature':0,'reasoning':{'enabled':False},'max_tokens':4096,'messages':[{'role':'user','content':prompt}]}
    request=urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',data=json.dumps(payload).encode(),
        headers={'Authorization':'Bearer '+api_key(),'Content-Type':'application/json'})
    with urllib.request.urlopen(request,timeout=90) as response:data=json.load(response)
    content=data['choices'][0]['message'].get('content') or ''
    parsed=parse_json(content);reviews=parsed.get('reviews')
    expected={x['item'] for x in items}
    if not isinstance(reviews,list) or {r.get('item') for r in reviews}!=expected or len(reviews)!=len(items):raise ValueError('review does not cover selected items exactly')
    if any(r.get('status') not in ('accept','revise','uncertain') for r in reviews): raise ValueError('invalid review status')
    result={'model':data.get('model'),'request_items':items,'reviews':reviews,'raw_response':content,
            'note':'model review only; no human adjudication; blind to candidate model outputs'}
    with args.output.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print('reviewed',len(reviews),'counts',{s:sum(r['status']==s for r in reviews) for s in ('accept','revise','uncertain')})

if __name__=='__main__':main()
