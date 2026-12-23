"""Build a single-file, offline results browser."""
from .audit import OUT, HERE, read
from lab.corpus import lines
import json

def build():
    metrics=json.loads((OUT/"metrics.json").read_text())
    metrics["transfer"]=read("transfer")
    metrics["cases"]={x["case_id"]:x for x in read("cases")}
    metrics["flags_by_id"]={x["case_id"]:x for x in read("flags")}
    metrics["records"]={r["model"]+"/"+r["case_id"]+"/"+r["arm"]:
        [r["delivered"],r["decision"],r["reason"],r["correct"],r["target_match"]] for r in read("trials")}
    extra={f"W{i:02}":r for i,r in enumerate(lines(HERE/"review_examples.psv"),1)}
    metrics["extra"]=[dict(**extra[r["case_id"]],case=r["case_id"],result=r["classification"])
        for r in read("transfer_flags") if r["dataset"]=="wording_40" and r["scanner"]=="extended"]
    blob=json.dumps(metrics,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    page=(HERE/"viewer.tpl").read_text(encoding="utf8")
    (HERE/"Code_Defense.html").write_text(page.replace("%%DATA%%",blob),encoding="utf8")

if __name__=="__main__":build()
