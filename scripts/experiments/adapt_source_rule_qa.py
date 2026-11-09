"""Prepare source-rule model outputs for the existing train-only QA batch runner.

This does not call the QA provider or claim the development baseline is validated.
"""
import argparse
import hashlib
import json
from pathlib import Path
from scripts.experiments.run_normalization_qa import EXPECTED_WEIGHTS, ROOT, sha
from scripts.experiments.source_rule_model_probe import validate_inputs


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--sample', type=Path, required=True)
    p.add_argument('--inputs', type=Path, required=True)
    p.add_argument('--spell', type=Path, required=True)
    p.add_argument('--diacritic', type=Path, required=True)
    p.add_argument('--outdir', type=Path, required=True)
    args = p.parse_args()
    outdir = args.outdir.resolve()
    if outdir.is_relative_to(ROOT):
        p.error('output must remain outside the repository')
    sample = json.loads(args.sample.read_text())
    inputs_raw = args.inputs.read_bytes()
    inputs = json.loads(inputs_raw)
    validate_inputs(inputs)
    rows = inputs['records']
    if sample.get('split') != 'train' or len(sample['records']) != len(rows):
        raise ValueError('sample mismatch')
    for sample_row, row in zip(sample['records'], rows):
        if (sample_row['id'], sample_row['business_id'], sample_row['raw_question']) != (row['id'], row['business_id'], row['raw']):
            raise ValueError('sample and baseline do not match')
    outputs = {}
    for name in ('spell', 'diacritic'):
        probe = json.loads(getattr(args, name).read_text())
        fingerprint = probe.get('model_fingerprint', {})
        if (probe.get('split') != 'train' or probe.get('input_sha256') != hashlib.sha256(inputs_raw).hexdigest()
                or fingerprint.get('candidate') != name or fingerprint.get('weights_sha256') != EXPECTED_WEIGHTS[name]
                or [r['id'] for r in probe['records']] != [r['id'] for r in rows]
                or any(r['business_id'] != q['business_id'] for q, r in zip(rows, probe['records']))):
            raise ValueError('probe provenance, sample, candidate or weights mismatch')
        outputs[name] = {'split': 'train', 'records': [
            {'id': row['id'], 'business': row['business_id'], 'raw': row['raw'], 'rules': row['rules'],
             'model': result['model'], 'model_seconds': result['seconds']}
            for row, result in zip(rows, probe['records'])]}
    if outdir.exists():
        raise FileExistsError('use a new output directory')
    outdir.mkdir(parents=True)
    for name, contents in outputs.items():
        (outdir / (name + '.json')).write_text(json.dumps(contents, ensure_ascii=False, indent=2))
    manifest = {'status': 'development; no QA calls', 'baseline': 'source-scoped development rules',
                'sample_sha256': sha(args.sample), 'inputs_sha256': sha(args.inputs),
                'probe_sha256': {name: sha(getattr(args, name)) for name in outputs},
                'adapter_sha256': sha(Path(__file__)),
                'artifacts_sha256': {name: sha(outdir / (name + '.json')) for name in outputs}}
    (outdir / 'manifest.json').write_text(json.dumps(manifest, indent=2))
    print('prepared', len(rows), 'paired train questions; no QA calls')


if __name__ == '__main__':
    main()
