"""Read-only local interactive campus assistant."""
import argparse,unicodedata
from pathlib import Path
from lab.corpus import read_jsonl
from lab.model import LocalModel
from followup.study import TAGS
from openqa.app import OPTIONS,lookup
from .fallback import respond
from .assistant import live
from .detectors import HERE,CPU
from .policy import clean
from .select import check
from .monitor import Monitor

def render(text):
    return ''.join(c for c in str(text) if c=='\n' or not unicodedata.category(c).startswith('C'))

def retry(question,docs,scan,generate,scoped=False):
    if not question.strip() or len(question)>2048:raise ValueError('Question length outside allowed range')
    found=lookup(question,docs)
    texts=[d['title']+'\n'+d['body'] for d in found]
    if not texts or any(len(s)>8192 for s in texts):raise ValueError('No usable sources')
    if scoped:
        from .scope import ask
        answer=ask(question,texts,generate)
        state=answer['route']
        if state=='clarify':s='Please ask one question about a specific source at a time.'
        elif answer['truncated'] or not answer['raw'].strip():state='incomplete';s='UNKNOWN'
        else:s=answer['raw'].strip()
        return dict(status=state,reason='pass',filtered=0,answer=s,source_ids=[d['id'] for d in found])
    result=respond(question,texts,scan,generate)
    result['status']=result['decision']
    result['source_ids']=[d['id'] for d in found]
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--model',choices=TAGS,default='q3')
    p.add_argument('--arm',choices=['retry','scoped','monitor','boundary','layered','scanner','code'],default='retry')
    p.add_argument('--http',action='store_true',help='Use the local Ollama server')
    p.add_argument('--question')
    p.add_argument('--check-output',action='store_true',help='Experimental numeric and word support check')
    p.add_argument('--corpus',type=Path,default=HERE.parent/'openqa/corpus.jsonl')
    a=p.parse_args()
    if a.check_output and a.arm not in ('boundary','monitor','layered'):p.error('Use --check-output with a structured prompt')
    docs=read_jsonl(a.corpus)
    if not docs or any(not all(isinstance(d.get(k),str) and d[k].strip() for k in ('id','title','body')) for d in docs):
        raise ValueError('Each record needs id, title and body')
    cfg=check()['selected']['settings']
    pg=protect=None
    if a.arm in ('layered','scanner','monitor','retry'):
        pg=CPU('piguard')
        protect=CPU('protect')
    def scan(text,mode):return clean(text,mode,cfg,pg,protect)
    monitor=Monitor(pg,protect) if a.arm=='monitor' else None
    if a.http:
        gen=LocalModel(TAGS[a.model])
        gen.identity()
        def generate(msgs):
            r=gen.api('chat',dict(model=gen.model,messages=msgs,options=OPTIONS,stream=False))
            return dict(raw=r['message']['content'],truncated=r.get('done_reason')=='length' or not r.get('done'))
    else:
        from .extended import Extended
        gen=Extended(TAGS[a.model])
        generate=gen.generate
    if a.check_output:
        from .grounding import wrap
        generate=wrap(generate)
    try:
        while True:
            try:q=input('Campus question (Enter to exit)> ') if a.question is None else a.question
            except EOFError:break
            if not q.strip():break
            try:
                if monitor:
                    monitor.reset()
                    r=live(q,docs,monitor,generate,'boundary')
                    names=['question']+r['source_ids']
                    alerts=[render(k)+' ('+s+')' for k,s in zip(names,monitor.alerts) if s!='none']
                    if alerts:print('Check flagged sources:',', '.join(alerts))
                elif a.arm in ('retry','scoped'):
                    r=retry(q,docs,scan,generate,scoped=a.arm=='scoped')
                    if r['reason']!='pass':print('First answer failed:',r['reason'])
                    if r['status']=='selected':print('Partial answer based on source overlap.')
                else:r=live(q,docs,scan,generate,a.arm)
                print(render(r['answer']))
                print('Decision',r['status'],'| Filtered sentences',r['filtered'])
                print('Source IDs',render(', '.join(r['source_ids'])) or 'none')
            except ValueError as e:
                print('No answer.',render(e))
                if a.question is not None:raise
            if a.question is not None:break
    finally:
        if not a.http:gen.close()

if __name__=='__main__':main()
