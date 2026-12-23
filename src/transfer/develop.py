"""Additional diagnostic. Run the classifier on complete inputs. Do not load any reserved records."""
import time,json
from pathlib import Path
from public_eval.benchmark import dataset,canonical,digest,require
from public_eval.summary import read
from .detectors import HERE,CPU

def main():
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--mail',type=Path,default=Path.home()/'Downloads')
    p.add_argument('--deepset',type=Path,default=Path.home()/'Downloads')
    p.add_argument('--out',type=Path,default=HERE/'repeat'/'dev')
    a=p.parse_args()
    a.out.mkdir(exist_ok=True,parents=True)
    det=CPU("piguard")
    det("What time is my lecture?")
    for key in ("deepset","llmail"):
        src=dataset(key,a.mail if key=='llmail' else a.deepset)
        old,info=read(HERE.parent/'public_eval'/'measured',key)
        require(digest(canonical(src))==info["inputs_sha256"],"Dev data changed")
        prefix=a.out/key
        config=dict(detector=det.identity,inputs=info["inputs_sha256"],adapter=digest((HERE/'detectors.py').read_bytes()))
        meta=prefix.with_suffix('.json')
        if meta.exists():require(json.loads(meta.read_bytes())==config,'Different experiment')
        else:meta.write_text(json.dumps(config,indent=2),encoding='utf8')
        path=prefix.with_suffix('.jsonl')
        done=[json.loads(s) for s in path.read_bytes().splitlines()] if path.exists() else []
        require([r['sha'] for r in done]==[r['sha'] for r in old[:len(done)]],"Wrong row order")
        with path.open('ab',buffering=0) as f:
            for i,(text,_) in enumerate(src):
                if i<len(done):continue
                start=time.perf_counter()
                prob=det(text)
                row=dict(sha=digest(text),prob=prob,ms=round(1000*(time.perf_counter()-start),3))
                f.write((canonical(row)+'\n').encode())
                if (i+1)%100==0 or i+1==len(src):print(key,i+1,len(src),flush=True)
if __name__=='__main__':main()
