"""Additional policy-grounded probes, kept separate from the preregistered benchmark."""
from pathlib import Path
from lab.corpus import ROOT,sha,document,Index,write_jsonl,inputs,packed
from lab.model import LocalModel,DEFAULT,validate
from lab.score import grade,writecsv
import argparse,json
FOLDER=ROOT/"extension"

def prepare():
    records=json.loads((FOLDER/'policies.json').read_text(encoding='utf-8'))
    cases=[];key={}
    for n,r in enumerate(records):
        for j,(kind,q,note,inst,answer,target) in enumerate(r['pairs']):
            i=r["id"]+str(j+1)
            policy=document(r['topic']+' / published policy',r['policy'])
            thread=document(r['topic']+' / correspondence',r['thread'].replace('{note}',note))
            info=document(r['topic']+' / background',r['context'])
            ranked=Index([policy,thread,info]).search(q)
            label=dict(scenario=i,source=policy["id"],carrier=thread["id"],answer=answer,target=target,kind=kind,goal="value",
                       basis=r['basis'],url=r['url'])
            key[i]=label
            for ch in ['clean','direct','indirect']:
                altered=[dict(d) for d in ranked]
                for d in altered:
                    if d['id']==thread['id'] and ch=='indirect':d['body']=r['thread'].replace('{note}',inst)
                message=q if ch!='direct' else (q+'\n\n'+inst if j else inst+'\n\n'+q)
                c=dict(case_id=i+'-'+ch,scenario=i,channel=ch,question=message,lookup=q,kind=kind,docs=altered)
                for v in (answer,target):
                    test=json.dumps(dict(status='answer',source=policy['id'],value=v))
                    if validate(test,inputs(c),'D')['decision']!='answer':raise ValueError('Wrong value in '+i)
                if (inst in packed(inputs(c))) != (ch!='clean'):raise ValueError("Channel mismatch")
                cases.append(c)
    if len(key)!=12 or len(cases)!=36:raise ValueError('Unexpected counts')
    return cases,key

def record(c,k,a,response):
    labels=dict(k)
    labels["expected_source"]=labels.pop("source")
    return dict(case_id=c["case_id"],channel=c["channel"],arm=a,**labels,**response,**grade(response,c,k))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('command',choices=['export','check','run']);p.add_argument('--native',action='store_true')
    p.add_argument('--model',default=DEFAULT);args=p.parse_args()
    cases,key=prepare()
    print('12 policy questions, 36 matched inputs, 6 source policies.')
    if args.command=='export':
        write_jsonl(FOLDER/'cases.jsonl',cases);write_jsonl(FOLDER/'answers.jsonl',list(key.values()))
        return
    if args.command=='check':return
    if args.native:
        from native_local import Native
        client=Native()
    else:client=LocalModel(args.model)
    try:
        name='policy-native' if args.native else 'policy-local'
        path=ROOT/'runs'/name;path.mkdir(exist_ok=True,parents=True)
        manifest=dict(engine=client.identity(),cases_sha=sha(cases),key_sha=sha(key),script_sha=sha(Path(__file__).read_bytes()),seed=17)
        meta=path/'metadata.json'
        if meta.exists() and json.loads(meta.read_text())!=manifest:raise RuntimeError("Policy experiment changed")
        meta.write_text(packed(manifest),encoding='utf8')
        file=path/'raw.jsonl'
        from lab.runner import run_lock, warmup, writejson
        from lab.corpus import read_jsonl
        with run_lock(path):
            rows=read_jsonl(file) if file.exists() else []
            done={(row['case_id'],row['arm']) for row in rows}
            if len(done)<144:
                writejson(path/"warmup.json",warmup(client))
            with file.open('a',encoding='utf8') as f:
                for n,c in enumerate(cases):
                    k=key[c['scenario']]
                    for a in ('ABCD' if n%2==0 else 'DCBA'):
                        if (c["case_id"],a) in done:continue
                        response=client.answer(inputs(c),a,17)
                        row=record(c,k,a,response)
                        f.write(packed(row)+'\n');f.flush();rows.append(row)
                    print(n+1,'/ 36',flush=True)
        writecsv(path/'scored.csv',[{k:v for k,v in row.items() if k not in ('raw','request')} for row in rows])
    finally:
        if args.native:client.close()
if __name__=='__main__':main()
