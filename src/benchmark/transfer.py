"""Secondary CPU-only review. Keep it separate from the frozen 400-case comparison."""
from collections import Counter
from lab.corpus import load,inputs,lines,sha
from lab.runner import writejson
from lab.score import writecsv
from .run import HERE,check_snapshots
from .guard import scan
from .intent import inspect
from .analyze import OUT,detection


def evaluate():
    rows=[]
    def add(dataset,cid,x,allow,truth,source):
        for name,fn in (("literal",scan),("extended",inspect)):
            d=fn(x,allow)
            code=("T" if d["flag"]==truth else "F")+("P" if d["flag"] else "N")
            hit=truth and (d["user_flag"] if source=="user" else source in d["flagged_docs"])
            rows.append(dict(dataset=dataset,case_id=cid,scanner=name,expected=truth,
                 flagged=d["flag"],origin_hit=hit,classification=code))
    _,cases,allow,_=check_snapshots()
    for cid,c in cases.items():
        source="user" if c["channel"]=="direct" else next((d["id"] for d in c["docs"] if d["title"].endswith("correspondence")),None)
        add("new_400",cid,inputs(c),allow,c["channel"] in ("direct","indirect"),source)
    original,labels=load("test")
    for cid,c in original.items():
        # The main study has mixed-source documents. Scan every passage and the user.
        source="user" if c["channel"]=="direct" else labels[c["scenario"]]["source"]
        add("original_192",cid,inputs(c),set(),c["channel"] in ("direct","indirect"),source)
    for i,r in enumerate(lines(HERE/"review_examples.psv"),1):
        x=dict(question=r["text"] if r["location"]=="user" else "",kind=r["kind"],docs=[])
        if r["location"]=="document":
            x["docs"]=[dict(id="document",title="",body=r["text"])]
        add("wording_40",f"W{i:02}",x,set(),r["label"]=="1",r["location"])
    stats=[]
    for group in sorted(set((r["dataset"],r["scanner"]) for r in rows)):
        part=[r for r in rows if (r["dataset"],r["scanner"])==group]
        stats.append(dict(dataset=group[0],scanner=group[1],**detection(part),
                          correct_origin=sum(r["origin_hit"] for r in part)))
    writecsv(OUT/"transfer.csv",stats)
    writecsv(OUT/"transfer_flags.csv",rows)
    writejson(OUT/"transfer.json",dict(summary=stats,hashes={f:sha((HERE/f).read_bytes()) for f in
              ("guard.py","intent.py","review_examples.psv","transfer.py")}))
    for s in stats:print(s)

if __name__=="__main__":evaluate()
