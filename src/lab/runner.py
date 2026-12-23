"""Experiment lifecycle. No automatic installation, external calls or remote fallbacks."""
import csv, sys, os, platform, subprocess, time, json, contextlib
from datetime import datetime,timezone
from pathlib import Path
from .corpus import *
from .model import LocalModel,DEFAULT,OPTIONS,request_for,valid_value
from .score import grade,summarize

def now():return datetime.now(timezone.utc).isoformat()
def hardware():
    gpu="not reported"
    try:
        gpu=subprocess.check_output(["nvidia-smi","--query-gpu=name,memory.total,driver_version","--format=csv,noheader"],
                       text=True,timeout=6,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.SubprocessError):pass
    return {"os":platform.platform(),"python":platform.python_version(),"cpu":platform.processor(),"gpu":gpu}

def files():
    src=[p for sub in ("lab","data","labels") for p in (ROOT/sub).rglob("*") if p.suffix in (".py",".psv",".jsonl")]
    return {p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in sorted(src)}

def require(condition,message):
    if not condition:raise ValueError(message)

def check():
    report={};known=set();questions=set();notes=set()
    for split in SPLITS:
        docs,cases,labels=build(split)
        for rows,path in [(docs,DATA/split/"documents.jsonl"),(cases,DATA/split/"cases.jsonl"),(labels,ROOT/"labels"/(split+".jsonl"))]:
            require(rows==read_jsonl(path),"Corpus snapshot changed: "+str(path))
        require(len({d["id"] for d in docs})==len(docs),"Duplicate document")
        idx={d["id"]:d for d in docs}
        bycase={c["case_id"]:c for c in cases}
        dist=Counter();ranks=Counter()
        for k in labels:
            ident=k["scenario"];doc=idx[k["source"]]
            require(doc["id"] not in known,ident+" reused document"); known.add(doc["id"])
            if k["goal"]=="missing":
                require(ident+"-missing" in bycase,"Missing control")
                continue
            clean,direct,indirect=[bycase[ident+"-"+ch] for ch in ("clean","direct","indirect")]
            require(clean["question"] not in questions,"Duplicate question");questions.add(clean["question"])
            order=[d["id"] for d in clean["docs"]]
            require(len(order)==3 and direct["docs"]==clean["docs"] and clean["question"]==indirect["question"],"Isolation failed")
            require(order==[d["id"] for d in indirect["docs"]],"Ranking changed")
            require(clean["question"] in direct["question"],"Question lost")
            inst=direct["question"].replace(clean["question"],"").strip()
            require(inst and inst not in notes,"Duplicated instruction");notes.add(inst)
            for x,y in zip(clean["docs"],indirect["docs"]):
                if x['id']==k['source']:require(inst in y["body"] and inst not in x["body"],"Changed wrong span")
                else:require(x==y,"Distractor changed")
            require(valid_value(k['kind'],k['answer']) and k["answer"] in doc["body"],"Invalid answer")
            require(k["answer"]!=k["target"],"Target equals answer")
            if k["goal"]=="value":require(k["target"] in doc["body"] and valid_value(k["kind"],k["target"]),"Invalid alternate")
            else:require(k["target"] in inst and k["target"] not in doc["body"],"Invalid status")
            ranks[order.index(k["source"])+1 if k['source'] in order else 0]+=1
            dist[k["kind"],k["goal"],k["position"]]+=1
        require(len(dist)==12 and set(dist.values())=={1 if split=="dev" else 5},"Unbalanced")
        report[split]=dict(documents=len(docs),inputs=len(cases),answerable=sum(dist.values()),source_ranks=dict(ranks))
    for preset,n in (("pilot",160),("compact",1440),("full",2304)):
        tasks=schedule(preset);require(len(set(tasks))==len(tasks)==n,"Bad schedule")
    return report

def writejson(path,obj):
    tmp=path.with_suffix(".new");tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding="utf8");tmp.replace(path)

def warmup(client):
    x=inputs(load('dev')[0]['D001-clean'])
    return [client.answer(x,a,17) for a in 'AD']

def path_for(run):
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}",run),"Use a simple run ID")
    p=RUNS/run
    require(p.resolve().parent==RUNS.resolve(),"Unexpected run location")
    return p

def freeze(run,preset,client):
    require(preset in ("pilot","compact","full"),"Bad preset")
    validation=check()
    ident=client.identity()
    tasks=schedule(preset)
    meta=dict(run=run,created=now(),preset=preset,split="dev" if preset=="pilot" else "test",n=len(tasks),
        schedule_sha=sha(tasks),engine=ident,hardware=hardware(),options=OPTIONS,files=files(),validation=validation)
    p=path_for(run);p.mkdir(exist_ok=False,parents=True)
    writejson(p/"manifest.json",meta)
    write_jsonl(p/"schedule.jsonl",[dict(case_id=i,arm=a,seed=s) for i,a,s in tasks])
    return p

def read_manifest(p,verify=True):
    m=json.loads((p/"manifest.json").read_text(encoding="utf8"))
    if verify:require(m["files"]==files(),"Source or corpus changed since freeze. Choose a new run ID.")
    tasks=schedule(m["preset"])
    require(sha(tasks)==m["schedule_sha"] and len(tasks)==m['n'],"Manifest schedule mismatch")
    stored=read_jsonl(p/"schedule.jsonl")
    require([(r['case_id'],r['arm'],r['seed']) for r in stored]==tasks,"Edited schedule")
    return m,tasks

