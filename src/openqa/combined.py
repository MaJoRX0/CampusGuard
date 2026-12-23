"""Extra comparison after the main experiment. Both scanners on, plain prompt kept fixed."""
import argparse
from .run import (freeze,plan,sha,HERE,get,messages,OPTIONS,TAGS,Generator,
                  require,run_lock,repair_tail,now,writejson,packed,read_jsonl,hardware)

def extra(mapping,requests):
    """Use D's exact sentence removals with A/B/C formatting and delivery."""
    rows=[];new={}
    for r in mapping:
        if r["arm"]!="D":continue
        p=dict(r["prepared"], separate=False)
        msgs=messages(p)
        h=sha([msgs,OPTIONS]) if msgs else ""
        rows.append(dict(case_id=r["case_id"],arm="F",prepared=p,request_id=h))
        if h and h not in requests:new[h]=msgs
    return rows,new

def verify_plan():
    original,reqs,_=freeze()
    rows,new=extra(plan()[4],reqs)
    cfg=dict(parent=sha(original),implementation=sha((HERE/"combined.py").read_bytes()),
             mapping=sha(rows),order=sorted(new),new=sha(new))
    path=HERE/"combined_plan.json"
    if not path.exists():writejson(path,dict(config=cfg,at=now()))
    meta=get(path)
    require(meta["config"]==cfg,"Changed extra experiment")
    return meta,new

def run(label):
    meta,new=verify_plan()
    p=HERE/"runs"/(label+"_extra")
    p.mkdir(parents=True,exist_ok=True)
    with run_lock(p):
        repair_tail(p)
        log=p/"attempts.jsonl"
        done=read_jsonl(log) if log.exists() else []
        ids=sorted(new)
        require([r["request_id"] for r in done]==ids[:len(done)],"Extra records reordered")
        if len(done)==len(ids):return
        gen=Generator(TAGS[label])
        try:
            engine=gen.identity()
            engine.update(adapter=sha((HERE/"engine.py").read_bytes()),sampling="free response, top_k=40, top_p=0.9, temp=0.2, seed=17")
            require(engine==get(HERE/"runs"/label/"manifest.json")["engine"],"Different model")
            path=p/"manifest.json"
            if not path.exists():
                writejson(path,dict(started=now(),engine=engine,study=sha(meta),hardware=hardware(),planned=len(ids)))
            require(get(path)["study"]==sha(meta) and get(path)["engine"]==engine,"Different run")
            warm=gen.generate([dict(role="user",content="Say ready in one word.")])
            with (p/"warmup.jsonl").open("a",encoding="utf8") as f:f.write(packed(warm)+"\n")
            with log.open("ab",buffering=0) as f:
                for h in ids[len(done):]:
                    row=gen.generate(new[h])
                    f.write((packed(dict(request_id=h,at=now(),**row))+"\n").encode())
            print(label,len(ids),"extra generations")
        finally:gen.close()

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("model",choices=["check",*TAGS])
    tag=ap.parse_args().model
    print(len(verify_plan()[1]),"new requests")
    if tag!="check":run(tag)
