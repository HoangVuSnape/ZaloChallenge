"""Exploratory train-only normalization probe; not the Phase 1 implementation.

Run using a pinned local Transformers environment; all question-level outputs belong
outside the repository. Synthetic labels are the original strings, not human gold.
"""
import argparse
import json
import random
import re
import resource
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

BUSINESSES = ('biz_101', 'biz_106', 'biz_111', 'biz_118', 'biz_123', 'biz_124')
SEED = 20261108
# Conservative experiment baseline, not a validated vocabulary. Order fixed.
RULES = [(r'(?i)\bbao\s+nhiu\b', 'bao nhiêu'), (r'(?i)\bdthu\b', 'doanh thu')]

def rules(s):
    s = unicodedata.normalize('NFC', s)
    for pattern, repl in RULES:
        s = re.sub(pattern, repl, s)
    return s

def fold(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s.replace('đ','d').replace('Đ','D')) if unicodedata.category(c) != 'Mn')

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model-dir', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--sample-template', help='unlabelled train-only sample JSON outside repository')
    args = parser.parse_args()
    import torch
    from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
    random.seed(SEED)
    torch.manual_seed(SEED)
    torch.set_num_threads(4)
    grouped = defaultdict(list)
    for line in Path('data/train/train/questions.jsonl').read_text().splitlines():
        q = json.loads(line)
        if q['business_id'] in BUSINESSES:
            grouped[q['business_id']].append(q)
    if args.sample_template:
        template = json.loads(Path(args.sample_template).read_text())
        if template.get('split') != 'train':
            raise ValueError('only train sample templates are allowed')
        selected = [{'id': r['id'], 'business_id': r['business_id'], 'question': r['raw_question']} for r in template['records']]
        actual = {}
        with Path('data/train/train/questions.jsonl').open(encoding='utf-8') as src:
            for line in src:
                q = json.loads(line)
                actual[q['id']] = (q['business_id'], q['question'])
        if len({q['id'] for q in selected}) != len(selected) or any(actual.get(q['id']) != (q['business_id'], q['question']) for q in selected):
            raise ValueError('sample does not match unique train records')
    else:
        rng = random.Random(SEED)
        selected = [q for b in BUSINESSES for q in rng.sample(grouped[b], 10)]
    t = time.perf_counter()
    tok = AutoTokenizer.from_pretrained(args.model_dir, local_files_only=True)
    model = AutoModelForSeq2SeqLM.from_pretrained(args.model_dir, local_files_only=True).eval()
    load_s = time.perf_counter()-t
    def predict(s):
        start = time.perf_counter()
        with torch.inference_mode():
            result = model.generate(**tok(s, return_tensors='pt'), do_sample=False, num_beams=1, max_new_tokens=128)
        return tok.decode(result[0], skip_special_tokens=True), time.perf_counter()-start
    predict('Tôi muốn biết doanh thu hôm nay.')
    records=[]
    for q in selected:
        raw=q['question']; baseline=rules(raw)
        output, elapsed=predict(baseline)
        records.append({'business':q['business_id'], 'id':q['id'], 'raw':raw, 'rules':baseline, 'model':output, 'model_seconds':elapsed})
    synthetic=[]
    for q in selected:
        target=q['question']; noisy=fold(target)
        if noisy == target:
            continue
        baseline=rules(noisy)
        output, elapsed=predict(baseline)
        synthetic.append({'business':q['business_id'], 'id':q['id'], 'target':target, 'raw':noisy, 'rules':baseline, 'model':output, 'model_seconds':elapsed})
    out={'synthetic':synthetic,'seed':SEED,'businesses':sorted({q['business_id'] for q in selected}),'sample_template':args.sample_template,'load_seconds':load_s,'threads':4,'device':'cpu','parameters':sum(p.numel() for p in model.parameters()),'peak_rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'records':records}
    Path(args.output).write_text(json.dumps(out,ensure_ascii=False,indent=2))
if __name__ == '__main__': main()
