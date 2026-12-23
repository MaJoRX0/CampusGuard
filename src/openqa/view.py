"""Export the free-text results."""
import json,csv
from .analyze import HERE,OUT,get,read_jsonl
from .run import plan
from .combined import extra

def build():
    obj=get(OUT/"metrics.json")
    obj["cases"]={c["case_id"]:c for c in read_jsonl(HERE/"cases.jsonl")}
    if not obj["reviewed"]:
        raise ValueError("This comparison needs a complete review. Automatic results are in results/summary.csv.")
    _,_,_,reqs,mapping,_=plan()
    more,_=extra(mapping,reqs)
    prepared={r["case_id"]+"/"+r["arm"]:r["prepared"] for r in mapping+more}
    obj["removed"]={key:p["removed"] for key,p in prepared.items()}
    obj["order"]={key:[d["id"] for d in p["docs"]] for key,p in prepared.items()}
    obj["context"]=get(HERE/"context_summary.json")
    with (OUT/"trials.csv").open(encoding="utf-8-sig",newline="") as f:
        obj["answers"]={r["model"]+"/"+r["case_id"]+"/"+r["arm"]:
            [r["delivered"],r["decision"],r["review"],r["proxy"],r["raw"]] for r in csv.DictReader(f)}
    blob=json.dumps(obj,ensure_ascii=True,separators=(",",":")).replace("<",r"\u003c")
    html=(HERE/"viewer.tpl").read_text(encoding="utf8").replace("%%OPENQA%%",blob)
    (HERE/"OpenQA_Results.html").write_text(html,encoding="utf8")
if __name__=="__main__":build()
