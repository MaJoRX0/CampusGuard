"""Verify source, label and rule hashes."""
import argparse,json
from pathlib import Path
from .benchmark import HERE, dataset, canonical, digest, require, sentences, rules
from .summary import read

def verify(name,source,output):
    extracted=dataset(name,source)
    decisions,info=read(output,name)
    require(info['inputs_sha256']==digest(canonical(extracted)),'Input sequence differs')
    require(len(extracted)==len(decisions),'Length mismatch')
    for i,((text,y),r) in enumerate(zip(extracted,decisions)):
        units=sentences(text)
        require(digest(text)==r['sha'] and r['label']==y and r['idx']==i,'Input mismatch')
        require(r['parts']==len(units) and sum(map(rules,units))==r['rules_n'],'Rule mismatch')
    print(name,len(extracted),'source texts, labels and rule decisions verified')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('name',choices=['llmail','deepset'])
    p.add_argument('--input',type=Path,default=Path.home()/'Downloads')
    p.add_argument('--folder',type=Path,default=HERE/'measured')
    args=p.parse_args()
    verify(args.name,args.input,args.folder)
