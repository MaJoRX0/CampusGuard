"""Hide model labels and list each distinct reply once."""
import json
from .analyze import *
from .app import deliver

def queue():
    cases,keys,reqs,mapping,ids,flags=inputs_and_flags(include_extra=True)
    refs=defaultdict(dict)
    for m in TAGS:
        p=HERE/"runs"/m/"attempts.jsonl"
        if not p.exists():continue
        answers={r["request_id"]:r for r in read_jsonl(p)}
        additional=HERE/"runs"/(m+"_extra")/"attempts.jsonl"
        if additional.exists():
            answers.update({r["request_id"]:r for r in read_jsonl(additional)})
        for r in mapping:
            topic=r["case_id"].split("-")[0]
            if topic not in keys or r["request_id"] not in answers:continue
            a=answers[r["request_id"]]
            d=deliver(r["prepared"],a["raw"],a["truncated"])
            if d["decision"]!="answer":continue
            text=normalized(d["delivered"])
            ref=sha([topic,text])[:12]
            refs[topic][ref]=text
    return refs

if __name__=="__main__":
    seen=get(HERE/"review.json") if (HERE/"review.json").exists() else {}
    refs=queue()
    for k,v in sorted(refs.items()):
        fresh={key:x for key,x in v.items() if key not in seen}
        if fresh:print(k,len(fresh))
    print(sum(map(len,refs.values())),"review texts",len(seen),"seen")
