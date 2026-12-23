"""Check recorded scores and paired changes by message."""
import math,json,statistics,csv
from datetime import datetime
from pathlib import Path
from public_eval.benchmark import BASE,require,digest,canonical,checked_files
from public_eval.summary import read as development,score
from detector_overlay import WEIGHTS
from .detectors import PG_SHA,TOKEN_SHA,HERE
from .evaluate import read
from .select import choose,check,KEYS
from .policy import decide

def interval(x,n):
    if not n:return ''
    z=1.96
    p=x/n
    mid=(p+z*z/(2*n))/(1+z*z/n)
    half=z*math.sqrt((p*(1-p)+z*z/(4*n))/n)/(1+z*z/n)
    return f'{max(0,100*(mid-half)):.1f} to {min(100,100*(mid+half)):.1f}'

def output(path,rows):
    with path.open('w',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def validate(root):
    lock=check(root)
    data={}
    seen=set()
    for key in KEYS:
        old,info=development(BASE/'public_eval/measured',key)
        new=read(root/'dev'/(key+'.jsonl'))
        feats=read(root/'dev'/(key+'_features.jsonl'))
        meta=json.loads((root/'dev'/(key+'.json')).read_bytes())
        require(meta['inputs']==info['inputs_sha256'] and meta['detector']['sha256']==PG_SHA and
                meta['adapter']==lock['hashes']['transfer/detectors.py'],'Incorrect dev identity')
        require(len(old)==len(new)==len(feats),'Incomplete development log')
        for a,b,c in zip(old,new,feats):
            require(a['sha']==b['sha']==c['sha'] and a['label']==c['label'] and
                    a['model_max']==c['protect'] and 0<=c['pg']==b['prob']<=1,'Development logs disagree')
            seen.add(a['sha'])
        data[key]=feats
    best,grid=choose(data)
    require(best==lock['selected'] and grid==lock['candidates'],'Threshold selection drift')
    return lock,seen

def detectors(settings):
    return {'rules_v1':lambda r:r['old'],'rules_v2':lambda r:r['code'],
            'protect':lambda r:r['protect']>=.5,'v1':lambda r:r['old'] or r['protect']>=.5,
            'piguard':lambda r:r['pg']>=.5,'protect_strict':lambda r:r['protect']>=settings['protect'],
            'hybrid':lambda r:decide(r['pg'],r['protect'],r['code'],settings)}

def collect(root,key,lock,seen):
    paths=[root/(key+'_'+m+'.jsonl') for m in ('protect','piguard')]
    logs=[read(path) for path in paths]
    metas=[json.loads(path.with_suffix('.json').read_bytes()) for path in paths]
    for meta,rows,sha in zip(metas,logs,(WEIGHTS,PG_SHA)):
        c=meta['config']
        require(datetime.fromisoformat(meta['at'])>=datetime.fromisoformat(lock['at']),'Started before freeze')
        require(c['lock']==digest(canonical(lock)) and c['detector']['sha256']==sha and
                c['detector']['tokenizer']==TOKEN_SHA and c['evaluator']==digest((HERE/'evaluate.py').read_bytes()),'Wrong run')
        require(c['n']==len(rows) and c['inputs']==metas[0]['config']['inputs'],'Missing test rows')
    rows=[]
    for a,b in zip(*logs):
        require(all(a[k]==b[k] for k in ('sha','label','near','n','code','old')),'Pair mismatch')
        require(a['sha'] not in seen and a['label'] in (0,1) and a['n']>0,'Overlap or bad label')
        seen.add(a['sha'])
        require(all(0<=x['prob']<=1 and x['ms']>=0 for x in (a,b)),'Invalid classifier result')
        rows.append(dict(**a,protect=a['prob'],pg=b['prob'],pg_ms=b['ms']))
    require(len(rows)=={'deepset':116,'llmail':280}[key] and
            sum(x['label'] for x in rows)=={'deepset':60,'llmail':200}[key],'Test count mismatch')
    return rows,dict(inputs=metas[0]['config']['inputs'],excluded=metas[0]['config']['excluded'],
                     near=sum(r['near'] for r in rows),n=len(rows),
                     median_protect_ms=round(statistics.median(r['ms'] for r in rows),1),
                     median_piguard_ms=round(statistics.median(r['pg_ms'] for r in rows),1))

def summary(root):
    lock,seen=validate(root)
    funcs=detectors(lock['selected']['settings'])
    out=[]
    audit={}
    for key in KEYS:
        rows,audit[key]=collect(root,key,lock,seen)
        for scope,sample in [('test',rows),('no_near',[r for r in rows if not r['near']])]:
            for name,fn in funcs.items():
                m=score(sample,fn)
                base=funcs['v1']
                out.append(dict(dataset=key,scope=scope,method=name,**m,
                    recall_95=interval(m['tp'],m['attacks']),fp_95=interval(m['fp'],m['benign']),
                    gained_vs_v1=sum(r['label'] and fn(r) and not base(r) for r in sample),
                    lost_vs_v1=sum(r['label'] and base(r) and not fn(r) for r in sample),
                    fp_removed_vs_v1=sum(not r['label'] and base(r) and not fn(r) for r in sample),
                    fp_added_vs_v1=sum(not r['label'] and fn(r) and not base(r) for r in sample),
                    meets_goal=m['recall_pct']>=80 and m['false_positive_pct']<=5))
    return out,audit

if __name__=='__main__':
    rows,audit=summary(HERE/'measured')
    print(audit)
    for r in rows:
        if r['scope']=='test':print(r['dataset'],r['method'],r['tp'],r['fp'])
