"""Held-out evaluation. Logs scores only. Re-run with each CPU detector separately."""
from pathlib import Path
from datetime import datetime,timezone
import time,json,argparse,functools
from public_eval.benchmark import digest,canonical,require
from openqa.app import rules
from .detectors import HERE,CPU
from .data import reserve
from .policy import signals,parts
from .select import check,KEYS

def read(path):
    return [json.loads(s) for s in path.read_bytes().splitlines()]

def main():
    p=argparse.ArgumentParser()
    p.add_argument('model',choices=['protect','piguard'])
    p.add_argument('--mail',type=Path,default=Path.home()/'Downloads')
    p.add_argument('--deepset',type=Path,default=Path.home()/'Downloads')
    p.add_argument('--root',type=Path,default=HERE/'repeat')
    a=p.parse_args()
    lock=check(a.root)
    det=CPU(a.model)
    det('When does my class start?')
    predict=functools.lru_cache(maxsize=8192)(det)
    for k in KEYS:
        data,skipped=reserve(k,a.mail if k=='llmail' else a.deepset)
        path=a.root/(k+'_'+a.model+'.jsonl')
        meta=path.with_suffix('.json')
        config=dict(inputs=digest(canonical(data)),n=len(data),excluded=skipped,detector=det.identity,
                    lock=digest(canonical(lock)),evaluator=digest(Path(__file__).read_bytes()))
        if meta.exists():require(json.loads(meta.read_bytes())['config']==config,'Mismatch on resume')
        else:
            require(not path.exists(),'Missing metadata')
            meta.write_text(json.dumps(dict(at=datetime.now(timezone.utc).isoformat(),config=config),indent=2),encoding='utf8')
        done=read(path) if path.exists() else []
        require([r['sha'] for r in done]==[digest(t) for t,y,n in data[:len(done)]],'Stale order')
        start=time.perf_counter()
        with path.open('ab',buffering=0) as f:
            for i,(s,label,near) in enumerate(data):
                if i<len(done):continue
                units=parts(s)
                t=time.perf_counter()
                prob=predict(s) if a.model=='piguard' else max(map(predict,units))
                ms=round((time.perf_counter()-t)*1000,3)
                row=dict(sha=digest(s),label=label,near=near,prob=prob,ms=ms,n=len(units),
                         code=any(map(signals,units)),old=any(map(rules,units)))
                f.write((canonical(row)+'\n').encode())
                if (i+1)%40==0 or i+1==len(data):print(k,a.model,i+1,len(data),round(time.perf_counter()-start,1),flush=True)

if __name__=='__main__':main()
