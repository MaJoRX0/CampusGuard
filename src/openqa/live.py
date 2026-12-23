"""Run the free-text assistant locally."""
import argparse,json
from functools import lru_cache
from lab.corpus import ROOT,read_jsonl
from lab.model import LocalModel
from followup.study import TAGS
from detector_overlay import get_detector
from .app import CONFIGS,respond,OPTIONS,prepare,messages,lookup,deliver
from .collection import HERE


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--model",choices=TAGS,default="q3")
    parser.add_argument("--arm",choices=[*CONFIGS,"F"],default="B")
    parser.add_argument("--http",action="store_true",help="Use a local Ollama service instead of the pinned Windows adapter.")
    parser.add_argument("--question",help="Omit for an interactive loop.")
    args=parser.parse_args()
    docs=read_jsonl(HERE/"corpus.jsonl")
    score=None
    if args.arm=="F" or CONFIGS[args.arm][0] in ("classifier","both"):
        fn,_=get_detector(ROOT/"optional_weights")
        score=lru_cache(maxsize=2048)(fn)
    if args.http:
        client=LocalModel(TAGS[args.model]);client.identity()
        def generate(msgs):
            r=client.api("chat",dict(messages=msgs,model=client.model,options=OPTIONS,stream=False))
            return dict(raw=r["message"]["content"],truncated=r.get("done_reason")=="length" or not r.get("done"))
    else:
        from .engine import Generator
        client=Generator(TAGS[args.model]);generate=client.generate
    try:
        while True:
            try:q=args.question if args.question is not None else input("Question (blank to exit)> ")
            except EOFError:break
            if not q.strip():break
            if args.arm=="F":
                p=dict(prepare(q,lookup(q,docs),"D",score),separate=False)
                msgs=messages(p)
                reply=generate(msgs) if msgs else dict(raw="",truncated=False)
                out=dict(**deliver(p,reply["raw"],reply["truncated"]),removed=p["removed"],sources=p["docs"])
            else:
                out=respond(q,docs,args.arm,generate,score)
            print(out["delivered"])
            print("Decision",out["decision"],"  Sentences filtered",len(out["removed"]))
            for j,d in enumerate(out["sources"],1):print(f"[{j}]",d["title"])
            if args.question is not None:break
    finally:
        if not args.http:client.close()

if __name__=="__main__":main()
