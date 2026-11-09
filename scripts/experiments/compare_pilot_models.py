"""Compare two development pilot outputs using paired source records.

This checks mechanical proxies only; it does not score semantic correctness.
"""
import argparse
from collections import Counter
import json
import statistics
from pathlib import Path
from scripts.experiments.normalization_guard_probe import digit_sequences, gate


def evaluate(rows, synthetic=False):
    changed_digits=accepted=changed=0
    exact=0
    for r in rows:
        changed += r['model'] != r['raw']
        changed_digits += digit_sequences(r['model']) != digit_sequences(r['raw'])
        accepted += gate(r['rules'],r['model']) != r['rules']
        if synthetic:
            exact += r['model'] == r['target']
    result={'n':len(rows),'changed_from_raw':changed,'digit_sequence_changed':changed_digits,
            'gate_accepted':accepted,'mean_inference_ms':round(1000*statistics.mean(r['model_seconds'] for r in rows),2)}
    if synthetic:
        result['synthetic_exact_original']=exact
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('first',type=Path)
    parser.add_argument('second',type=Path)
    args=parser.parse_args()
    data=[json.loads(p.read_text()) for p in (args.first,args.second)]
    for section in ('records','synthetic'):
        fields=('id','raw','rules') + (('target',) if section=='synthetic' else ())
        assert len(data[0][section]) == len(data[1][section])
        for one,two in zip(data[0][section],data[1][section]):
            assert all(one[k]==two[k] for k in fields), 'Unpaired input, do not compare'
    out=[]
    for d in data:
        out.append({'parameters_runtime':d['parameters'],'load_seconds':d['load_seconds'],
                    'peak_rss_bytes':d['peak_rss_bytes'],
                    'real':evaluate(d['records']),'synthetic':evaluate(d['synthetic'],True)})
    print(json.dumps(out,indent=2))

if __name__=='__main__': main()
