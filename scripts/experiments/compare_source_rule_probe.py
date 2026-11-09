"""Summarize paired development probes; lexical matches are not gold entities."""
import argparse
import hashlib
import json
import statistics
import unicodedata
from pathlib import Path
from scripts.experiments.normalization_guard_probe import digit_sequences
from scripts.experiments.run_normalization_qa import EXPECTED_WEIGHTS


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--inputs', type=Path, required=True)
    p.add_argument('--spell', type=Path, required=True)
    p.add_argument('--diacritic', type=Path, required=True)
    args = p.parse_args()
    raw = args.inputs.read_bytes()
    source = json.loads(raw)
    ids = [r['id'] for r in source['records']]
    variants = {}
    for name in ('spell', 'diacritic'):
        data = json.loads(getattr(args, name).read_text())
        if data['input_sha256'] != hashlib.sha256(raw).hexdigest() or [r['id'] for r in data['records']] != ids:
            raise ValueError('Model inputs and question order must match')
        fingerprint = data.get('model_fingerprint')
        if fingerprint and (fingerprint['candidate'] != name or fingerprint['weights_sha256'] != EXPECTED_WEIGHTS[name]):
            raise ValueError('Model fingerprint does not match condition')
        variants[name] = data
    results = {}
    for condition in ('rules', 'spell', 'diacritic'):
        changed = digits = unmatched_questions = total_matches = unmatched_matches = 0
        per_business = {}
        for i, row in enumerate(source['records']):
            output = row['rules'] if condition == 'rules' else variants[condition]['records'][i]['model']
            original = unicodedata.normalize('NFC', row['raw'])
            output = unicodedata.normalize('NFC', output)
            changed += output != original
            digits += digit_sequences(output) != digit_sequences(original)
            spans = {original[m['start']:m['end']].casefold() for m in row['source_matches']}
            missing = {span for span in spans if span not in output.casefold()}
            total_matches += len(spans)
            unmatched_matches += len(missing)
            unmatched_questions += bool(missing)
            b = per_business.setdefault(row['business_id'], {'n': 0, 'changed': 0, 'digit_changed': 0, 'lexical_missing_questions': 0})
            b['n'] += 1
            b['changed'] += output != original
            b['digit_changed'] += digit_sequences(output) != digit_sequences(original)
            b['lexical_missing_questions'] += bool(missing)
        results[condition] = {'n': len(ids), 'changed_vs_raw': changed, 'digit_sequence_changed_vs_raw': digits,
                              'source_lexical_surfaces': total_matches, 'missing_lexical_surfaces': unmatched_matches,
                              'questions_with_missing_lexical_surface': unmatched_questions, 'per_business': per_business}
        if condition != 'rules':
            data = variants[condition]
            results[condition].update({'mean_model_seconds': statistics.mean(r['seconds'] for r in data['records']),
                                       'peak_rss_bytes': data['peak_rss_bytes'], 'parameters': data['parameters'], 'load_seconds': data['load_seconds'],
                                       'pinned_weights_recorded': bool(data.get('model_fingerprint'))})
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
