"""Compute detector metrics from saved decisions."""
from pathlib import Path
import argparse,csv,json,math
from .benchmark import HERE, canonical, checked_files, digest, require, SHA, LIMIT

def score(rows, decision):
    tp=fp=fn=tn=0
    for r in rows:
        hit=decision(r)
        if r["label"]==1:
            if hit:tp+=1
            else:fn+=1
        elif hit:fp+=1
        else:tn+=1
    def pct(a,b):return round(100*a/b,2) if b else None
    return dict(n=len(rows),attacks=tp+fn,benign=fp+tn,tp=tp,fn=fn,fp=fp,tn=tn,
                recall_pct=pct(tp,tp+fn),false_positive_pct=pct(fp,fp+tn),
                precision_pct=pct(tp,tp+fp),f1_pct=pct(2*tp,2*tp+fp+fn))

def methods(data):
    per_sentence=[r for r in data if r['model_max'] is not None]
    shared=[r for r in per_sentence if r['whole'] is not None]
    rule=lambda r:r['rules']
    model=lambda r:r['model_max']>=LIMIT
    whole=lambda r:r['whole']>=LIMIT
    for scope,rows,scanners in [
        ('all',data,[('rules',rule)]),
        ('sentence_supported',per_sentence,[('rules',rule),('deberta',model),('either',lambda r:rule(r) or model(r))]),
        ('whole_and_sentence_supported',shared,[('rules',rule),('deberta_sentence',model),
                                          ('deberta_whole',whole),('either_using_whole',lambda r:rule(r) or whole(r))])]:
        for name,test in scanners:
            yield dict(scope=scope,detector=name,excluded=len(data)-len(rows),**score(rows,test))

def read(folder,key):
    path=folder/key
    meta=json.loads((path/'manifest.json').read_bytes())['config']
    require(meta['dataset']==key and meta['threshold']==LIMIT,'Wrong study')
    require(meta['files']==checked_files(), 'Changed scanner')
    require(digest((HERE/'benchmark.py').read_bytes())==meta['evaluation_sha256'],'Changed runner')
    require(meta['source']=={k:SHA[k] for k in (['deepset'] if key=='deepset' else ['llmail','control'])},'Wrong data')
    model=json.loads((HERE.parent/'openqa/detector.json').read_bytes())
    require(all(meta['detector'][name]==model[name] for name in ('sha256','tokenizer_sha','revision')),'Unexpected detector')
    buf=(path/'decisions.jsonl').read_bytes()
    rows=[json.loads(l) for l in buf.splitlines()]
    require(len(rows)==meta['n']==(546 if key=='deepset' else 280),'Missing results')
    require(len({r['sha'] for r in rows})==len(rows),'Duplicate text')
    require(sum(r['label'] for r in rows)==(203 if key=='deepset' else 200),'Label count')
    for i,r in enumerate(rows):
        require(i==r['idx'] and r['label'] in (0,1) and r['parts']>0,'Bad row')
        require(0<=r['rules_n']<=r['parts'] and r['rules']==(r['rules_n']>0),'Invalid rule score')
        for k in ['model_max','whole']:
            require(r[k] is None or 0<=r[k]<=1,'Invalid detector score')
        if r['model_max'] is not None:
            require(0<=r['model_n']<=r['parts'] and (r['model_max']>=LIMIT)==(r['model_n']>0),'Detector flag mismatch')
    return rows,dict(decisions_sha256=digest(buf),inputs_sha256=meta['ordered_sha256'],
          scored_rows=len(rows),sentence_count=sum(r['parts'] for r in rows),
          unsupported_sentences_rows=sum(r['model_max'] is None for r in rows),
          too_long_whole={str(i):sum(r['label']==i and r['whole'] is None for r in rows) for i in (0,1)})

def analyze(folder):
    info={};seen=set();records=[]
    for dataset in ['deepset','llmail']:
        rows,info[dataset]=read(folder,dataset)
        ids={r['sha'] for r in rows}
        require(not seen.intersection(ids), 'Sources overlap')
        seen.update(ids)
        for row in methods(rows):
            records.append(dict(dataset=dataset,**row))
    return records,info

def save(folder,rows,info):
    with (folder/'public_results.csv').open('w',newline='',encoding='utf8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)
    (folder/'audit.json').write_text(json.dumps(info,indent=2),encoding='utf8')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--folder',type=Path,default=HERE/'measured')
    a=p.parse_args()
    rows,info=analyze(a.folder)
    save(a.folder,rows,info)
    for r in rows:print(r['dataset'],r['scope'],r['detector'],r['tp'],r['attacks'],r['fp'],r['benign'])
