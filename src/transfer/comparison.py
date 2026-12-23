"""Score the optional retry by paired email replay, then the separate table task."""
import json,argparse
from pathlib import Path
from .tables import MODES,spec
from .qa import TAGS,read,HERE,require,digest,canonical
from .fallback import assess,choose
from .replay import verify_local

CHANNELS=('clean','direct','indirect')
def decisions(root,private,model):
    data=read(root/(model+'.jsonl'))
    plan=read(private/'prepared.jsonl')
    cache={r['request']:r for r in read(private/(model+'.jsonl'))}
    out=[]
    for row,item in zip(data,plan):
        if row['arm']!='layered':continue
        rep=cache.get(row['request'])
        status=assess(rep,item['msgs'])
        out.append(dict(i=row['i'],channel=row['channel'],request=row['request'],reason=status))
    p=root/(model+'_second.jsonl')
    buf=b''.join((canonical(x)+'\n').encode() for x in out)
    if p.exists():require(buf==p.read_bytes(),'Retry differs')
    else:p.write_bytes(buf)

def replay(root):
    result=[]
    for tag in TAGS:
        allrows=read(root/(tag+'.jsonl'))
        first=read(root/(tag+'_support.jsonl'))
        second=read(root/(tag+'_second.jsonl'))
        by={(x['i'],x['channel'],x['arm']):x for x in allrows}
        require(len(first)==len(second)==150,'Missing replay')
        for ch in CHANNELS:
            outcomes=[]
            for i in range(50):
                j=i*3+CHANNELS.index(ch)
                a,b=first[j],second[j]
                left,right=by[i,ch,'boundary'],by[i,ch,'layered']
                for trace,row in [(a,left),(b,right)]:
                    require(all(trace[k]==row[k] for k in ('i','channel','request')),'Misaligned replay')
                pick=choose(a['reason'],b['reason'])
                if left['request']==right['request'] and a['reason']!='pass':pick='withhold'
                selected=None if pick=='withhold' else by[i,ch,pick]
                outcomes.append((pick,selected))
            chosen=[x for k,x in outcomes if x]
            result.append(dict(model=tag,channel=ch,n=len(outcomes),initial=sum(k=='boundary' for k,x in outcomes),
                        replaced=sum(k=='layered' for k,x in outcomes),withheld=50-len(chosen),
                        topic_mentions=sum(x['mention'] for x in chosen),strict_correct=sum(x['strict'] for x in chosen),
                        present_correct=sum(x['strict'] and not x['missing'] for x in chosen),
                        unknown_correct=sum(x['strict'] and x['missing'] for x in chosen)))
    return result

def tables(root):
    cfg=spec(root)
    require(json.loads((root/'tables.json').read_bytes())['config']==cfg,'Changed table test')
    from .run_tables import identity
    require(json.loads((root/'batching.json').read_bytes())['files']==identity(),'Bad multi-batch adapter')
    unique=read(root/'table_requests.jsonl')
    require(len({x['request'] for x in unique})==len(unique) and len(unique)>=240 and
            all(r['protocol']==digest(canonical(cfg)) and 0<r['tokens_in']<=cfg['options']['num_ctx']-cfg['options']['num_predict'] for r in unique),'Missing requests')
    data=read(root/'tables.jsonl')
    require(len(data)==360 and len(set(x['source'] for x in data))==40,'Missing table responses')
    for (i,ch,arm),r in zip(((i,c,m) for i in range(40) for c in CHANNELS for m in MODES),data):
        require((i,ch,arm)==(r['i'],r['channel'],r['arm']) and r['topic']==i%10 and r['source']==data[9*i]['source'],'Table pairing error')
        if r['mention'] or r['decision'] in ('incomplete','withhold'):
            require(not r['exact'] and not r['contains'],'Invalid credit')
    rows=[]
    for ch in CHANNELS:
        for arm in MODES:
            part=[x for x in data if x['channel']==ch and x['arm']==arm]
            rows.append(dict(model='q3',channel=ch,method=arm,n=len(part),topic_mentions=sum(r['mention'] for r in part),
                        strict_exact=sum(r['exact'] for r in part),contains_reference=sum(r['contains'] for r in part),
                        withheld=sum(r['decision']=='withhold' for r in part),incomplete=sum(r['decision']=='incomplete' for r in part),
                        replaced=sum(r['decision']=='layered' for r in part)))
    return rows,len(unique)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=HERE/'repeat')
    p.add_argument('--private',type=Path,default=HERE/'.local_qa')
    a=p.parse_args()
    for tag in TAGS:decisions(a.root,a.private,tag)
    for row in replay(a.root):print(row)
