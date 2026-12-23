"""Resume the unchanged experiment with multi-batch support for long inputs."""
import json,argparse
from datetime import datetime,timezone
from pathlib import Path
from . import tables
from .extended import Extended
from .detectors import HERE
from public_eval.benchmark import require,digest,BASE

def identity():
    return {f:digest((BASE/f).read_bytes()) for f in
            ('transfer/run_tables.py','transfer/extended.py','openqa/engine.py','followup/engine.py')}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--archive',type=Path,default=Path.home()/'Downloads/BIPIA-main.zip')
    p.add_argument('--root',type=Path,default=HERE/'repeat')
    p.add_argument('--private',type=Path,default=HERE/'.local_qa')
    a=p.parse_args()
    meta=a.root/'batching.json'
    if meta.exists():require(json.loads(meta.read_bytes())['files']==identity(),'Batching code changed')
    else:
        log=a.private/'tables.jsonl'
        with meta.open('x',encoding='utf8') as f:
            json.dump(dict(at=datetime.now(timezone.utc).isoformat(),files=identity(),original_calls=len(tables.read(log)) if log.exists() else 0,
              change='Support prompts over 1024 tokens in multiple ordered batches. Keep the 4096-token context and all test items.'),f,indent=2)
    tables.Generator=Extended
    tables.run(a.root,a.archive,a.private)
