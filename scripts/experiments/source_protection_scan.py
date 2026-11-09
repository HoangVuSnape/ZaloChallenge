"""Train-only exact source-cell protection candidates for question normalization.

Reads supported source units without mutation. Completeness applies only to
whole-cell lexical matches of NFC token sequences up to ten tokens, not all
entities, aliases, substrings or business semantics.
"""
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from scripts.experiments.verify_mention_sources import BASE,cells

WORD=re.compile(r'[^\W_]+',re.UNICODE)


def normalized_tokens(text):
    return ' '.join(m.group().lower() for m in WORD.finditer(unicodedata.normalize('NFC',text)))


def scan(business,questions,max_tokens=10):
    if not 1<=max_tokens<=10:raise ValueError('invalid token bound')
    folder=(BASE/business).resolve()
    if folder.parent!=BASE.resolve() or not folder.is_dir():raise ValueError('invalid train business')
    if len(set(questions))!=len(questions):raise ValueError('duplicate question IDs')
    wanted=defaultdict(list); outputs={}
    for qid,raw in questions.items():
        nfc=unicodedata.normalize('NFC',raw);tokens=list(WORD.finditer(nfc))
        outputs[qid]={'nfc':nfc,'matches':[]}
        for i in range(len(tokens)):
            for j in range(i+1,min(len(tokens),i+max_tokens)+1):
                phrase=' '.join(t.group().lower() for t in tokens[i:j])
                wanted[phrase].append((qid,tokens[i].start(),tokens[j-1].end()))
    files=sorted(f for f in folder.iterdir() if f.suffix.lower() in ('.csv','.xlsx','.sqlite'))
    failures=[];cells_scanned=0;seen=set()
    for path in files:
        try:
            for unit,row,col,value in cells(path):
                cells_scanned+=1;key=normalized_tokens(value)
                if key not in wanted:continue
                for qid,start,end in wanted[key]:
                    identity=(qid,start,end)
                    if identity in seen:continue
                    seen.add(identity)
                    outputs[qid]['matches'].append({'start':start,'end':end,
                        'source_example':{'file':path.name,'unit':unit,'row':row,'column':col}})
        except Exception as exc:failures.append({'file':path.name,'error':type(exc).__name__})
    status='complete' if files and not failures else 'partial' if files else 'failed'
    return {'coverage':{'status':status,'files_discovered':len(files),'string_cells_scanned':cells_scanned,
                        'failures':failures,'match_scope':'whole-cell normalized token matches, 1..'+str(max_tokens)+' tokens',
                        'limitations':'does not establish entity identity or alias/substring recall'},'questions':outputs}
