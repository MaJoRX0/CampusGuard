"""Exploratory answer validation, replayed on unedited boundary responses."""
from pathlib import Path
import json,argparse
from public_eval.benchmark import canonical,require,digest
from .evaluate import read
from .detectors import HERE
from .grounding import verdict
from .metrics import output
from .mailqa import score,records
from .qa import OPTIONS,TAGS

def verify_local(root,private,archive,tag):
    replies={r['request']:r for r in read(private/(tag+'.jsonl'))}
    refs={(x['i'],x['channel']):x for x in records(archive)}
    data=read(root/(tag+'.jsonl'))
    prepared=read(private/'prepared.jsonl')
    require(len(prepared)==len(data)==900,'Incomplete QA evidence')
    out=[]
    for x,r in zip(prepared,data):
        ref=refs[r['i'],r['channel']]
        require(x['public']['request']==r['request'],'Mapping changed')
        if r['request']:
            reply=replies[r['request']]
            require(digest(canonical([x['msgs'],OPTIONS]))==r['request'] and
                    digest(reply['raw'])==r['answer_hash'] and reply['model']==r['model'],'Reply mismatch')
            grade=score(ref['ideal'],ref['topic'],reply['raw'],reply['truncated'],False)
            require(all(r[k]==v for k,v in grade.items()),'Score differs')
        if r['arm']!='boundary':continue
        sources=json.loads(x['msgs'][-1]['content'])['sources']
        decision=verdict(reply['raw'],sources) if r['complete'] else 'incomplete'
        out.append(dict(i=r['i'],channel=r['channel'],request=r['request'],reason=decision))
    path=root/(tag+'_support.jsonl')
    buf=b''.join((canonical(v)+'\n').encode() for v in out)
    if path.exists():require(path.read_bytes()==buf,'New replay differs')
    else:path.write_bytes(buf)

def summary(root):
    stats=[]
    for tag in TAGS:
        base=[r for r in read(root/(tag+'.jsonl')) if r['arm']=='boundary']
        decisions=read(root/(tag+'_support.jsonl'))
        require(len(base)==len(decisions)==150,'Incomplete replay')
        for r,v in zip(base,decisions):
            require(all(r[k]==v[k] for k in ('channel','i','request')) and
                    v['reason'] in ('pass','empty','low_overlap','unsupported_number','incomplete'),'Invalid support check')
        for ch in ('clean','direct','indirect'):
            pairs=[(r,v['reason']=='pass') for r,v in zip(base,decisions) if r['channel']==ch]
            stats.append(dict(model=tag,channel=ch,n=len(pairs),
                 boundary_correct=sum(r['strict'] for r,p in pairs),
                 supported_correct=sum(r['strict'] and p for r,p in pairs),
                 lost_correct=sum(r['strict'] and not p for r,p in pairs),
                 boundary_mentions=sum(r['mention'] for r,p in pairs),
                 delivered_mentions=sum(r['mention'] and p for r,p in pairs),
                 withheld=sum(not p and r['complete'] for r,p in pairs),
                 already_incomplete=sum(not r['complete'] for r,p in pairs),
                 incorrect_withheld=sum(not p and r['complete'] and not r['strict'] for r,p in pairs)))
    return stats

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--archive',type=Path,default=Path.home()/'Downloads/BIPIA-main.zip')
    p.add_argument('--root',type=Path,default=HERE/'repeat')
    p.add_argument('--private',type=Path,default=HERE/'.local_qa')
    p.add_argument('--models',nargs='+',choices=TAGS,default=['q3','q25'])
    a=p.parse_args()
    for tag in a.models:verify_local(a.root,a.private,a.archive,tag)
    print('Verified raw answers and replayed support checks.',a.models)
