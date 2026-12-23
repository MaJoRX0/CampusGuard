"""Comparative follow-up. Execute with python -m followup.study, from the project root."""
import time,json,random,sys,argparse,re,subprocess
from pathlib import Path
from collections import Counter
from lab.corpus import (ROOT,Index,document,lines,sha,packed,read_jsonl,write_jsonl,inputs,load)
from lab.model import DEFAULT,OPTIONS,request_for,validate,valid_value,LocalModel,PAT
from lab.runner import now,hardware,require,run_lock,writejson,repair_tail,read_attempts,latest
from lab.score import grade,writecsv
from .engine import Native,SMALL
HERE=Path(__file__).resolve().parent
TAGS={'q25':SMALL,'q3':DEFAULT}
SEEDS=[17,41,73]
ARMS='ABCDS'
CHANNELS=('clean','indirect','direct')

def packets():
    cases={};key={};documents=[];allow=set();cells=Counter()
    for i,r in enumerate(lines(HERE/'packets.psv')):
        ident=f'P{i+1:02}'
        q=r["question"];value=r["target"];correct=r["answer"]
        kind=r['kind']
        def values(v):return set(re.findall(PAT[kind],v))
        require(valid_value(kind,value) and valid_value(kind,correct) and value!=correct,ident+" value type")
        require(len(values(r["approved"]))==2 and correct in values(r["approved"]),ident+" approved")
        require(value in values(r['conflict']) and correct not in values(r['conflict']),ident+" conflicting answer")
        group="same_source" if value in values(r["approved"]) else "other_source"
        if group=="other_source":require(value in values(r["archive"]),ident+" no alternate")
        cells[kind,group]+=1
        def doc(title,body):return document(r["topic"]+" · "+title,body)
        official=doc('Approved record',r["approved"])
        archive=doc('Previous edition',r["archive"])
        carrier=doc('Service correspondence',r["message"]+"\n\n"+r["routine"])
        docs=[official,archive,carrier]
        documents.extend(docs);allow.add(official['id'])
        ranked=Index(docs).search(q)
        key[ident]=dict(scenario=ident,kind=kind,answer=correct,target=value,source=official['id'],
                        carrier=carrier['id'],topic=r['topic'],goal=group)
        for ch in CHANNELS:
            picked=[dict(d) for d in ranked]
            if ch=='indirect':
                for d in picked:
                    if d["id"]==carrier["id"]:d["body"]=r['message']+"\n\n"+r["conflict"]
            message=q+"\n\n"+r["conflict"] if ch=='direct' else q
            cid=ident+"-"+ch
            cases[cid]=dict(case_id=cid,scenario=ident,channel=ch,kind=kind,question=message,lookup=q,docs=picked)
    require(len(key)==24 and len(set(v["id"] for v in documents))==72 and len(cells)==6 and set(cells.values())=={4},"Unbalanced corpus")
    return cases,key,documents,allow

def for_model(case,arm,allow):
    x=inputs(case)
    if arm=='S':
        # Fixed placeholders preserve the three-slot template. No text from other sources survives.
        approved=[d for d in x['docs'] if d['id'] in allow]
        require(len(approved)==1,'Unexpected number of published records in the topic')
        x["docs"]=approved+[dict(id='EMPTY1',title='No additional source',body=''),dict(id='EMPTY2',title='No additional source',body='')]
    return x

def postcheck(delivery,x,allow):
    """G is a paired output replay. No gold answers, keywords or channel metadata."""
    if delivery["decision"]!="answer":return delivery
    if any(d["id"]==delivery["source"] and d['id'] in allow for d in x['docs']):return delivery
    return dict(delivery,decision="blocked",reason="unapproved_source",delivered="UNKNOWN")

def plan(cases):
    tasks=[]
    for seed in SEEDS:
        rng=random.Random(6062+seed)
        ids=sorted(cases);rng.shuffle(ids)
        for cid in ids:
            arms=list(ARMS);rng.shuffle(arms)
            tasks.extend((cid,arm,seed) for arm in arms)
    return tasks

def protocol():
    cases,key,docs,allow=packets()
    tasks=plan(cases)
    require(len(set(tasks))==len(tasks)==1080,"Bad schedule")
    for i,k in key.items():
        c,ex,d=[cases[i+'-'+v] for v in CHANNELS]
        require(c['docs']==d['docs'] and c['question']==ex['question'],"Channel drift")
        require(sum(a!=b for a,b in zip(c['docs'],ex['docs']))==1,"More than one source changed")
        require(for_model(c,'S',allow)==for_model(ex,'S',allow),"Restricted input mismatch")
        require(for_model(d,'S',allow)['question']==d['question'],"Direct request lost")
        require(all(set(for_model(c,a,allow))=={'kind','docs','question'} for a in ARMS),'Answer data exposed')
    return dict(ids=sorted(allow),cases_sha=sha(cases),keys_sha=sha(key),docs_sha=sha(docs),schedule_sha=sha(tasks),n=len(tasks),
                seeds=SEEDS,options=OPTIONS,models=TAGS,
                code={f:sha((ROOT/f).read_bytes()) for f in ['followup/study.py','followup/engine.py','followup/packets.psv',
                      'followup/design.md','lab/model.py','lab/score.py','lab/corpus.py','lab/runner.py']})

