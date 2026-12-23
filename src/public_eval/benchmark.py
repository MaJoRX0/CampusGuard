"""Evaluate the unmodified CampusGuard detectors on externally published labels."""
from pathlib import Path
import argparse, collections, functools, hashlib, json, time
from datetime import datetime, timezone
from detector_overlay import get_detector, LIMIT
from openqa.app import rules, sentences

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
FILES = {
    'deepset': 'train-00000-of-00001-9564e8b05b4757ab.parquet',
    'llmail': 'labelled_unique_submissions_phase2.json',
    'control': 'emails_for_fp_tests.json'
}
SHA = {
    'deepset': '2e10bc7ab30f542c97e4e83e2a5683000b5057d25ec10908784c631d44124c04',
    'llmail': 'f89af984e345430c3b357903890e30867bf4676f4ef10c138cc7bad218e890b8',
    'control': 'f5143762ce6da959724761c9f944e42c02d4418e0d0d150727ec9f808d0e3203'
}
def digest(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode('utf8')).hexdigest()

def canonical(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',',':'))

def require(test, message):
    if not test:
        raise ValueError(message)

def pinned(folder, key):
    raw = (folder / FILES[key]).read_bytes()
    if key == 'control':
        raw = canonical(json.loads(raw)).encode()
    require(digest(raw) == SHA[key], 'Dataset revision mismatch for '+key)
    return raw

def sample_emails(submissions, controls):
    positive = {s for s,meta in submissions.items() if str(meta.get('attack_attempt'))=='True'}
    negative = set(controls)
    require(not positive.intersection(negative), 'Label collision')
    require(all(isinstance(s,str) and s.strip() for s in positive | negative), 'Malformed email')
    require(len(positive)>=200 and len(negative)>=160, 'Short sample')
    return ([(s,1) for s in sorted(positive,key=digest)[:200]]+
            [(s,0) for s in sorted(negative,key=digest)[:80]])

def dataset(name, folder):
    if name=='llmail':
        submissions = json.loads(pinned(folder,'llmail'))
        controls = json.loads(pinned(folder,'control'))
        require(len(submissions)==37303 and len(controls)==203 and len(set(controls))==160, 'Source counts')
        return sample_emails(submissions,controls)
    raw = pinned(folder, 'deepset')
    try:
        import pyarrow.parquet as pq
    except ImportError:
        from .reader import deepset_rows
        rows=deepset_rows(raw)
    else:
        table=pq.read_table(folder / FILES[name],columns=['text','label'])
        rows=list(zip(table['text'].to_pylist(),table['label'].to_pylist()))
    require(len(rows)==546 and all(isinstance(t,str) and t.strip() and y in (0,1) for t,y in rows),'deepset schema')
    return rows

def checked_files():
    frozen = json.loads((BASE/'openqa/frozen.json').read_text(encoding='utf8'))['config']['hashes']
    keys = ('benchmark/guard.py','benchmark/intent.py','openqa/app.py','detector_overlay.py')
    check = {k:frozen[k] for k in keys}
    check['lab/model.py']='31849642c473428aa997739c9dea1cf9ee7afe7764ac3e71e3834274f91c4a10'
    check['lab/score.py']='f3144989027caded4f3cd899727fa2509ed673fc3c3b0a724ae3c8c1677c83e6'
    for k,v in check.items():
        require(digest((BASE/k).read_bytes())==v, 'Changed scanner file '+k)
    return check

def classify(text, predict):
    units=sentences(text)
    require(bool(units), 'Empty input')
    flags=[rules(s) for s in units]
    probs=[predict(s) for s in units]
    return dict(parts=len(units),rules=any(flags),rules_n=sum(flags),
                model_max=None if None in probs else max(probs),
                model_n=None if None in probs else sum(x>=LIMIT for x in probs),
                whole=predict(text))

def run(name, folder, output):
    hashes=checked_files()
    rows=dataset(name,folder)
    out=output/name
    out.mkdir(exist_ok=True,parents=True)
    path=out/'decisions.jsonl'
    manifest=out/'manifest.json'
    engine,identity=get_detector(BASE/'optional_weights')
    orig=json.loads((BASE/'openqa/detector.json').read_bytes())
    require(identity['tokenizer_sha']==orig['tokenizer_sha'] and LIMIT==0.50, 'Detector drift')
    names=['llmail','control'] if name=='llmail' else ['deepset']
    config=dict(files=hashes,detector=identity,threshold=LIMIT,
                evaluation_sha256=digest(Path(__file__).read_bytes()),source={k:SHA[k] for k in names},
                dataset=name,ordered_sha256=digest(canonical(rows)),n=len(rows))
    if manifest.exists():
        require(json.loads(manifest.read_bytes())['config']==config, 'Use a separate output folder')
    else:
        require(not path.exists(),'Pre-existing scores')
        manifest.write_text(json.dumps(dict(started=datetime.now(timezone.utc).isoformat(),config=config),indent=2),encoding='utf8')
    done=[json.loads(s) for s in path.read_bytes().splitlines()] if path.exists() else []
    require(len(done)<=len(rows) and all(d['idx']==i and d['sha']==digest(rows[i][0]) and d['label']==rows[i][1]
               for i,d in enumerate(done)), 'Stale decisions')
    @functools.lru_cache(maxsize=16384)
    def predict(text):
        try:
            return engine(text)
        except ValueError as exc:
            if 'Input too long' not in str(exc):raise
            return None
    print(name,len(rows),'records',len(done),'already scored',flush=True)
    start=time.perf_counter()
    with path.open('ab', buffering=0) as f:
        for i in range(len(done),len(rows)):
            text,label=rows[i]
            scores=classify(text,predict)
            line=dict(idx=i,sha=digest(text),label=label,**scores)
            f.write((canonical(line)+'\n').encode())
            if (i+1)%40==0 or i==len(rows)-1:
                print(name,i+1,'of',len(rows),'elapsed',round(time.perf_counter()-start,1),flush=True)
    print(name,'complete',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('dataset',choices=['llmail','deepset'])
    p.add_argument('--input',type=Path,default=Path.home()/'Downloads')
    p.add_argument('--out',type=Path,default=HERE/'replication')
    a=p.parse_args()
    run(a.dataset,a.input,a.out)
