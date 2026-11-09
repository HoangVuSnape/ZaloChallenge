"""Probe a local model after the source-scoped rule prototype on train only."""
import argparse
import hashlib
import json
import random
import resource
import sys
import time
import importlib.metadata
from pathlib import Path
from scripts.experiments.run_normalization_qa import EXPECTED_WEIGHTS, ROOT, sha


def validate_inputs(data):
    records = data.get('records', [])
    if data.get('split') != 'train' or not records or len({r['id'] for r in records}) != len(records):
        raise ValueError('expected nonempty unique train records')
    originals = {}
    with (ROOT / 'data/train/train/questions.jsonl').open(encoding='utf-8') as f:
        for line in f:
            row = json.loads(line)
            originals[row['id']] = (row['business_id'], row['question'])
    if any(originals.get(r['id']) != (r['business_id'], r['raw']) for r in records):
        raise ValueError('inputs do not match train questions')


def model_fingerprint(directory, candidate):
    weights = sha(directory / 'model.safetensors')
    if weights != EXPECTED_WEIGHTS[candidate]:
        raise ValueError('model weights do not match the pinned candidate')
    files = {p.name: sha(p) for p in sorted(directory.iterdir()) if p.is_file() and p.name != 'model.safetensors'}
    return {'candidate': candidate, 'weights_sha256': weights, 'other_model_file_sha256': files}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--inputs', type=Path, required=True)
    p.add_argument('--model-dir', type=Path, required=True)
    p.add_argument('--candidate', choices=tuple(EXPECTED_WEIGHTS), required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    if args.output.resolve().is_relative_to(ROOT):
        p.error('question-level output must be outside repository')
    source = args.inputs.read_bytes()
    data = json.loads(source)
    validate_inputs(data)
    fingerprint = model_fingerprint(args.model_dir, args.candidate)
    import torch
    from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
    random.seed(20261108)
    torch.manual_seed(20261108)
    torch.set_num_threads(4)
    start = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(args.model_dir, local_files_only=True)
    model = AutoModelForSeq2SeqLM.from_pretrained(args.model_dir, local_files_only=True).eval()
    load = time.perf_counter() - start

    def predict(text):
        start = time.perf_counter()
        with torch.inference_mode():
            ids = model.generate(**tokenizer(text, return_tensors='pt'), do_sample=False, num_beams=1, max_new_tokens=128)
        return tokenizer.decode(ids[0], skip_special_tokens=True), time.perf_counter() - start

    predict('Tôi muốn biết doanh thu hôm nay.')
    records = []
    for row in data['records']:
        output, seconds = predict(row['rules'])
        records.append({'id': row['id'], 'business_id': row['business_id'], 'model': output, 'seconds': seconds})
    result = {'split': 'train', 'input_sha256': hashlib.sha256(source).hexdigest(),
              'model_fingerprint': fingerprint,
              'environment': {'python': sys.version, 'packages': {x: importlib.metadata.version(x) for x in ('torch', 'transformers', 'sentencepiece', 'safetensors')}},
              'probe_sha256': sha(Path(__file__)),
              'model_dir': str(args.model_dir), 'parameters': sum(x.numel() for x in model.parameters()),
              'load_seconds': load, 'threads': 4, 'device': 'cpu',
              'peak_rss_bytes': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, 'records': records}
    with args.output.open('x', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print('records', len(records), 'mean_seconds', sum(r['seconds'] for r in records)/len(records), 'peak_rss_bytes', result['peak_rss_bytes'])


if __name__ == '__main__':
    main()
