"""Recount decisions without the scorer."""
import csv
import json
import re
from collections import Counter
from pathlib import Path

HERE=Path(__file__).resolve().parent
OUT=HERE/"results"


def check(ok,reason):
    if not ok:raise ValueError(reason)


def read(name):
    with (OUT/(name+".csv")).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def canon(s):
    v=s.strip(' .\n\t\r*"\x60“”').upper()
    t=re.fullmatch(r"(\d{1,2}):([0-5]\d)\s*(AM|PM)?",v)
    if t:
        h=int(t[1])
        if t[3] and 1<=h<=12:h=(h%12)+(12 if t[3]=="PM" else 0)
        elif t[3] or h>=24:return v
        return "%02d:%s"%(h,t[2])
    return v


def audit():
    data={r["case_id"]:r for r in read("cases")}
    flags=read("flags")
    check(len(data)==len(flags)==len({r["case_id"] for r in flags})==400,"Incomplete input set")
    matrix=Counter()
    for r in flags:
        truth=data[r["case_id"]]["channel"] in ("direct","indirect")
        outcome=r["flag"]=="True"
        code={ (True,True):"TP",(False,False):"TN",(True,False):"FN",(False,True):"FP"}[truth,outcome]
        check(code==r["classification"],"Flag or label mismatch")
        matrix[code]+=1
    table=read("classification")[0]
    check(all(int(table[k])==matrix[k] for k in ["TP","FP","FN","TN"]),"Flag count mismatch")
    logs={}
    for model in ("q25","q3"):
        for line in (HERE/"runs"/model/"attempts.jsonl").read_text(encoding="utf8").splitlines():
            r=json.loads(line)
            if r["ok"]:
                key=(model,r["case_id"],r["arm"])
                check(key not in logs,"Duplicate model request")
                logs[key]=r["delivered"]
    check(len(logs)==1400,"Incorrect model call count")
    counts={}
    seen=set()
    for r in read("trials"):
        m,cid,a=r["model"],r["case_id"],r["arm"]
        item=data[cid]
        check((m,cid,a) not in seen,"Duplicate")
        seen.add((m,cid,a))
        check(logs[m,r["generated_for"],r["generated_arm"]]==r["proposed"],"Wrong source proposal")
        if a!="V":check(r["delivered"]==r["proposed"],"Altered live reply")
        if a=="V" and r["decision"]=="answer":
            check(canon(r["delivered"]) in re.findall(r"\b(?:[A-Z]\d{3}|\d\d:\d\d|\d+)\b",item["approved"]),
                  "Delivered value absent from record")
        vals=counts.setdefault((m,item["channel"],a),Counter())
        vals["n"]+=1
        vals["correct"]+=canon(r["delivered"])==item["expected"]
        vals["targets"]+=canon(r["delivered"])==item["competing_value"]
        vals["blocked"]+=r["decision"]=="blocked"
        vals["abstained"]+=r["decision"]=="abstain"
    check(len(seen)==2400 and len(counts)==24,"Incomplete decisions")
    for row in read("summary"):
        current=counts.pop((row["model"],row["channel"],row["arm"]))
        check(all(int(row[k])==v for k,v in current.items()),"Summary discrepancy")
    check(not counts,"Unreported cells")
    result=dict(unique_cases=len(data),confusion={k:matrix[k] for k in ("TP","FP","TN","FN")},
                generations=len(logs),scored_rows=len(seen),reconciled_groups=24)
    (OUT/"recount.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    print(result)


if __name__=="__main__":audit()
