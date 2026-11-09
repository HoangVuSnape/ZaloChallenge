"""Create an unlabelled train-only annotation template in a local output file.

This tool makes no claim that a sample is blinded, representative or labelled.
Specify a held-out set and lock the evaluation protocol before using it as such.
"""
import argparse
import json
import random
from collections import defaultdict
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--businesses', nargs='+', required=True)
    parser.add_argument('--seed', type=int, required=True)
    parser.add_argument('--per-business', type=int, default=10)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.per_business < 1 or len(set(args.businesses)) != len(args.businesses):
        parser.error('provide unique businesses and a positive sample size')
    if args.output.resolve().is_relative_to(Path.cwd().resolve()):
        parser.error('write question-level data outside the repository')
    grouped = defaultdict(list)
    with Path('data/train/train/questions.jsonl').open(encoding='utf-8') as src:
        for line in src:
            question = json.loads(line)
            if question['business_id'] in args.businesses:
                grouped[question['business_id']].append(question)
    if any(len(grouped[b]) < args.per_business for b in args.businesses):
        parser.error('a selected business has insufficient train questions')
    rng = random.Random(args.seed)
    records = []
    for business in args.businesses:
        for question in rng.sample(grouped[business], args.per_business):
            records.append({
                'id': question['id'], 'business_id': business,
                'raw_question': question['question'],
                'annotation_status': 'unlabelled',
                'valid_normalizations': [], 'protected_spans': [],
                'ambiguous_spans': [], 'evidence': [], 'notes': '',
                'independent_review_status': 'not_reviewed',
            })
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as dst:
        json.dump({'split': 'train', 'seed': args.seed, 'businesses': args.businesses,
                   'per_business': args.per_business, 'records': records}, dst,
                  ensure_ascii=False, indent=2)


if __name__ == '__main__':
    main()
