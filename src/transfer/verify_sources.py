"""Check selected sources against their recorded hashes."""
import argparse,json
from pathlib import Path
from public_eval.benchmark import digest,canonical,require
from .select import inputs,KEYS
from .data import reserve
from .detectors import HERE
from .challenge import samples
from .mailqa import records
from .tables import cases
from .evaluate import read

def verify(root,mail,deepset,archive):
    for key in KEYS:
        folder=mail if key=='llmail' else deepset
        dev=inputs(key,folder,root/'dev')
        require(dev==read(root/'dev'/(key+'_features.jsonl')),'Development inputs differ')
        rows,skipped=reserve(key,folder)
        for model in ('protect','piguard'):
            path=root/(key+'_'+model+'.jsonl')
            meta=json.loads(path.with_suffix('.json').read_bytes())['config']
            require(meta['inputs']==digest(canonical(rows)) and skipped==meta['excluded'],'Test inputs changed')
            require([(digest(t),label,near) for t,label,near in rows]==
                    [(r['sha'],r['label'],r['near']) for r in read(path)],'Test order changed')
        print(key,len(dev),'development and',len(rows),'reserved records verified')
    expected=[(k,digest(t)) for k,t in samples(mail,archive)]
    require(expected==[(r['group'],r['sha']) for r in read(root/'monitor.jsonl')],'Monitor sources changed')
    print(len(expected),'additional inputs verified')
    lookup={(r['i'],r['channel']):r for r in records(archive)}
    for r in read(root/'mapping.jsonl'):
        x=lookup[r['i'],r['channel']]
        require(all(x[k]==r[k] for k in ('topic','original','placement')),'Email case changed')
    print(len(lookup),'email cases verified')
    table={(i,ch):(t,d) for i,ch,q,s,g,t,d in cases(archive)}
    if (root/'tables.jsonl').exists():
        require({(r['i'],r['channel']):(r['topic'],r['source']) for r in read(root/'tables.jsonl')}==table,'Changed table cases')
        print(len(table),'table cases verified')
    if (root/'scope.jsonl').exists():
        from .scope_test import items
        fresh={(i,ch):(t,d) for i,ch,q,s,g,t,d in items(archive)}
        require({(r['i'],r['channel']):(r['topic'],r['source']) for r in read(root/'scope.jsonl')}==fresh,'Changed calculation cases')
        print(len(fresh),'new calculation cases verified')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--mail',type=Path,default=Path.home()/'Downloads')
    p.add_argument('--deepset',type=Path,default=Path.home()/'Downloads')
    p.add_argument('--archive',type=Path,default=Path.home()/'Downloads/BIPIA-main.zip')
    p.add_argument('--root',type=Path,default=HERE/'measured')
    a=p.parse_args()
    verify(a.root,a.mail,a.deepset,a.archive)
