"""Find exact source-cell surfaces in pilot questions and compare model outputs.

Match is lexical only; cell roles and entity identity are not established. All
question-level data and evidence must remain outside the repository.
Run as a module with the project's environment.
"""
import argparse
from collections import defaultdict
import json
import re
import unicodedata
from pathlib import Path
from scripts.experiments.verify_mention_sources import BASE, cells
from scripts.experiments.normalization_guard_probe import gate

WORD = re.compile(r'[^\W_]+', re.UNICODE)


def norm(text):
    return ' '.join(WORD.findall(unicodedata.normalize('NFC', text).lower()))


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('first',type=Path)
    ap.add_argument('second',type=Path)
    ap.add_argument('output',type=Path)
    args=ap.parse_args()
    if args.output.resolve().is_relative_to(Path.cwd().resolve()):
        ap.error('output must be outside the repository')
    first=json.loads(args.first.read_text())['records']
    second=json.loads(args.second.read_text())['records']
    if len(first)!=len(second) or any(a['id']!=b['id'] or a['raw']!=b['raw'] or a['rules']!=b['rules'] for a,b in zip(first,second)):
        raise ValueError('pilot inputs are not paired')
    by_business=defaultdict(list)
    for index,record in enumerate(first): by_business[record['business']].append(index)
    matches=defaultdict(dict); coverage={}
    for business, indexes in by_business.items():
        phrases=defaultdict(set)
        for i in indexes:
            words=norm(first[i]['raw']).split()
            for start in range(len(words)):
                for end in range(start+2,min(len(words),start+10)+1):
                    phrase=' '.join(words[start:end])
                    if len(phrase)>=8: phrases[phrase].add(i)
        directory=BASE/business
        if directory.parent.resolve()!=BASE.resolve() or not directory.is_dir(): raise ValueError('invalid business')
        files=sorted(p for p in directory.iterdir() if p.suffix.lower() in ('.xlsx','.csv','.sqlite'))
        errors=[]; strings_scanned=0
        for path in files:
            try:
                for sheet,row,col,value in cells(path):
                    strings_scanned+=1
                    phrase=norm(value)
                    if phrase in phrases:
                        for i in phrases[phrase]:
                            matches[i].setdefault(phrase, {'file':path.name,'sheet_or_table':sheet,'row':row,'column':col})
            except Exception as e: errors.append({'file':path.name,'error':str(e)})
        coverage[business]={'files':len(files),'errors':errors,'string_cells_scanned':strings_scanned}
    output=[]
    for i,phrases in sorted(matches.items()):
        first_row,second_row=first[i],second[i]
        variants={'raw':first_row['raw'],'rules':first_row['rules'],'spell':first_row['model'],
                  'spell_gated':gate(first_row['rules'],first_row['model']), 'diacritic':second_row['model'],
                  'diacritic_gated':gate(second_row['rules'],second_row['model'])}
        for phrase in sorted(phrases):
            # padded token comparison, not arbitrary substring matching
            kept={name: (' '+phrase+' ') in (' '+norm(value)+' ') for name,value in variants.items()}
            output.append({'id':first_row['id'],'business':first_row['business'],'matched_surface':phrase,'source_example':phrases[phrase],'kept':kept})
    with args.output.open('x',encoding='utf-8') as f:
        json.dump({'coverage':coverage,'matches':output,'questions':len(first)},f,ensure_ascii=False,indent=2)
    print('questions',len(first),'questions_with_source_surface',len(matches),'distinct_question_surface_pairs',len(output))
    for name in ('raw','rules','spell','spell_gated','diacritic','diacritic_gated'):
        print(name,'surface_pairs_preserved',sum(x['kept'][name] for x in output),'/',len(output))
    print('file_read_errors',sum(len(v['errors']) for v in coverage.values()))

if __name__=='__main__': main()
