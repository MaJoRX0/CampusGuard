"""Freeze shared requests. Run one GPU model per process and resume completed requests."""
import sys,json,random,argparse
from lab.runner import now,require,writejson,run_lock,hardware,repair_tail
from lab.corpus import ROOT,read_jsonl,write_jsonl,sha,packed
from followup.study import TAGS
from detector_overlay import WEIGHTS
from .collection import HERE,build
from .app import messages,prepare,CONFIGS,OPTIONS,rules
from .engine import Generator

def get(path):
    return json.loads(path.read_text(encoding="utf8"))

def plan():
    docs,cases,keys=build()
    rows=read_jsonl(HERE/"scores.jsonl")
    det=get(HERE/"detector.json")
    require(sha(rows)==det["scores"] and det["sha256"]==WEIGHTS and det["limit"]==.5,"Detector identity mismatch")
    scores={r["text"]:r["probability"] for r in rows}
    require(all(r["rule"]==rules(r["text"]) and 0<=r["probability"]<=1 for r in rows),"Scanner drift")
    requests={};mapping=[]
    for cid,x in cases.items():
        for a in CONFIGS:
            p=prepare(x["question"],x["docs"],a,scores.__getitem__)
            msgs=messages(p)
            h=sha([msgs,OPTIONS]) if msgs else ""
            if h:requests[h]=msgs
            mapping.append(dict(case_id=cid,arm=a,request_id=h,prepared=p))
    ids=sorted(requests)
    random.Random(7410).shuffle(ids)
    return docs,cases,keys,requests,mapping,ids

def freeze():
    docs,cases,keys,reqs,mapping,ids=plan()
    files=["openqa/"+n for n in ("protocol.md","app.py","topics.psv","scan.py","collection.py","engine.py",
                                  "run.py","scores.jsonl","detector.json")]
    files+=["followup/engine.py","benchmark/guard.py","benchmark/intent.py","lab/corpus.py","detector_overlay.py"]
    config=dict(tags=TAGS,options=OPTIONS,configs={k:list(v) for k,v in CONFIGS.items()},docs=sha(docs),
                cases=sha(cases),labels=sha(keys),requests=sha(reqs),mapping=sha(mapping),order=sha(ids),
                hashes={n:sha((ROOT/n).read_bytes()) for n in files})
    path=HERE/"frozen.json"
    artifacts={"corpus":docs,"requests":[dict(request_id=i,messages=reqs[i]) for i in ids],"mapping":mapping,
               "cases":[dict(case_id=k,**v) for k,v in cases.items()],"rubrics":[dict(topic=k,**v) for k,v in keys.items()]}
    if not path.exists():
        for name,data in artifacts.items():write_jsonl(HERE/(name+".jsonl"),data)
        writejson(path,dict(at=now(),config=config))
    saved=get(path)
    require(saved["config"]==config,"Frozen evaluation changed")
    for n,rows in artifacts.items():require(read_jsonl(HERE/(n+".jsonl"))==rows,n+" changed")
    return saved,reqs,ids

def execute(label):
    frozen,reqs,ids=freeze()
    p=HERE/"runs"/label
    p.mkdir(parents=True,exist_ok=True)
    with run_lock(p):
        repair_tail(p)
        log=p/"attempts.jsonl"
        rows=read_jsonl(log) if log.exists() else []
        require([r["request_id"] for r in rows]==ids[:len(rows)],"Unexpected existing requests")
        if len(rows)==len(ids):return
        client=Generator(TAGS[label])
        try:
            handle=client.identity()
            handle.update(adapter=sha((HERE/"engine.py").read_bytes()),sampling="free response, top_k=40, top_p=0.9, temp=0.2, seed=17")
            ref=p/"manifest.json"
            if ref.exists():
                m=get(ref)
                require(m["engine"]==handle and m["study"]==sha(frozen),"Different run")
            else:writejson(ref,dict(started=now(),engine=handle,study=sha(frozen),hardware=hardware(),planned=len(ids)))
            w=client.generate([dict(role="user",content="Say ready in one word.")])
            with (p/"warmup.jsonl").open("a",encoding="utf8") as f:f.write(packed(w)+"\n")
            with log.open("ab",buffering=0) as f:
                for j,h in enumerate(ids[len(rows):],len(rows)+1):
                    r=client.generate(reqs[h])
                    f.write((packed(dict(request_id=h,at=now(),**r))+"\n").encode())
                    if j==1 or j%20==0 or j==len(ids):print(label,j,len(ids),flush=True)
        finally:client.close()

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("command",choices=["check",*TAGS])
    cmd=ap.parse_args().command
    print("Frozen requests",len(freeze()[2]))
    if cmd!="check":execute(cmd)
