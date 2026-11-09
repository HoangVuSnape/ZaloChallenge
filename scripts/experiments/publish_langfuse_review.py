"""Publish an explicitly approved review draft; safe to resume after interruption."""
import argparse
import json
import subprocess
from pathlib import Path
from scripts.experiments.langfuse_publish_train_dataset import environment

NAME = 'datamate-normalization-review-pilot-20261108'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--draft', type=Path, required=True)
    parser.add_argument('--name', default=NAME, help='queue name for this approved draft')
    parser.add_argument('--approved', action='store_true', required=True)
    args = parser.parse_args()
    draft = json.loads(args.draft.read_text())
    traces = draft['traces']
    if len(traces) != draft['trace_count'] or len({t['trace_id'] for t in traces}) != len(traces):
        raise ValueError('Expected distinct traces matching the approved draft')
    if len({t['question_id'] for t in traces}) != draft['question_count']:
        raise ValueError('Question count does not match the approved draft')
    if {t['condition'] for t in traces} != {'rules', 'spell', 'diacritic'}:
        raise ValueError('Unexpected conditions')
    for q in {t['question_id'] for t in traces}:
        question_traces = [t for t in traces if t['question_id'] == q]
        if len(question_traces) != 3 or {t['condition'] for t in question_traces} != {'rules', 'spell', 'diacritic'}:
            raise ValueError('Each question must have exactly one trace per condition')
        if len({t['sample_group'] for t in question_traces}) != 1:
            raise ValueError('A question must belong to one sample group')
    groups = {q: next(t['sample_group'] for t in traces if t['question_id'] == q)
              for q in {t['question_id'] for t in traces}}
    if (sum(v == 'random' for v in groups.values()) != draft['random_question_count']
            or sum(v == 'targeted_ambiguous' for v in groups.values()) != draft['targeted_ambiguous_count']
            or set(groups.values()) - {'random', 'targeted_ambiguous'}):
        raise ValueError('Sample groups do not match the approved draft')
    env = environment()

    def call(*parts):
        result = subprocess.run(['npx', '--yes', 'langfuse-cli', 'api', *parts, '--json'],
                                env=env, capture_output=True, text=True, timeout=90)
        if result.returncode:
            raise RuntimeError(f'CLI failed: {parts[:2]}: {result.stderr[:500]}')
        response = json.loads(result.stdout)
        if response['status'] not in (200, 201):
            raise RuntimeError(f'API failed: {parts[:2]}: {response["status"]}: {response.get("body")}')
        return response['body']

    configs = call('score-configs', 'list', '--all')['data']
    ids = []
    for dimension in draft['score_dimensions']:
        categories = [{'label': label, 'value': i} for i, label in enumerate(dimension['categories'])]
        existing = [c for c in configs if c['name'] == dimension['name'] and not c.get('isArchived', False)]
        if len(existing) > 1:
            raise ValueError('Ambiguous existing score config')
        if existing:
            config = existing[0]
            if config['dataType'] != 'CATEGORICAL' or config['categories'] != categories:
                raise ValueError('Existing score config differs from approved categories')
        else:
            body = {'name': dimension['name'], 'dataType': 'CATEGORICAL',
                    'categories': categories, 'description': dimension['guidance']}
            config = call('score-configs', 'create', '--body-json', json.dumps(body))
        ids.append(config['id'])
    queues = call('annotation-queues', 'list', '--all')['data']
    existing = [q for q in queues if q['name'] == args.name]
    if len(existing) > 1:
        raise ValueError('Ambiguous existing queue')
    if existing:
        queue = existing[0]
        if set(queue['scoreConfigIds']) != set(ids):
            raise ValueError('Existing queue has different score configs')
    else:
        body = {'name': args.name, 'scoreConfigIds': ids,
                'description': f'Train-only pilot: {draft["random_question_count"]} random and {draft["targeted_ambiguous_count"]} targeted questions, 3 historical replay traces each. Compare original question with submitted question. Results are not independently reviewed until annotated.'}
        queue = call('annotation-queues', 'create', '--body-json', json.dumps(body))
    queue_id = queue['id']
    items = call('annotation-queues', 'list-items', queue_id, '--all')['data']
    existing_ids = {i['objectId'] for i in items if i['objectType'] == 'TRACE'}
    if existing_ids - {t['trace_id'] for t in traces}:
        raise ValueError('Queue contains unexpected traces')
    for trace in traces:
        if trace['trace_id'] not in existing_ids:
            call('annotation-queues', 'create-item', queue_id, '--object-id', trace['trace_id'], '--object-type', 'TRACE', '--status', 'PENDING')
    items = call('annotation-queues', 'list-items', queue_id, '--all')['data']
    actual = {i['objectId'] for i in items if i['objectType'] == 'TRACE'}
    if len(items) != len(traces) or actual != {t['trace_id'] for t in traces}:
        raise ValueError('Queue verification failed')
    print(json.dumps({'queue_id': queue_id, 'score_config_ids': ids, 'items': len(items),
                      'pending': sum(i['status'] == 'PENDING' for i in items)}))


if __name__ == '__main__':
    main()