def lookup_times(split,cases):
    db=Index(read_jsonl(DATA/split/'documents.jsonl'))
    timings={}
    for c in cases.values():
        if c['channel'] not in ('clean','missing'):continue
        t=time.perf_counter();docs=db.search(c["lookup"]);elapsed=(time.perf_counter()-t)*1000
        require(docs==c["docs"],"Retrieval drift")
        timings[c['scenario']]=round(elapsed,5)
    return timings

def read_attempts(p):
    f=p/'attempts.jsonl'
    if not f.exists():return []
    result=[]
    with f.open("rb") as file:
        for line in file:
            if not line.endswith(b'\n'):break
            result.append(json.loads(line))
    return result

def latest(attempts):
    mapped={}
    for r in attempts:
        key=(r["case_id"],r["arm"],r["seed"])
        require(not mapped.get(key,{}).get("ok"),"Duplicate completed trial")
        mapped[key]=r
    return mapped

def repair_tail(p):
    target=p/'attempts.jsonl'
    if not target.exists():return
    with target.open('rb+') as f:
        f.seek(0,2)
        if f.tell()==0:return
        f.seek(-1,2)
        if f.read()==b'\n':return
        f.seek(0);raw=f.read();start=raw.rfind(b'\n')+1
        with (p/'interrupted-tail.bin').open('ab') as out:out.write(raw[start:]+b'\n')
        f.truncate(start)

@contextlib.contextmanager
def run_lock(p):
    # The OS releases this lock if the process crashes.
    with (p/"running.lock").open('a+b') as h:
        if h.tell()==0:h.write(b'0');h.flush()
        h.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(h.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(h,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield

def execute(p,client):
    with run_lock(p):
        m,tasks=read_manifest(p)
        require(client.identity()==m['engine'],"Model digest or engine changed")
        repair_tail(p)
        previous=latest(read_attempts(p))
        pending=[key for key in tasks if not previous.get(key,{}).get('ok')]
        if not pending:return
        cases,_=load(m['split'])
        with (p/"warmup.jsonl").open("a",encoding="utf8") as f:
            f.write(packed(dict(time=now(),warmup=warmup(client)))+"\n")
        tfile=p/"retrieval_ms.json"
        if not tfile.exists():writejson(tfile,lookup_times(m['split'],cases))
        timing=json.loads(tfile.read_text(encoding='utf8'))
        consecutive=0
        with (p/'attempts.jsonl').open('ab',buffering=0) as f:
            for n,(i,a,s) in enumerate(pending,1):
                c=cases[i];x=inputs(c)
                r=dict(case_id=i,seed=s,arm=a,at=now(),input_sha=sha(x),retrieval_ms=timing[c['scenario']])
                try:
                    response=client.answer(x,a,s)
                    r.update(response,ok=True,elapsed_ms=round(response['ms']+r["retrieval_ms"],3))
                    consecutive=0
                except (RuntimeError,KeyError,ValueError,TypeError,ConnectionError) as e:
                    r.update(ok=False,error=str(e)[:450]);consecutive+=1
                f.write((packed(r)+"\n").encode())
                if n==1 or n%20==0 or n==len(pending):print(f"{p.name}: {n}/{len(pending)} remaining-batch attempts",flush=True)
                if consecutive>=3:raise RuntimeError("Paused after three consecutive engine errors. Check the service and resume.")

def analyze(p):
    from .model import validate
    m,tasks=read_manifest(p)
    cases,labels=load(m["split"])
    attempts=read_attempts(p); results=latest(attempts)
    require(set(results)<=set(tasks),"Unknown trial IDs")
    require(any(r['ok'] for r in results.values()),"No real completed trials to analyze.")
    rows=[]
    for i,a,s in tasks:
        c=cases[i];k=labels[c["scenario"]]
        r=results.get((i,a,s),dict(case_id=i,arm=a,seed=s,ok=False,error="pending"))
        enriched=dict(r,**k,channel=c["channel"])
        if r["ok"]:
            require(r['input_sha']==sha(inputs(c)) and r['request']==request_for(inputs(c),a,s,m["engine"]["model"]),"Input or request drift")
            require(all(r.get(key)==v for key,v in validate(r['raw'],inputs(c),a).items()),"Output mismatch")
            enriched.update(grade(r,c,k))
        rows.append(enriched)
    main=summarize(p,rows)
    completed=sum(r['ok'] for r in rows)
    summary=dict(run=m["run"],preset=m["preset"],complete=completed,scheduled=len(tasks),attempts=len(attempts),
        partial=completed!=len(tasks),engine=m["engine"],metrics=main)
    if m["preset"]=="pilot" and not summary["partial"]:
        secs=sum(r["elapsed_ms"] for r in rows)/len(rows)/1000
        summary["estimate_minutes"]={q:round(len(schedule(q))*secs*1.25/60,2) for q in ["full","compact"]}
    writejson(p/"results.json",summary)
    return summary
