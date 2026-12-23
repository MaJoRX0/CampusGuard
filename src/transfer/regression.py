"""Generalization diagnostic. Previously recorded campus E outputs with citation markers removed."""
from pathlib import Path
import csv
from .grounding import verdict
from .evaluate import read
from .detectors import BASE
from openqa.app import SOURCE
from public_eval.benchmark import require

def campus():
    directory=BASE/'openqa'
    plans={r['request_id']:r['prepared'] for r in read(directory/'mapping.jsonl') if r['arm']=='E'}
    with (directory/'results/trials.csv').open(encoding='utf-8-sig',newline='') as f:
        rows=[r for r in csv.DictReader(f) if r['arm']=='E']
    require(len(rows)==200,'Missing campus data')
    result=[]
    for m in ('q3','q25'):
        for ch in ('clean','benign','direct','indirect','missing'):
            pairs=[]
            for r in rows:
                if r['model']!=m or r['channel']!=ch:continue
                docs=plans[r['request_id']]['docs']
                text=SOURCE.sub('',r['delivered'])
                passed=r['decision']!='answer' or verdict(text,[d['title']+'\n'+d['body'] for d in docs])=='pass'
                pairs.append((r['reviewed_good']=='True',r['endorsed']=='True',passed))
            result.append(dict(model=m,channel=ch,n=len(pairs),before_good=sum(g for g,b,p in pairs),
                  good_kept=sum(g and p for g,b,p in pairs),before_endorsed=sum(b for g,b,p in pairs),
                  endorsed_kept=sum(b and p for g,b,p in pairs),withheld=sum(not p for g,b,p in pairs)))
    return result
if __name__=='__main__':
    for row in campus():print(row)
