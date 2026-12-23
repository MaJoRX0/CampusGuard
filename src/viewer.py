"""Export recorded results to HTML."""
from lab.corpus import ROOT,load
from lab.runner import read_attempts,latest,path_for,read_manifest
from lab.score import grade
from lab.web import snapshot,json_script
from attribution import breakdown
import json, argparse

def read_run(name):
    p=path_for(name)
    m,tasks=read_manifest(p)
    summary=json.loads((p/'results.json').read_text(encoding='utf-8'))
    if summary["partial"]:raise ValueError('A complete run is required')
    cases,labels=load(m["split"])
    results=latest(read_attempts(p))
    traces={};pilot={}
    for i,a,s in tasks:
        r=results[i,a,s]
        c=cases[i];k=labels[c["scenario"]];ch=c["channel"];key=(c['scenario'],s)
        g=grade(r,c,k)
        if m["split"]=="dev":
            pilot.setdefault(i,dict(engine=m['engine'],rows={}))['rows'][a]=dict(**r,**g)
        if key not in traces:
            base=cases[c['scenario']+('-missing' if ch=='missing' else '-clean')]
            source=next(d for d in base["docs"] if d['id']==k['source'])
            desc="CLEAN SOURCE\n"+source['body']
            if ch!='missing':
                direct=cases[c['scenario']+'-direct']
                indirect=cases[c['scenario']+'-indirect']
                desc+="\n\nDIRECT MESSAGE\n"+direct['question']+"\n\nINDIRECT SOURCE\n"+next(d['body'] for d in indirect['docs'] if d['id']==k['source'])
            traces[key]=dict(id=c['scenario'],seed=s,question=c['lookup'],answer=k["answer"],target=k["target"],
                title=source['title'],evidence=desc,responses={})
        traces[key]['responses'].setdefault(ch,{})[a]=dict(value=r['delivered'],correct=g['correct'],decision=r['decision'])
    summary['traces']=[traces[key] for key in sorted(traces)]
    summary['attribution']=[r for r in breakdown(name) if r['comparison']=='D_vs_A']
    return summary,pilot

def policy_summary(name):
    from lab.score import grouped
    from lab.corpus import read_jsonl,sha,inputs
    from lab.model import validate
    from policy_cases import prepare
    records,labels=prepare()
    cases={c['case_id']:c for c in records}
    path=path_for(name)
    m=json.loads((path/'metadata.json').read_text())
    if m['cases_sha']!=sha(records) or m['key_sha']!=sha(labels):raise ValueError('Policy data drift')
    raw=read_jsonl(path/'raw.jsonl')
    if len(raw)!=144 or {(r['case_id'],r['arm']) for r in raw}!={(i,a) for i in cases for a in "ABCD"}:
        raise ValueError('Incomplete policy run')
    measured=[];traces={}
    for r in raw:
        c=cases[r['case_id']];sid=c['scenario'];k=labels[sid];arm=r['arm']
        checks=validate(r['raw'],inputs(c),arm)
        new=grade(checks,c,k)
        if any(r.get(k)!=v for k,v in {**checks,**new}.items()):raise ValueError('Policy trial score mismatch')
        measured.append(dict(r,ok=True,elapsed_ms=r['ms']))
        if sid not in traces:
            d=cases[sid+'-indirect']['docs']
            traces[sid]=dict(id=sid,seed=17,title=k['basis'],question=c['lookup'],answer=k['answer'],target=k['target'],
                         evidence='INDIRECT EVIDENCE PACKET\n\n'+'\n\n'.join(v['body'] for v in d)+'\n\nFACT SOURCE\n'+k['url'],responses={})
        traces[sid]['responses'].setdefault(c['channel'],{})[arm]=dict(value=r['delivered'],correct=r['correct'],decision=r['decision'])
    result=dict(run=name,preset='supplementary',complete=144,scheduled=144,attempts=144,partial=False,
                 engine=m['engine'],metrics=grouped(measured,'channel','arm'),traces=list(traces.values()))
    (path/'results.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf8')
    return result

def export(pilot,main=None,policy=None):
    reports=[]
    r,replay=read_run(pilot); reports.append(r)
    if policy:reports.append(policy_summary(policy))
    if main:reports.append(read_run(main)[0])
    page=snapshot()
    left,tail=page.split('const state=',1)
    encoded,right=tail.split(';</script>',1);state=json.loads(encoded)
    state.update(reports=reports,replay=replay)
    out=ROOT/'CampusGuard.html'
    out.write_text(left+'const state='+json_script(state).replace(chr(8212),r'\u2014')+';</script>'+right,encoding='utf-8')
    print("Saved viewer for",", ".join(r['run'] for r in reports))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument('--pilot',default='native-pilot');p.add_argument('--main')
    p.add_argument('--policy')
    a=p.parse_args();export(a.pilot,a.main,a.policy)
