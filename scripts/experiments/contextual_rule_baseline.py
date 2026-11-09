"""Experimental context-gated question rules, not a validated production baseline.

The caller supplies source-derived protected NFC spans and an explicit coverage
state. Complete scan coverage is evidence of scope, not proof every entity was
found. Preserve raw text, unchosen candidates and transformations for review.
"""
import re
from scripts.experiments.rule_candidates import normalize

# A small development vocabulary. Conditions remain hypotheses until reviewed.
CONTEXT={
    'dthu':('doanh thu',re.compile(r'(?i)(?<!\w)(?:tháng|thang|tuần|tuan|năm|nam|hôm|hom|tổng|tong|hqua|quý|quy)(?!\w)')),
    'bao nhiu':('bao nhiêu',re.compile(r'(?i)(?<!\w)(?:là|la|được|duoc|đc|dc|tổng|tong|tiền|tien|giá|gia|có|co|bán|ban)(?!\w)')),
    'bnhiu':('bao nhiêu',re.compile(r'(?i)(?<!\w)(?:là|la|được|duoc|đc|dc|tổng|tong|tiền|tien|giá|gia|có|co|bán|ban)(?!\w)')),
    'hqua':('hôm qua',re.compile(r'(?i)(?<!\w)(?:doanh|dthu|bán|ban|đơn|don|cửa|cua|tổng|tong)(?!\w)')),
}


def apply(raw, *, source_protected_spans=(), source_coverage='not_run'):
    if source_coverage not in ('complete','partial','not_run','failed'):raise ValueError('invalid coverage state')
    result=normalize(raw);nfc=result['nfc'];protected=[]
    for span in source_protected_spans:
        a,b=span['start'],span['end']
        if not isinstance(a,int) or not isinstance(b,int) or not 0<=a<b<=len(nfc):raise ValueError('invalid source span')
        protected.append((a,b))
    protected.extend((x['start'],x['end']) for x in result['protected_candidates'])
    changes=[]
    for candidate in result['candidates']:
        key=re.sub(r'\s+',' ',candidate['text'].lower());rule=CONTEXT.get(key)
        if not rule:continue
        replacement,trigger=rule;start,end=candidate['start'],candidate['end']
        context=nfc[max(0,start-40):start]+' '+nfc[end:min(len(nfc),end+40)]
        if source_coverage!='complete' or any(start<b and a<end for a,b in protected) or not trigger.search(context):continue
        changes.append({'start':start,'end':end,'raw_span':candidate['raw_span'],'original':candidate['text'],
                        'replacement':replacement,'reason':'provisional context rule and complete declared source scan',
                        'source':'train-development hypothesis','validated':False})
    primary=nfc
    for change in reversed(changes):primary=primary[:change['start']]+change['replacement']+primary[change['end']:]
    result.update({'primary':primary,'changes':changes,'source_coverage':source_coverage,
                   'warning':'Complete scan does not prove absence of undetected entity conflicts.'})
    return result
