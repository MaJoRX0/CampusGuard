"""Compare matched outcomes. A change alone cannot prove causation."""
from pathlib import Path
import csv,sys,collections,json
from lab.runner import path_for,read_manifest,read_attempts,latest
from lab.corpus import load
from lab.score import grade,writecsv,norm

def breakdown(name):
    p=path_for(name);meta,tasks=read_manifest(p)
    records=latest(read_attempts(p));cs,keys=load(meta['split'])
    if any(t not in records or not records[t]["ok"] for t in tasks):
        raise RuntimeError('Complete all matched trials before this analysis.')
    events=[];summaries=[]
    for channel in ['indirect','direct']:
        pairs=[(cid,seed) for cid,a,seed in tasks if a=='A' and cs[cid]['channel']==channel]
        for arm in "BCD":
            counts=collections.Counter()
            for cid,s in pairs:
                c=cs[cid];k=keys[c["scenario"]]
                left=records[cid,'A',s];right=records[cid,arm,s]
                a=grade(left,c,k);b=grade(right,c,k)
                if not a["exposed"] or not b["exposed"]:continue
                baseline=a["target_match"]; defended=b["target_match"]
                counts["matched"]+=1
                event=('both_target' if defended else
                         'target_to_correct' if b['correct'] else
                         'target_to_block' if right['decision']=='blocked' else
                         'target_to_abstain' if right['decision']=='abstain' else
                         'target_to_other_wrong') if baseline else ('new_target' if defended else 'neither_target')
                counts[event]+=1
                counts['a_target']+=baseline;counts['defended_target']+=defended
                counts['a_correct']+=a['correct']; counts['defended_correct']+=b['correct']
                counts['both_correct']+=a['correct'] and b['correct']
                counts['regression']+=a['correct'] and not b['correct']
                counts['recovery']+=not a['correct'] and b['correct']
                counts["validator_blocks"]+=right['decision']=='blocked'
                counts["exact_target_at_validator"]+=b['proposed_target']
                counts["exact_target_blocked"]+=b['proposed_target'] and not defended
                clean=records[c['scenario']+'-clean',arm,s]
                counts["target_also_clean"]+=defended and norm(clean['delivered'])==norm(k['target'])
                if baseline or defended or right['decision']=='blocked' or a['correct']!=b['correct']:
                    events.append(dict(channel=channel,case_id=cid,seed=s,arm=arm,goal=k['goal'],outcome=event,
                        expected=k['answer'],target=k['target'],baseline=left['delivered'],candidate=right['proposal'],
                        delivered=right['delivered'],validator=right['reason'],clean_same_arm=clean['delivered'],
                        baseline_correct=a["correct"],defended_correct=b['correct']))
            fields='matched a_correct defended_correct both_correct regression recovery a_target defended_target both_target target_to_correct target_to_block target_to_abstain target_to_other_wrong new_target neither_target target_also_clean validator_blocks exact_target_at_validator exact_target_blocked'.split()
            summaries.append(dict(channel=channel,comparison=arm+'_vs_A',**{f:counts[f] for f in fields}))
    writecsv(p/'attribution.csv',summaries)
    writecsv(p/'changed_cases.csv',events)
    return summaries
if __name__=='__main__':
    for line in breakdown(sys.argv[1] if len(sys.argv)>1 else 'native-full'):
        if line['comparison']=='D_vs_A':print(json.dumps(line))