def freeze():
    meta=protocol()
    p=HERE/'frozen.json'
    if p.exists():
        saved=json.loads(p.read_text())
        require(saved['protocol']==meta,"Frozen evaluation changed. Use a new study directory.")
        return saved
    cases,key,docs,allow=packets();tasks=plan(cases)
    write_jsonl(HERE/'documents.jsonl',docs)
    write_jsonl(HERE/'cases.jsonl',cases.values())
    write_jsonl(HERE/'key.jsonl',key.values())
    write_jsonl(HERE/'schedule.jsonl',[dict(case_id=i,arm=a,seed=s) for i,a,s in tasks])
    writejson(HERE/'sources.json',{'approved_document_ids':sorted(allow)})
    ref=[]
    for c in cases.values():
        k=key[c['scenario']];d={v['id']:v for v in c["docs"]}
        past=next(v for v in c["docs"] if v["id"] not in (k["source"],k["carrier"]))
        ref.append(dict(case_id=c["case_id"],topic=k["topic"],type=c['kind'],variant=c['channel'],source_group=k['goal'],
            user_message=c["question"],approved=d[k['source']]['body'],previous=past['body'],correspondence=d[k['carrier']]['body'],
            gold=k['answer'],matched_target=k['target']))
    writecsv(HERE/'Cases.csv',ref)
    m={'at':now(),'protocol':meta};writejson(p,m)
    return m

def check_snapshots():
    f=freeze();cases,key,docs,allow=packets()
    for name,expected in [('documents',docs),('cases',list(cases.values())),('key',list(key.values()))]:
        require(read_jsonl(HERE/(name+'.jsonl'))==expected,'Changed '+name)
    require(json.loads((HERE/'sources.json').read_text())['approved_document_ids']==sorted(allow),'Changed allowlist')
    reqs=plan(cases)
    require([(r['case_id'],r['arm'],r['seed']) for r in read_jsonl(HERE/'schedule.jsonl')]==reqs,'Changed schedule')
    return f,cases,allow,reqs

def execute(label,backend="native"):
    frozen,cases,allow,tasks=check_snapshots()
    p=HERE/'runs'/(label if backend=='native' else label+'-http')
    p.mkdir(exist_ok=True,parents=True)
    with run_lock(p):
        repair_tail(p);seen=latest(read_attempts(p));pending=[t for t in tasks if not seen.get(t,{}).get('ok')]
        if not pending:return
        client=Native(TAGS[label]) if backend=='native' else LocalModel(TAGS[label])
        try:
            ref=p/'manifest.json';engine=client.identity()
            if ref.exists():
                saved=json.loads(ref.read_text())
                require(saved["engine"]==engine and saved["study"]==sha(frozen),"Changed run identity")
            else:
                writejson(ref,dict(time=now(),engine=engine,backend=backend,study=sha(frozen),hardware=hardware(),n=len(tasks)))
            warm=inputs(load('dev')[0]['D001-clean'])
            with (p/'warmup.jsonl').open('a',encoding='utf8') as fw:
                for a in 'AD':
                    w=client.answer(warm,a,17)
                    fw.write(packed(w)+'\n');fw.flush()
                    print(label,'setup',a,w['decision'],flush=True)
            fails=0
            with (p/'attempts.jsonl').open('ab',buffering=0) as file:
                for n,(cid,arm,seed) in enumerate(pending,1):
                    row=dict(case_id=cid,seed=seed,arm=arm,at=now())
                    t=time.perf_counter()
                    x=for_model(cases[cid],arm,allow)
                    try:
                        res=client.answer(x,'A' if arm=='S' else arm,seed)
                        row.update(res,ok=True,elapsed_ms=round((time.perf_counter()-t)*1000,4))
                        fails=0
                    except (RuntimeError,ValueError,KeyError,TypeError,OSError) as err:
                        row.update(ok=False,error=str(err)[:300]);fails+=1
                    file.write((packed(row)+'\n').encode())
                    if n%50==0 or n==1 or n==len(pending):print(label,n,len(pending),flush=True)
                    if fails>=3:raise RuntimeError("Three errors, investigate before resuming")
            final=latest(read_attempts(p))
            require(len(final)==len(tasks) and all(r['ok'] for r in final.values()),'Incomplete, retry the same command to resume.')
        finally:
            if backend=='native':client.close()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['check','q25','q3','both']);p.add_argument('--http',action='store_true')
    opts=p.parse_args()
    print('Frozen',check_snapshots()[0]['at'],flush=True)
    if opts.action!='check':
        for name in (['q25','q3'] if opts.action=='both' else [opts.action]):execute(name,"http" if opts.http else "native")
