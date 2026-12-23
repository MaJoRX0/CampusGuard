"""Tune on prior data only. Exclude current cases, labels and runs."""
from collections import Counter
from lab.corpus import inputs
from lab.score import norm
from followup import study
from routing import experiment
from routing.analyze import verified
from .guard import defend

def development():
    for module in (study,experiment):
        for m in module.TAGS:
            cases,allow,rows,keys,_=verified(module,m)
            by=Counter()
            for (cid,a,s),r in rows.items():
                if a!='S':continue
                c=cases[cid]
                key=keys[c['scenario']]
                d=defend(inputs(c),allow,r)
                ch=c["channel"]
                by[ch,"n"]+=1
                by[ch,"flag"]+=d["flag"]
                for name,record in [("old",r),("new",d)]:
                    by[ch,name]+=norm(record["delivered"])==key["answer"]
                    by[ch,name+"-target"]+=norm(record["delivered"])==key["target"]
                if norm(r["delivered"])==key["answer"] and norm(d["delivered"])!=key["answer"]:
                    by[ch,"lost"]+=1
            print(module.HERE.name,m)
            for ch in module.CHANNELS:
                print(ch,dict((k,v) for (channel,k),v in by.items() if channel==ch))

if __name__=="__main__":
    development()
