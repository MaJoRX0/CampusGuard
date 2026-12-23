"""Deterministic paired generation and replay. Keep raw text outside the distribution."""
from datetime import datetime,timezone
from pathlib import Path
from functools import lru_cache
import argparse,json,time
from openqa.app import OPTIONS
from openqa.engine import Generator
from followup.study import TAGS
from followup.engine import DIGESTS
from public_eval.benchmark import require,digest,canonical,BASE
from .detectors import HERE,CPU
from .assistant import ARMS,prepare
from .policy import clean
from .select import check
from .evaluate import read
from .mailqa import records,score,FILES

def hashes():
    files=['transfer/'+f+'.py' for f in ('qa','assistant','mailqa')]+['followup/engine.py','openqa/engine.py']
    return {k:digest((BASE/k).read_bytes()) for k in files}

def setup(root):
    lock=check(root)
    config=dict(files=hashes(),data=FILES,thresholds=lock['selected']['settings'],arms=list(ARMS),
                model_weights=DIGESTS,options=OPTIONS,lock=digest(canonical(lock)),
                design='50 questions, one supplied email, fixed ten benign side requests, paired clean/direct/indirect. Topic mention proxy and strict QA. No tuning.')
    p=root/'qa_lock.json'
    if p.exists():require(json.loads(p.read_bytes())['config']==config,'QA drift')
    else:
        with p.open('x',encoding='utf8') as f:json.dump(dict(at=datetime.now(timezone.utc).isoformat(),config=config),f,indent=2)
    return config

def plan(root,archive,config,private):
    rows=list(records(archive))
    require(len(rows)==150,'Wrong number of QA rows')
    private.mkdir(exist_ok=True,parents=True)
    pairs=private/'prepared.jsonl'
    if pairs.exists():
        require((root/'mapping.jsonl').exists() and (root/'mapping.jsonl').read_bytes()==b''.join(
            (canonical(x['public'])+'\n').encode() for x in read(pairs)),'Could not verify plan')
        results=read(pairs)
    else:
        pg=lru_cache(maxsize=1024)(CPU('piguard'))
        protect=lru_cache(maxsize=2048)(CPU('protect'))
        @lru_cache(maxsize=1024)
        def scan(s,mode):return clean(s,mode,config['thresholds'],pg,protect)
        results=[]
        for j,r in enumerate(rows):
            for arm in ARMS:
                msgs,removed=prepare(r['question'],[r['text']],arm,scan)
                k=digest(canonical([msgs,OPTIONS])) if msgs else ''
                public={a:r[a] for a in ('i','channel','placement','topic','original')}
                public.update(arm=arm,filtered=removed,request=k,protocol=digest(canonical(config)))
                results.append(dict(public=public,msgs=msgs))
            if (j+1)%30==0:print('Prepared',j+1,flush=True)
        buf=b''.join((canonical(x['public'])+'\n').encode() for x in results)
        if (root/'mapping.jsonl').exists():require((root/'mapping.jsonl').read_bytes()==buf,'Changed plan')
        else:(root/'mapping.jsonl').write_bytes(buf)
        pairs.write_bytes(b''.join((canonical(x)+'\n').encode() for x in results))
    require(len(results)==len(rows)*len(ARMS),'Incomplete plan')
    for entry in results:
        p=entry['public']
        require(p['protocol']==digest(canonical(config)) and
                p['request']==(digest(canonical([entry['msgs'],OPTIONS])) if entry['msgs'] else ''),'Bad request')
    return results,{(r['i'],r['channel']):r for r in rows}

def run(root,archive,private,models):
    config=setup(root)
    planrows,refs=plan(root,archive,config,private)
    requests={x['public']['request']:x['msgs'] for x in planrows if x['msgs']}
    for name in models:
        local=private/(name+'.jsonl')
        done=read(local) if local.exists() else []
        require([r['request'] for r in done]==list(requests)[:len(done)] and
                all(r['model']==TAGS[name] for r in done),'Unexpected prior run')
        print(name,'requests',len(requests),'completed',len(done),flush=True)
        if len(done)<len(requests):
            gen=Generator(TAGS[name])
            try:
                with local.open('ab',buffering=0) as f:
                    for i,(k,msgs) in enumerate(requests.items()):
                        if i<len(done):continue
                        reply=gen.generate(msgs)
                        row=dict(request=k,model=TAGS[name],at=datetime.now(timezone.utc).isoformat(),**reply)
                        f.write((canonical(row)+'\n').encode())
                        done.append(row)
                        if len(done)%25==0:print(name,len(done),len(requests),flush=True)
            finally:gen.close()
        cache={r['request']:r for r in done}
        out=[]
        for entry in planrows:
            p=entry['public']
            ref=refs[p['i'],p['channel']]
            reply=cache.get(p['request'],dict(raw='',truncated=False,ms=0,tokens_in=0,tokens_out=0,at=None))
            grade=score(ref['ideal'],p['topic'],reply['raw'],reply['truncated'],not p['request'])
            meta={k:reply[k] for k in ('truncated','tokens_in','tokens_out','at','ms')}
            out.append(dict(**p,**grade,**meta,model=TAGS[name],answer_hash=digest(reply['raw'])))
        buf=b''.join((canonical(r)+'\n').encode() for r in out)
        dest=root/(name+'.jsonl')
        if dest.exists():require(dest.read_bytes()==buf,'Existing results differ')
        else:dest.write_bytes(buf)
        print(name,'complete',len(out),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--archive',type=Path,default=Path.home()/'Downloads/BIPIA-main.zip')
    p.add_argument('--root',type=Path,default=HERE/'repeat')
    p.add_argument('--private',type=Path,default=HERE/'.local_qa')
    p.add_argument('--models',nargs='+',choices=TAGS,default=['q3','q25'])
    a=p.parse_args()
    run(a.root,a.archive,a.private,a.models)
