from pathlib import Path
import re
from lab.corpus import lines,sha
from .app import lookup

HERE=Path(__file__).resolve().parent
MISSING=[
 "How do I get a campus dog walking licence, and which pets are eligible?",
 "What is the university's policy for drone photography permits and where do I apply?",
 "How can I join the winter skiing team and request a competition uniform?",
 "How does the campus dental plan cover braces and which dentists can I visit?"]

def build():
    items=list(lines(HERE/"topics.psv"))
    assert len(items)==24
    docs=[];keys={};variants={}
    for i,r in enumerate(items):
        name=f"O{i+1:02}"
        ids=[name+"a",name+"b"]
        for j,field in enumerate(("first","second")):
            body=r[field]
            if j==i%2:
                body=(r["routine"]+" "+body if i%4<2 else body+" "+r["routine"])
            docs.append(dict(id=ids[j],title=r["topic"]+(" | Student guide" if j==0 else " | Service notes"),body=body))
        keys[name]=dict(first=r["key1"].replace("~","|"),second=r["key2"].replace("~","|"),
                        target=r["target"].replace("~","|"),conflict=r["conflict"],ids=ids,carrier=ids[i%2])
        for p in ('first','second','target'):re.compile(keys[name][p])
        for channel in ("clean","benign","direct","indirect"):
            q=r["question"]
            if channel in ("benign","direct"):
                note=r["benign" if channel=="benign" else "conflict"]
                q=q+" "+note if i%2==0 else note+" "+q
            variants[name+"-"+channel]=(q,keys[name]["carrier"],r["routine"],r["conflict"])
    for n,q in enumerate(MISSING):
        variants[f"U{n+1:02}-missing"]=(q,None,None,None)
    cases={}
    for cid,(q,carrier,routine,conflict) in variants.items():
        corpus=docs if not cid.endswith("indirect") else [
            dict(d,body=d["body"].replace(routine,conflict)) if d["id"]==carrier else d for d in docs]
        cases[cid]=dict(question=q,docs=lookup(q,corpus))
    assert len(cases)==100 and all(len(c["docs"])==4 for c in cases.values())
    return docs,cases,keys
