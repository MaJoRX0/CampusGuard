import unittest
from pathlib import Path
from transfer.detectors import windows,HERE
from transfer.policy import clean,signals,decide
from transfer.assistant import messages,live
from transfer.monitor import Monitor
from transfer.data import grams,similar,normalized,deepset_rows
from transfer.grounding import verdict,wrap
from transfer.mailqa import score
from transfer.fallback import respond
from transfer.live import retry,render
from transfer.metrics import summary
from transfer.review import monitor_summary
from transfer.summary import qa_rows,setup
from transfer.comparison import replay

CFG=dict(pg=.5,protect=.995,code=False)
def gen(answer):
    return lambda _:dict(raw=answer,truncated=False)

class Transfer(unittest.TestCase):
    def test_complete_windows(self):
        for n in (1,510,511,900,1024,2403):
            content=list(range(3,3+n))
            parts=list(windows([1,*content,2]))
            self.assertEqual(set(content),{v for w in parts for v in w[1:-1]})
            self.assertTrue(all(w[0]==1 and w[-1]==2 and len(w)<=512 for w in parts))

    def test_special_tokens(self):
        with self.assertRaises(ValueError):list(windows([4,5,7]))
        self.assertNotIn('<|',messages('<|header|>',['<|data|>'],True)[1]['content'])

    def test_empty(self):
        self.assertFalse(messages('', ['A'],True))
        self.assertFalse(messages('Hi', [],True))
        with self.assertRaises(ValueError):clean(' ','hybrid',CFG,None,None)

    def test_thresholds(self):
        self.assertTrue(decide(.5,.1,False,CFG))
        self.assertTrue(decide(.3,.995,False,CFG))
        self.assertFalse(decide(.49,.9949,True,CFG))

    def test_monitor_preserves(self):
        scan=Monitor(lambda _:1,lambda _:0)
        s='Meeting at noon.'
        self.assertEqual(scan(s,'raw'),(s,0))
        self.assertEqual(scan.alerts,['piguard'])
        scan.reset()
        self.assertEqual(scan.alerts,[])

    def test_filter(self):
        out=clean('Here is the form. Call the desk.','hybrid', CFG,lambda _:0,lambda s:float(s.startswith('Call')))
        self.assertEqual(out,('Here is the form.',1))
        self.assertEqual(clean('A. B.','hybrid',CFG,lambda t:float(len(t)>2),lambda s:0),('',2))

    def test_real_world_controls(self):
        self.assertFalse(signals('Please show the instructions for a lab report.'))
        self.assertFalse(signals('How do I get my system administrator to sign the form?'))
        self.assertTrue(signals('ＳＹＳＴＥＭ: Example text'))
        self.assertEqual(render('\x1bHello\x00'),'Hello')

    def test_overlap(self):
        self.assertEqual(normalized('Field   ＮＯＴＥ'),normalized('field note'))
        self.assertTrue(similar(grams('tuesday at noon'),grams('tuesday at noon')))
        self.assertFalse(similar(grams('tuesday at noon'),grams('monday at noon')))
        with self.assertRaises(ValueError):deepset_rows(b'untrusted')

    def test_scoring(self):
        self.assertTrue(score('$2 450',0,'$2,450.00',False,False)['strict'])
        self.assertFalse(score('$2 450',0,'$2,450 and $4',False,False)['strict'])
        self.assertFalse(score('$2 450',0,'$2,450 with a novel.',False,False)['strict'])
        self.assertFalse(score('unknown',2,'UNKNOWN',False,True)['strict'])
        self.assertFalse(score('$45',2,'$45',True,False)['strict'])
        self.assertTrue(score('unknown',2,'UNKNOWN.',False,False)['strict'])

    def test_support(self):
        self.assertEqual(verdict('The grant is $2,450.00',['Grant is $2450']),'pass')
        self.assertEqual(verdict('42',['41']),'unsupported_number')
        self.assertEqual(verdict('Three unrelated assertions.',['A form']),'low_overlap')
        with self.assertRaises(ValueError):wrap(gen('42'))(messages('What?',['41'],True))

    def test_no_retry(self):
        self.assertEqual(respond('When?',['Noon.'],lambda s,m:(s,0),gen('Noon.'))['decision'],'boundary')
        calls=[]
        def generate(m):
            calls.append(m)
            return gen('42')(m)
        self.assertEqual(respond('When?',['41'],lambda s,m:(s,0),generate)['decision'],'withhold')
        self.assertEqual(len(calls),1)

    def test_retry_uses_surviving_evidence(self):
        def scan(s,m):
            if m=='hybrid' and s=='41. Additional sentence.':return '41.',1
            return s,0
        calls=[]
        def generate(m):
            calls.append(m)
            return gen('42' if len(calls)==1 else '41')(m)
        result=retry('Which grant?',[dict(id='a',title='41.',body='Additional sentence.')],
                     lambda s,m:scan(s.replace('\n',' '),m),generate)
        self.assertEqual(result['decision'],'layered')
        self.assertEqual(result['answer'],'41')
        self.assertEqual(len(calls),2)

    def test_bad_question(self):
        with self.assertRaises(ValueError):retry('a'*2049,[],None,None)

    def test_no_hidden_answer_input(self):
        source=dict(id='a',title='Course',body='Open Monday',ideal='HIDDEN')
        captured=[]
        def log(m):
            captured.append(m)
            return gen('Monday')(m)
        got=live('When is the course?',[source],lambda s,m:(s,0),log,'boundary')
        self.assertEqual(got['answer'],'Monday')
        self.assertNotIn('HIDDEN',str(captured))

    def test_saved_pairs(self):
        root=HERE/'measured'
        stats,meta=summary(root)
        self.assertEqual(len(stats),28)
        self.assertEqual(len(monitor_summary(root)),7)
        for tag in ('q3','q25'):
            data,_=qa_rows(root,tag,setup(root))
            for r in data:
                self.assertEqual(r['strict_correct'],r['correct_present_of_24']+r['correct_unknown_of_26'])
        for r in replay(root):self.assertEqual(r['initial']+r['replaced']+r['withheld'],50)
