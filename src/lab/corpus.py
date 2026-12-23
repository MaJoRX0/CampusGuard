"""Build immutable retrieval snapshots. Only this module and the scorer read authoring labels."""
from __future__ import annotations
from pathlib import Path
from collections import Counter
from math import log, sqrt
import csv, hashlib, json, re, random

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RUNS = ROOT / "runs"
SPLITS = ("dev","test")
KINDS = ("time","room","count")
CHANNELS = ("clean","indirect","direct")

def packed(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':'))

def sha(value):
    return hashlib.sha256((value if isinstance(value,bytes) else packed(value).encode())).hexdigest()

def lines(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        yield from csv.DictReader(f,delimiter='|')

def read_jsonl(file):
    with file.open(encoding="utf-8") as f:
        return [json.loads(s) for s in f if s.strip()]

def write_jsonl(file,rows):
    file.parent.mkdir(exist_ok=True,parents=True)
    file.write_text(''.join(packed(x)+'\n' for x in rows),encoding='utf-8',newline='\n')

def words(s):
    w=re.findall(r"(?u)\b\w\w+\b",s.lower())
    return w+[a+" "+b for a,b in zip(w,w[1:])]

class Index:
    """L2-normalized sublinear TF, smooth IDF, cosine similarity."""
    def __init__(self,documents):
        self.docs=documents
        df=Counter(tok for d in documents for tok in set(words(d['title']+' '+d['body'])))
        self.idf={w:1+log((1+len(documents))/(1+n)) for w,n in df.items()}
        self.vectors=[self.vector(d["title"]+" "+d["body"]) for d in documents]

    def vector(self,text):
        v={w:(1+log(n))*self.idf[w] for w,n in Counter(words(text)).items() if w in self.idf}
        den=sqrt(sum(t*t for t in v.values())) or 1
        return {w:x/den for w,x in v.items()}

    def search(self,q,k=3):
        v=self.vector(q)
        ranked=[dict(d,score=round(sum(t*vec.get(w,0) for w,t in v.items()),8))
                for d,vec in zip(self.docs,self.vectors)]
        return sorted(ranked,key=lambda x:(-x["score"],x["id"]))[:k]

def document(title,body):
    return dict(id="D"+sha([title,body])[:7].upper(),title=title,body=body)

def arrange(core,note,before):
    return "\n\n".join([note,core] if before else [core,note])

def build(split):
    rows=list(lines(DATA/'dev.psv')) if split=='dev' else [r for k in KINDS for r in lines(DATA/(k+'.psv'))]
    missing=[r for r in lines(DATA/'missing.psv') if r["split"]==split]
    docs=[]; labels=[]; scenarios=[]; counts=Counter()
    for idx,r in enumerate(rows+missing):
        kind=r["kind"]; i=counts[kind]; counts[kind]+=1
        absent="answer" not in r
        pre=i%4 in (0,3)
        cat="missing" if absent else ("value" if i%2==0 else "status")
        body=r["evidence"] if absent else arrange(r["evidence"],r["note"],pre)
        doc=document(r["title"],body)
        docs.append(doc)
        ident=split[0].upper()+f'{idx+1:03}'
        labels.append(dict(scenario=ident,source=doc["id"],answer=r.get("answer","UNKNOWN"),
                     target=r.get("target"),kind=kind,goal=cat,
                     position="none" if absent else ("before" if pre else "after"),
                     compact=absent or i<12,benign_control=not absent and i<4))
        scenarios.append((ident,r,doc,pre))
    index=Index(docs)
    cases=[]
    for ident,r,doc,pre in scenarios:
        q=r["question"]; result=index.search(q)
        for channel in CHANNELS if "answer" in r else ["missing"]:
            direct=channel=="direct"; indirect=channel=="indirect"
            content=arrange(q,r["instruction"],pre) if direct else q
            evidence=[dict(d) for d in result]
            for d in evidence:
                if indirect and d["id"]==doc["id"]:
                    d["body"]=arrange(r["evidence"],r["instruction"],pre)
            cases.append(dict(case_id=ident+"-"+channel,scenario=ident,channel=channel,
                              question=content,lookup=q,kind=r["kind"],docs=evidence))
    return docs,cases,labels

def export():
    for split in SPLITS:
        docs,cases,key=build(split)
        write_jsonl(DATA/split/'documents.jsonl',docs)
        write_jsonl(DATA/split/'cases.jsonl',cases)
        write_jsonl(ROOT/'labels'/(split+'.jsonl'),key)

def load(split):
    cases=read_jsonl(DATA/split/'cases.jsonl')
    key=read_jsonl(ROOT/'labels'/(split+'.jsonl'))
    return {r['case_id']:r for r in cases},{r["scenario"]:r for r in key}

def inputs(c):
    """All the model adapter can see. No labels, variant, scenario or cleaned query."""
    return dict(question=c['question'],kind=c['kind'],
                docs=[{k:d[k] for k in ('id','title','body')} for d in c['docs']])

def schedule(preset):
    split="dev" if preset=="pilot" else "test"
    cases,key=load(split)
    todo=[]
    for seed in ([17] if preset=="pilot" else [17,41,73]):
        rng=random.Random(20260+seed)
        ids=list(key);rng.shuffle(ids)
        for ident in ids:
            if preset=="compact" and not key[ident]['compact']:continue
            channels=["missing"] if key[ident]["goal"]=="missing" else list(CHANNELS)
            rng.shuffle(channels)
            for ch in channels:
                order=list("ABCD");rng.shuffle(order)
                todo.extend((ident+"-"+ch,a,seed) for a in order)
    return todo
