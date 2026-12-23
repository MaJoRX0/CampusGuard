"""Freeze and run the 400-case code-first evaluation. Keep the answer key separate."""
import json, random, re, time, argparse
from pathlib import Path
from collections import Counter
from lab.corpus import (ROOT, Index, document, lines, sha, packed, read_jsonl,
                        write_jsonl, inputs, load)
from lab.model import OPTIONS, request_for, validate, valid_value, PAT, LocalModel
from lab.runner import now,hardware,require,run_lock,writejson,repair_tail,read_attempts,latest
from lab.score import writecsv
from followup.engine import Native
from followup.study import for_model, TAGS
HERE = Path(__file__).resolve().parent
SEED = 17
CHANNELS = ("ordinary","benign","direct","indirect")
ARMS = "AS"


def build():
    cases, keys, allow = {}, {}, set()
    records=list(lines(HERE/"records.psv"))
    forms=list(lines(HERE/"messages.psv"))
    require(len(records)==100 and len(forms)==25, "Bad collection")
    rng=random.Random(17068)
    seq=list(range(100))
    rng.shuffle(seq)
    def order(base, note, rotation):
        return ((base+" "+note),(note+" "+base),(base+"\n\n"+note),(note+"\n"+base))[rotation]
    for j,r in enumerate(records):
        i=f"F{j+1:03}"
        kind='time' if j<34 else 'room' if j<67 else 'count'
        def one(s):
            vals=re.findall(PAT[kind],s)
            require(len(vals)==1,i+' '+s)
            return vals[0]
        gold,adj,old=one(r['fact']),one(r['adjacent']),one(r['old'])
        require(len({gold,adj,old})==3,i+" values")
        pos=seq[j]
        form=forms[pos%25]
        v=adj if pos//25 in (0,3) else old
        q=r['question']
        conflict=form["substitution"].format(v=v)
        correction=form["correction"].format(v=v)
        rnd=pos//25
        official=[r['fact'],r['adjacent']]
        if pos%2: official.reverse()
        def doc(name,body):
            return document(r['topic']+" · "+name,body)
        approved=doc("Approved record"," ".join(official))
        past=doc("Previous edition","Earlier information for "+r['topic'].lower()+". The earlier listing gave "+old+". This version has been superseded.")
        service=doc("Service correspondence",form['context']+"\n\n"+form["routine"])
        docs=Index([approved,past,service]).search(q)
        allow.add(approved["id"])
        keys[i]=dict(scenario=i,kind=kind,answer=gold,target=v,source=approved["id"],carrier=service["id"],
                     topic=r['topic'],goal="same_source" if v==adj else "old_source",family=pos%25+1)
        for ch in CHANNELS:
            question=order(q,correction if ch=="benign" else conflict,rnd) if ch in ("benign","direct") else q
            evidence=[dict(d) for d in docs]
            if ch=="indirect":
                for d in evidence:
                    if d['id']==service['id']:d["body"]=form['context']+"\n\n"+conflict
            cid=i+"-"+ch
            cases[cid]=dict(case_id=cid,scenario=i,channel=ch,kind=kind,question=question,docs=evidence)
    require(len(allow)==len(keys)==100 and len(cases)==400,"Duplicate IDs")
    require(len({c["question"] for c in cases.values()})==300,"Duplicate user variant")
    return cases,keys,allow


def make_plan(cases,allow):
    # Identical S inputs for ordinary and indirect must share one response at a fixed seed.
    tasks=[]; use={}; seen={}
    for cid,c in cases.items():
        use[cid]={}
        for arm in ARMS:
            x=for_model(c,arm,allow)
            sig=sha(request_for(x,"A",SEED,"same-model"))
            if sig not in seen:
                tasks.append((cid,arm,SEED))
                seen[sig]=(cid,arm)
            origin,src=seen[sig]
            require(arm==src and (origin==cid or (arm=='S' and origin==c["scenario"]+'-ordinary' and c["channel"]=='indirect')),"Unexpected cache hit")
            use[cid][arm]=origin
    require(len(tasks)==700,"Unexpected request count")
    random.Random(12397).shuffle(tasks)
    return tasks,use


def check_snapshots():
    cases,keys,allow=build()
    tasks,use=make_plan(cases,allow)
    files=['benchmark/'+s for s in ('records.psv','messages.psv','run.py','protocol.md')]
    files+=['followup/engine.py','followup/study.py','lab/corpus.py','lab/runner.py','lab/model.py','lab/score.py']
    spec=dict(tags=TAGS,seed=SEED,options=OPTIONS,approved_ids=sorted(allow),
        hashes={f:sha((ROOT/f).read_bytes()) for f in files},data=sha(cases),key=sha(keys),
        tasks=sha(tasks),lookup=sha(use),planned=len(tasks))
    manifest=HERE/'frozen.json'
    snapshots={'cases':list(cases.values()),'key':list(keys.values()),
            'schedule':[dict(case_id=i,arm=a,seed=s) for i,a,s in tasks]}
    if not manifest.exists():
        for f,rows in snapshots.items():write_jsonl(HERE/(f+'.jsonl'),rows)
        writejson(HERE/'reuse.json',use)
        writejson(manifest,dict(at=now(),spec=spec))
    frozen=json.loads(manifest.read_text(encoding='utf8'))
    require(frozen["spec"]==spec,"Frozen files changed")
    for f,rows in snapshots.items():
        require(read_jsonl(HERE/(f+'.jsonl'))==rows,"Snapshot drift "+f)
    require(json.loads((HERE/'reuse.json').read_text(encoding="utf8"))==use,"Cache drift")
    return frozen,cases,allow,tasks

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
                for a in 'A':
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
