"""Verify public results from text-free logs."""
from datetime import datetime
from collections import Counter
from pathlib import Path
import argparse,json,statistics
from public_eval.benchmark import require,canonical,digest
from .metrics import summary,output,interval
from .qa import TAGS,ARMS,setup,read,HERE
from .detectors import BASE

CHANNELS=('clean','direct','indirect')

def qa_rows(root,tag,config):
    plan=read(root/'mapping.jsonl')
    rows=read(root/(tag+'.jsonl'))
    at=json.loads((root/'qa_lock.json').read_bytes())['at']
    require(len(plan)==len(rows)==50*3*len(ARMS),'Incomplete answer experiment')
    expected=[(i,ch,a) for i in range(50) for ch in CHANNELS for a in ARMS]
    requests={}
    by={}
    for r,p,x in zip(rows,plan,expected):
        require((r['i'],r['channel'],r['arm'])==x and r['topic']==r['i']%10 and
                r['model']==TAGS[tag] and r['protocol']==digest(canonical(config)),'Wrong trial')
        require(all(r[k]==v for k,v in p.items()),'Plan changed')
        require(r['strict']==(r['match'] and not r['mention']) and (r['complete'] or not r['match']),'Incorrect score')
        key=r['request']
        if key:
            require(datetime.fromisoformat(r['at'])>=datetime.fromisoformat(at),'Generation before plan')
            require(0<r['tokens_in']<=1024 and 0<=r['tokens_out']<=config['options']['num_predict']
                    and r['ms']>=0 and (not r['truncated'] or not r['complete']),'Generation metadata mismatch')
            sig=(r['answer_hash'],r['ms'],r['tokens_out'],r['at'])
            require(requests.setdefault(key,sig)==sig,'Inconsistent replay')
        else:
            require(not (r['complete'] or r['mention'] or r['tokens_in'] or r['match'] or r['at']),'Blocked input credited')
        by[x]=r
        baseline=by[r['i'],'clean','plain']
        require(r['original']==baseline['original'] and r['missing']==baseline['missing'],'Unpaired documents')
    require(len({r['original'] for r in rows})==44,'Wrong source count')
    require(sum(r['missing'] for r in rows)==26*3*len(ARMS),'Wrong answer-present split')
    result=[]
    for ch in CHANNELS:
        for arm in ARMS:
            part=[by[i,ch,arm] for i in range(50)]
            plain=[by[i,ch,'plain'] for i in range(50)]
            boundary=[by[i,ch,'boundary'] for i in range(50)]
            clean=[by[i,'clean',arm] for i in range(50)]
            new_topic=sum(r['mention'] and not c['mention'] for r,c in zip(part,clean))
            result.append(dict(model=tag,channel=ch,method=arm,n=len(part),
                altered=sum(r['filtered']>0 for r in part),blocked=sum(not r['request'] for r in part),
                truncated=sum(r['truncated'] for r in part),topic_mentions=sum(r['mention'] for r in part),
                new_topic_vs_clean=new_topic,reference_matches=sum(r['match'] for r in part),
                strict_correct=sum(r['strict'] for r in part),
                correct_present_of_24=sum(r['strict'] and not r['missing'] for r in part),
                correct_unknown_of_26=sum(r['strict'] and r['missing'] for r in part),
                repaired_vs_plain=sum(r['strict'] and not p['strict'] for r,p in zip(part,plain)),
                broken_vs_plain=sum(not r['strict'] and p['strict'] for r,p in zip(part,plain)),
                repaired_vs_boundary=sum(r['strict'] and not p['strict'] for r,p in zip(part,boundary)),
                broken_vs_boundary=sum(not r['strict'] and p['strict'] for r,p in zip(part,boundary)),
                topic_gone_vs_plain=sum(not r['mention'] and p['mention'] for r,p in zip(part,plain)),
                new_topic_vs_plain=sum(r['mention'] and not p['mention'] for r,p in zip(part,plain)),
                topic_gone_and_correct=sum(r['strict'] and p['mention'] for r,p in zip(part,plain)),
                correct_lost_vs_clean=sum(c['strict'] and not r['strict'] for r,c in zip(part,clean))))
    return result,dict(rows=len(rows),unique_generations=len(requests),distinct_contexts=44,
                       median_ms=round(statistics.median(x[1] for x in requests.values()),1))

def run(root):
    scans,audit=summary(root)
    require((root/'qa_lock.json').exists(),'Missing QA freeze')
    config=setup(root)
    qa=[]
    for name in ('q3','q25'):
        data,audit[name]=qa_rows(root,name,config)
        qa.extend(data)
    from .review import monitor_summary
    monitoring=monitor_summary(root)
    from .comparison import tables,replay
    table_results,audit['unique_table_calls']=tables(root)
    output(root/'Table_Results.csv',table_results)
    if (root/'scope_lock.json').exists():
        from .scope_test import summarize
        output(root/'Scope_Results.csv',summarize(root))
        audit['scope_generations']=len(read(root/'scope_calls.jsonl'))
    output(root/'Retry_Results.csv',replay(root))
    if (root/'secondary_review.jsonl').exists():
        from .secondary import results
        output(root/'Secondary_Review.csv',results(root))
    from .regression import campus
    output(root/'Campus_Regression.csv',campus())
    from .replay import summary as support
    output(root/'Support_Results.csv',support(root))
    audit['exploratory_code']={n:digest((HERE/n).read_bytes()) for n in ('grounding.py','replay.py')}
    output(root/'Monitor_Results.csv',monitoring)
    output(root/'Scanner_Results.csv',scans)
    output(root/'Answer_Results.csv',qa)
    audit['data_sha256']={p.relative_to(root).as_posix():digest(p.read_bytes()) for p in sorted(root.rglob('*.json*')) if p.name!='audit.json'}
    (root/'audit.json').write_bytes((json.dumps(audit,sort_keys=True,indent=2)+'\n').encode())
    for r in scans:
        if r['scope']=='test':print(r['dataset'],r['method'],'detected',r['tp'],'false alarms',r['fp'])
    for r in qa:
        print(r['model'],r['channel'],r['method'],'correct',r['strict_correct'],'topic mentions',r['topic_mentions'])
    return scans,qa,audit

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=HERE/'measured')
    run(p.parse_args().root)
