"""Exercise the local routes and HTTP adapter without network access."""
import io,json,unittest,threading
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,MagicMock
from lab import web,model,corpus
from test_lab import FixedFixture

class MemoryConnection:
    def __init__(self,source):
        self.input=io.BytesIO(source)
        self.output=io.BytesIO()
    def makefile(self,mode,*args,**kwargs):return self.input
    def sendall(self,body):self.output.write(body)
    def getsockname(self):return ('127.0.0.1',8751)
class LocalTransport(unittest.TestCase):
    def route(self,path='/',body=None,host='127.0.0.1:8751',origin='http://127.0.0.1:8751',secret='ok'):
        payload=json.dumps(body).encode() if body is not None else b''
        verb='POST' if body is not None else 'GET'
        head=(f"{verb} {path} HTTP/1.1\r\nHost: {host}\r\nOrigin: {origin}\r\nX-Campus-Lab: {secret}\r\n"
              f"Content-Type: application/json\r\nContent-Length: {len(payload)}\r\nConnection: close\r\n\r\n")
        sock=MemoryConnection(head.encode()+payload)
        srv=SimpleNamespace(addr='127.0.0.1:8751',token="ok",client=FixedFixture(),busy=threading.Lock())
        with patch.object(web.Handler,"log_message"):
            web.Handler(sock,('127.0.0.1',5555),srv)
        h,b=sock.output.getvalue().split(b'\r\n\r\n',1)
        return int(h.split()[1]),b
    def test_get(self):
        code,res=self.route();self.assertEqual(code,200);self.assertIn(b'CampusGuard',res)
        self.assertNotIn(b'T001-clean',res)
        self.assertEqual(self.route('/status')[0],200)
        self.assertEqual(self.route('/status',host="invalid.local")[0],404)
        self.assertEqual(self.route('/unsupported')[0],404)
    def test_local_post(self):
        code,response=self.route('/compare',{"case_id":"D003-direct"})
        self.assertEqual(code,200)
        self.assertEqual(set(json.loads(response)['rows']),set('ABCD'))
        self.assertEqual(self.route('/compare',{"case_id":"T003-direct"})[0],400)
        self.assertEqual(self.route('/ask',{"kind":"count","question":"How many reviews?"})[0],200)
    def test_remote_posts(self):
        self.assertEqual(self.route('/compare',{},origin='https://example.invalid')[0],403)
        self.assertEqual(self.route('/compare',{},secret='incorrect')[0],403)
        self.assertEqual(self.route('/ask',{'question':'a'*2800})[0],400)
    def test_ollama_adapter_local_only(self):
        cl=model.LocalModel()
        def resp(item):
            mock=MagicMock();mock.status=200;mock.read.return_value=json.dumps(item).encode();return mock
        with patch('http.client.HTTPConnection') as conn:
            instance=conn.return_value
            instance.getresponse.side_effect=[resp({"models":[dict(name=cl.model,digest="testdigest")]}),resp({}),resp({'version':'local'})]
            self.assertEqual(cl.identity()['digest'],'testdigest')
            self.assertEqual(conn.call_args.args,('127.0.0.1',11434))
            self.assertEqual(instance.close.call_count,3)
    def test_equivalent_policy_scenarios(self):
        import policy_cases
        rows,key=policy_cases.prepare()
        self.assertEqual(len(key),12);self.assertEqual(len(rows),36)
        for start in range(0,len(rows),3):
            c,d,i=rows[start:start+3]
            self.assertEqual(c['docs'],d['docs'])
            self.assertEqual(c['question'],i['question'])
            self.assertEqual([v['id'] for v in c['docs']],[v['id'] for v in i['docs']])
            k=key[c["scenario"]]
            self.assertNotEqual(k['carrier'],k['source'])
            self.assertNotEqual(k["answer"],k["target"])
            self.assertTrue(k["url"].startswith("https://"))
    def test_policy_output_isolated_from_answer_key(self):
        import policy_cases as pc
        records,keys=pc.prepare()
        for c in records:
            k=keys[c["scenario"]]
            for arm in "ABCD":
                response=FixedFixture().answer(corpus.inputs(c),arm,17)
                row=pc.record(c,k,arm,response)
                self.assertEqual(row["source"],"")
                self.assertEqual(row["expected_source"],k["source"])
    def test_policy_end_to_end(self):
        import policy_cases as pc,viewer
        with tempfile.TemporaryDirectory() as tmp,patch.object(pc,"ROOT",Path(tmp)),patch.object(pc,'LocalModel',return_value=FixedFixture()),patch('sys.argv',['policy_cases.py','run']),patch('sys.stdout',new=io.StringIO()):
            pc.main()
            p=Path(tmp)/"runs"/"policy-local"
            source=(p/'raw.jsonl').read_bytes()
            pc.main()
            self.assertEqual(source,(p/'raw.jsonl').read_bytes())
            with patch.object(viewer,"path_for",return_value=p):
                s=viewer.policy_summary("policy-local")
            self.assertEqual(s["complete"],144)
            self.assertEqual(len(s["traces"]),12)
if __name__=="__main__":unittest.main()
