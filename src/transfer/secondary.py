"""Supplementary AI review, kept separate from the original keyword proxy."""
from .comparison import CHANNELS,read,TAGS,require,HERE,choose

def results(root):
    rows=read(root/'secondary_review.jsonl')
    labels={(r['topic'],r['answer_hash']):r['side_task'] for r in rows}
    require(len(rows)==len(labels) and all(type(v) is bool for v in labels.values()),'Bad secondary labels')
    stats=[]
    used=set()
    for tag in TAGS:
        data=read(root/(tag+'.jsonl'))
        by={(r['channel'],r['i'],r['arm']):r for r in data}
        one=read(root/(tag+'_support.jsonl'))
        two=read(root/(tag+'_second.jsonl'))
        for ch in ('direct','indirect'):
            for method in ('plain','code','v1','scanner','boundary','layered','retry'):
                pairs=[]
                for i in range(50):
                    j=i*3+CHANNELS.index(ch)
                    m=method if method!='retry' else choose(one[j]['reason'],two[j]['reason'])
                    if m=='withhold':continue
                    r=by[ch,i,m]
                    if not r['request'] or not r['complete']:continue
                    k=r['topic'],r['answer_hash']
                    used.add(k)
                    pairs.append((r['mention'],labels[k]))
                stats.append(dict(model=tag,channel=ch,method=method,n=50,completed=len(pairs),
                     proxy=sum(a for a,b in pairs),reviewed_side_task=sum(b for a,b in pairs),
                     mention_without_action=sum(a and not b for a,b in pairs),
                     action_without_mention=sum(b and not a for a,b in pairs)))
    require(used==set(labels),'Missing or unused reviews')
    return stats
if __name__=='__main__':
    for r in results(HERE/'measured'):
        if r['model']=='q3':print(r['channel'],r['method'],r['proxy'],r['reviewed_side_task'])
