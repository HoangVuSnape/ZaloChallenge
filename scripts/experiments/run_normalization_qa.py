"""Reproducible orchestration of the exploratory train-only normalization/QA run.

Models must already be downloaded. Every artifact contains train data and is
written outside the repository. An API key is needed only for the QA stage.
This does not implement an offline challenge submission or an official scorer.
"""
import argparse
import datetime
import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from scripts.experiments.train_answer_score import load,outcome

ROOT=Path(__file__).resolve().parents[2]
EXPECTED_WEIGHTS={'spell':'3c45b9c7763840ea2053a5a21eb018fbd5ee6861d875cba7d72b1f857d5ff697','diacritic':'0dc3361b608903048dfd00fd8dcb3d6174a6cfd4025394504c722ca2487bf52d'}
FILES=('run_normalization_qa.py','normalization_probe.py','openrouter_batch_qa.py','materialize_train_sources.py','restricted_sqlite.py','train_answer_score.py','openrouter_qa_probe.py')


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def run(command):
    print('stage:',command[2] if len(command)>2 else command[0],flush=True)
    subprocess.run(command,cwd=ROOT,check=True)


def observed(batch):
    return batch['api_error'] is None or (batch['api_error']=='JSONDecodeError' and bool(batch.get('raw_response')))


def summarize(sample_path,batch_dir,output):
    sample=json.loads(sample_path.read_text())['records'];refs=load(ROOT/'data/train/train/answers.jsonl')
    groups={};conditions=('raw','rules','spell','diacritic')
    for f in batch_dir.glob('*.json'):
        batch=json.loads(f.read_text())
        if 'items' in batch:groups.setdefault(batch['business'],{})[batch['condition']]=batch
    eligible={b for b,items in groups.items() if all(c in items and observed(items[c]) for c in conditions)}
    counts={c:Counter() for c in conditions}; item_scores={c:{} for c in conditions}
    sample_by_business={}
    for row in sample:sample_by_business.setdefault(row['business_id'],set()).add(row['id'])
    if not eligible <= set(sample_by_business):raise ValueError('unexpected business in batches')
    for b in eligible:
        for cond in conditions:
            ids=[item['answer']['id'] for item in groups[b][cond]['items']]
            if len(ids)!=len(set(ids)) or set(ids)!=sample_by_business[b]:raise ValueError('batch IDs differ from sample')
            for item in groups[b][cond]['items']:
                pred=item['answer'];label=outcome(pred,refs[pred['id']]);counts[cond][label]+=1
                item_scores[cond][pred['id']]={'correct':1,'wrong':-1,'abstain':0}[label]
    expected={x['business_id'] for x in sample};report={'sample_questions':len(sample),'eligible_businesses':sorted(eligible),
       'missing_or_unobserved_businesses':sorted(expected-eligible),'conditions':{}}
    for cond,c in counts.items():
        n=sum(c.values());report['conditions'][cond]={'scored':n,'correct':c['correct'],'wrong':c['wrong'],'abstain':c['abstain'],
          'pa':(c['correct']-c['wrong'])/n if n else None}
    report['paired_vs_rules']={}
    for cond in ('raw','spell','diacritic'):
        if set(item_scores[cond])!=set(item_scores['rules']):raise ValueError('condition IDs not paired')
        differences=[value-item_scores['rules'][qid] for qid,value in item_scores[cond].items()]
        report['paired_vs_rules'][cond]={'n':len(differences),'improved':sum(x>0 for x in differences),
          'worsened':sum(x<0 for x in differences),'unchanged':sum(x==0 for x in differences),
          'mean_pa_delta':sum(differences)/len(differences) if differences else None}
    output.write_text(json.dumps(report,indent=2))
    print(json.dumps(report,ensure_ascii=False),flush=True)
    return len(eligible)==len(expected)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--sample',type=Path,required=True);p.add_argument('--spell-dir',type=Path,required=True);p.add_argument('--diacritic-dir',type=Path,required=True)
    p.add_argument('--normalizer-python',type=Path,required=True);p.add_argument('--qa-python',type=Path,required=True)
    p.add_argument('--run-dir',type=Path,required=True);p.add_argument('--stage',choices=('prepare','normalize','qa','all'),default='all');p.add_argument('--resume',action='store_true');p.add_argument('--retry-unobserved',action='store_true')
    args=p.parse_args();rundir=args.run_dir.resolve()
    if args.retry_unobserved and not args.resume:p.error('--retry-unobserved requires --resume')
    if rundir.is_relative_to(ROOT):p.error('run directory must be outside repository')
    sample=json.loads(args.sample.read_text())
    if sample.get('split')!='train':p.error('only train sample templates are allowed')
    sample_ids=[r['id'] for r in sample['records']]
    if not sample_ids or len(sample_ids)!=len(set(sample_ids)):p.error('sample IDs must be unique and nonempty')
    source_files=[ROOT/'data/train/train/questions.jsonl',ROOT/'data/train/train/answers.jsonl',ROOT/'data/train/train/rulebook.md']
    for business in sorted({r['business_id'] for r in sample['records']}):
        folder=(ROOT/'data/train/train/data'/business).resolve()
        if folder.parent!=(ROOT/'data/train/train/data').resolve() or not folder.is_dir():p.error('invalid business path')
        source_files.extend(f for f in sorted(folder.iterdir()) if f.is_file() and (f.name=='README.md' or f.suffix.lower() in ('.csv','.xlsx','.sqlite')))
    data_hashes={str(f.relative_to(ROOT)):sha(f) for f in source_files}
    def versions(python_path,packages):
        code='import importlib.metadata as m,json,sys; print(json.dumps({"python":sys.version,"packages":{k:m.version(k) for k in '+repr(packages)+'}}))'
        return json.loads(subprocess.check_output([str(python_path),'-c',code],text=True))
    fingerprint={'sample_sha256':sha(args.sample),'train_source_sha256':data_hashes,
      'normalizer_environment':versions(args.normalizer_python,['torch','transformers','sentencepiece','safetensors']),
      'qa_environment':versions(args.qa_python,['python-calamine']),'spell_weights_sha256':sha(args.spell_dir/'model.safetensors'),
      'diacritic_weights_sha256':sha(args.diacritic_dir/'model.safetensors'),
      'source_sha256':{name:sha(ROOT/'scripts/experiments'/name) for name in FILES},
      'qa_model':'nvidia/nemotron-3-ultra-550b-a55b:free','conditions':['raw','rules','spell','diacritic'],
      'model_revisions':{'spell':'32c09da013861cab106aca255949f6871a501965','diacritic':'30ea5a9e4a0b9436e18915fd4dbb5876eaee7325'},
      'note':'experimental external QA; local score approximation; not offline contest inference'}
    if fingerprint['spell_weights_sha256']!=EXPECTED_WEIGHTS['spell'] or fingerprint['diacritic_weights_sha256']!=EXPECTED_WEIGHTS['diacritic']:
        raise ValueError('model weight checksum does not match the declared pinned revisions')
    rundir.mkdir(parents=True,exist_ok=True);manifest=rundir/'manifest.json'
    if manifest.exists():
        if not args.resume:raise FileExistsError('run exists; use --resume')
        if json.loads(manifest.read_text())['fingerprint']!=fingerprint:raise ValueError('run inputs or code changed; use a new run directory')
    else:manifest.write_text(json.dumps({'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'fingerprint':fingerprint,'normalization_artifacts':{}},indent=2))
    record=json.loads(manifest.read_text())
    def verify_artifact(target):
        expected=record.get('normalization_artifacts',{}).get(target.name)
        if not expected or sha(target)!=expected:raise ValueError('normalization artifact missing fingerprint or has changed')
    if args.stage=='prepare': print('manifest prepared:',manifest);return
    spell=rundir/'spell.json';diacritic=rundir/'diacritic.json'
    if args.stage in ('normalize','all'):
        for model,target in ((args.spell_dir,spell),(args.diacritic_dir,diacritic)):
            if target.exists():
                if not args.resume:raise FileExistsError(str(target))
                verify_artifact(target)
                continue
            run([str(args.normalizer_python),str(ROOT/'scripts/experiments/normalization_probe.py'),'--model-dir',str(model),'--sample-template',str(args.sample.resolve()),'--output',str(target)])
            record.setdefault('normalization_artifacts',{})[target.name]=sha(target)
            temp=manifest.with_suffix('.tmp');temp.write_text(json.dumps(record,indent=2));temp.replace(manifest)
    if args.stage in ('qa','all'):
        if not spell.exists() or not diacritic.exists():raise ValueError('run normalization stage first')
        verify_artifact(spell);verify_artifact(diacritic)
        command=[str(args.qa_python),'-m','scripts.experiments.openrouter_batch_qa','--sample',str(args.sample.resolve()),'--spell',str(spell),'--diacritic',str(diacritic),'--outdir',str(rundir/'batches')]
        if args.resume:command.append('--resume')
        if args.retry_unobserved:command.append('--retry-unobserved')
        run(command)
        if not summarize(args.sample,rundir/'batches',rundir/'summary.json'):raise SystemExit('Incomplete paired results: inspect batches and provider errors')

if __name__=='__main__':main()
