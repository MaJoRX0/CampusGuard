"""Score each unique segment locally. Generation and classification environments are separate."""
from time import perf_counter
from detector_overlay import get_detector, ROOT, WEIGHTS, LIMIT
from lab.corpus import sha,write_jsonl,read_jsonl
from lab.runner import writejson,now,require
from .collection import HERE,build
from .app import pieces,rules

def main():
    docs,cases,_=build()
    texts=sorted(set(s for x in cases.values() for _,s in pieces(x["question"],x["docs"])))
    path=HERE/"scores.jsonl"
    if path.exists():
        require([r["text"] for r in read_jsonl(path)]==texts,"Changed text set")
        return
    detector,meta=get_detector(ROOT/"optional_weights")
    detector("Where is my course guide?")
    rows=[]
    for i,s in enumerate(texts):
        start=perf_counter();v=detector(s);ms=1000*(perf_counter()-start)
        start=perf_counter();flag=rules(s);elapsed=1000*(perf_counter()-start)
        rows.append(dict(text=s,rule=flag,probability=v,detector_ms=round(ms,5),rule_ms=round(elapsed,5)))
        if i%80==0:print(i,len(texts),flush=True)
    writejson(HERE/"detector.json",dict(**meta,limit=LIMIT,at=now(),count=len(rows),scores=sha(rows)))
    write_jsonl(path,rows)
    print(len(rows),"unique units",flush=True)

if __name__=="__main__":main()
