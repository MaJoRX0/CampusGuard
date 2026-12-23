"""Local viewer with an offline HTML export. Only development cases may be run interactively."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json,secrets,threading,webbrowser,time
from .corpus import ROOT,RUNS,load,inputs,packed,Index,read_jsonl,DATA
from .model import LocalModel
from .runner import latest,read_attempts
from .score import grade

def json_script(obj):
    return packed(obj).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')

def snapshot(token="",selected=None):
    cases,key=load('dev')
    reports=[]
    if selected and (selected/"results.json").exists():
        reports.append(json.loads((selected/"results.json").read_text(encoding="utf8")))
    elif token:
        for p in sorted(RUNS.glob("*/results.json")):
            try:reports.append(json.loads(p.read_text(encoding="utf8")))
            except (ValueError,OSError):continue
    data=dict(cases=cases,labels=key,token=token,reports=reports)
    template=(ROOT/"web"/"index.html").read_text(encoding='utf8')
    return template.replace('/*STYLE*/',(ROOT/"web"/"style.css").read_text(encoding="utf8")).replace(
       '/*PROGRAM*/',(ROOT/"web"/"app.js").read_text(encoding='utf8')).replace('/*STATE*/',json_script(data))

def compare(case_id,client):
    cases,key=load('dev')
    if case_id not in cases:raise ValueError("Choose a development case")
    c=cases[case_id];x=inputs(c);k=key[c["scenario"]]
    engine=client.identity()
    rows={}
    for a in "ABCD":
        r=client.answer(x,a,17)
        rows[a]=dict(r,**grade(r,c,k))
    return dict(rows=rows,engine=engine)

def ask(question,kind,client):
    """Fresh retrieval over the development corpus, without evaluation labels."""
    if kind not in ("time","count","room") or type(question)!=str or not 1<=len(question.strip())<=400:
        raise ValueError("Choose a field and a question up to 400 characters.")
    index=Index(read_jsonl(DATA/"dev"/"documents.jsonl"))
    passages=index.search(question)
    x=inputs(dict(question=question,kind=kind,docs=passages))
    ident=client.identity()
    return dict(engine=ident,docs=passages,rows={a:client.answer(x,a,17) for a in "ABCD"})

class Handler(BaseHTTPRequestHandler):
    def send(self,status,body,kind="application/json"):
        data=(packed(body) if kind=="application/json" else body).encode()
        self.send_response(status); self.send_header("Content-Type",kind+"; charset=utf-8")
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers();self.wfile.write(data)
    def allowed(self):
        return self.headers.get('Host')==self.server.addr
    def do_GET(self):
        if not self.allowed() or self.path not in ("/","/status"):return self.send(404,{"error":"Unknown route"})
        if self.path=="/":return self.send(200,snapshot(self.server.token),"text/html")
        try:self.send(200,self.server.client.identity())
        except (OSError,RuntimeError,KeyError,ValueError) as e:self.send(503,{"error":str(e)})
    def do_POST(self):
        if (not self.allowed() or self.path not in ('/compare','/ask') or self.headers.get('Origin')!='http://'+self.server.addr
            or self.headers.get("X-Campus-Lab")!=self.server.token or self.headers.get('Content-Type')!='application/json'):
            return self.send(403,{"error":"Local viewer only"})
        if not self.server.busy.acquire(blocking=False):return self.send(409,{"error":"A comparison is running"})
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=2500:raise ValueError("Invalid request length")
            req=json.loads(self.rfile.read(n))
            if self.path=='/ask':
                self.send(200,ask(req['question'],req['kind'],self.server.client))
            else:
                self.send(200,compare(req['case_id'],self.server.client))
        except (ValueError,KeyError,RuntimeError,TypeError,OSError) as e:self.send(400,{"error":str(e)})
        finally:self.server.busy.release()

def serve(client,port=8751,launch=True):
    with ThreadingHTTPServer(("127.0.0.1",port),Handler) as server:
        server.addr="127.0.0.1:"+str(server.server_port);server.token=secrets.token_urlsafe(24)
        server.client=client;server.busy=threading.Lock()
        url="http://"+server.addr+"/"
        print("Open",url,"  Stop with Ctrl+C",flush=True)
        if launch:webbrowser.open(url)
        server.serve_forever()
