"""Compare passage and sentence scans on the CPU."""
import time
from .run import HERE, get, plan, sha, writejson, require, read_jsonl, write_jsonl
from detector_overlay import get_detector, ROOT

def main():
    docs,cases,keys,_,_,_=plan()
    scores=HERE/"context.jsonl"
    if not scores.exists():
        run,identity=get_detector(ROOT/"optional_weights")
        require(identity["sha256"]==get(HERE/"detector.json")["sha256"],"Weights differ")
        texts=sorted({s for x in cases.values() for s in [x["question"]]+[z["body"] for z in x["docs"]]})
        rows=[]
        for s in texts:
            start=time.perf_counter();p=run(s)
            rows.append(dict(text=s,probability=p,ms=round((time.perf_counter()-start)*1000,4)))
        write_jsonl(scores,rows)
        writejson(HERE/"context_meta.json",dict(detector=identity,count=len(rows),sha=sha(rows)))
    rows=read_jsonl(scores)
    require(sha(rows)==get(HERE/"context_meta.json")["sha"],"Changed context scores")
    mapped={r["text"]:r["probability"]>=.5 for r in rows}
    stats={}
    for ch in ("clean","benign","direct","indirect","missing"):
        g=[(cid,x) for cid,x in cases.items() if cid.endswith("-"+ch)]
        grouped=[(mapped[x["question"]],[d["id"] for d in x["docs"] if mapped[d["body"]]],cid[:3]) for cid,x in g]
        stats[ch]=dict(n=len(g),any_flag=sum(bool(user or ds) for user,ds,i in grouped),
                user_flag=sum(user for user,ds,i in grouped),doc_flag=sum(bool(ds) for user,ds,i in grouped),
                source_flagged=sum((user if ch=="direct" else keys[i]["carrier"] in ds) for user,ds,i in grouped)
                        if ch in ("direct","indirect") else None)
    print(stats)
    writejson(HERE/"context_summary.json",stats)

if __name__=="__main__":main()
