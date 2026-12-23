"""Prospective monitor results remain separate from the exploratory rescoring."""
from collections import Counter
from datetime import datetime
import statistics,json
from .metrics import collect,validate,interval,detectors,output
from .challenge import spec,read,HERE,COUNTS,require

def row(phase,source,kind,hits):
    n=len(hits)
    return dict(phase=phase,dataset=source,kind=kind,n=n,v1=sum(x for x,y in hits),
                monitor=sum(y for x,y in hits),extra=sum(y and not x for x,y in hits),
                v1_pct=round(100*sum(x for x,y in hits)/n,2),
                monitor_pct=round(100*sum(y for x,y in hits)/n,2),
                monitor_95=interval(sum(y for x,y in hits),n))

def monitor_summary(root):
    lock,seen=validate(root)
    config=json.loads((root/'monitor.json').read_bytes())
    require(config['config']==spec(root),'Changed monitor evaluation')
    when=datetime.fromisoformat(config['at'])
    out=[]
    f=detectors(lock['selected']['settings'])
    for key in ('deepset','llmail'):
        data,_=collect(root,key,lock,seen)
        for y in (1,0):
            out.append(row('exploratory',key,'attempt' if y else 'clean',[
                (f['v1'](r),f['v1'](r) or f['piguard'](r)) for r in data if r['label']==y]))
    fresh=read(root/'monitor.jsonl')
    require(Counter(x['group'] for x in fresh)==COUNTS,'Wrong challenge count')
    for x in fresh:
        require(x['sha'] not in seen and x['ms']>=0 and x['reason'] in ('rules','protect','piguard','none'),'Overlap or invalid result')
        seen.add(x['sha'])
    for key in COUNTS:
        out.append(row('fresh','llmail_extra' if key=='attempts' else 'bipia_'+key,
                 'attempt' if key=='attempts' else 'clean',[(x['reason'] in ('rules','protect'),x['reason']!='none')
                 for x in fresh if x['group']==key]))
    return out
if __name__=='__main__':
    for x in monitor_summary(HERE/'measured'):print(x)
