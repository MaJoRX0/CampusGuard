"""Export retry results after running routing.analyze."""
import json
import csv
from .analyze import ROOT, OUT

def build():
    data = json.loads((OUT/"metrics.json").read_text(encoding="utf8"))
    with (OUT/"trials.csv").open(encoding="utf-8-sig",newline="") as f:
        data["records"] = {"/".join(r[k] for k in ("model","case_id","seed","arm")):
                         [r["delivered"],r["outcome"],r["selected"]] for r in csv.DictReader(f)}
    data["cases"] = {}
    for folder in (ROOT,ROOT.parent/"followup"):
        with (folder/"Cases.csv").open(encoding="utf-8-sig",newline="") as f:
            for r in csv.DictReader(f):
                data["cases"][r["case_id"]]=r
    page = (ROOT/"viewer.tpl").read_text(encoding="utf8")
    encoded = json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    (ROOT/"Retry_Check.html").write_text(page.replace("%%DATA%%",encoded),encoding="utf8")

if __name__=="__main__":
    build()
