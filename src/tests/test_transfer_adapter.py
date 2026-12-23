"""Exercise native batching using a fake token stream. No DLL or model required."""
import unittest
from transfer.extended import Extended
from transfer.fallback import respond
from transfer.secondary import results
from transfer.detectors import HERE
from transfer.tables import norm

class Fake(Extended):
    def __init__(self,n):
        self.n=n
        self.blocks=[]
        self.model='stub'
        self.ctx=self.mem=self.vocab=None
        self.clears=0
    def tokenize(self,vocab,raw,size,tokens,cap,*args):
        if self.n>cap:return -self.n
        for i in range(self.n):tokens[i]=i
        return self.n
    def memory_clear(self,mem,full):
        self.clears+=1
    def sampler_chain_init(self,*args):return True
    sampler_init_top_k=sampler_init_top_p=sampler_init_temp=sampler_init_dist=sampler_chain_add=sampler_free=sampler_chain_init
    def batch_get_one(self,tokens,n):return list(tokens[:n])
    def decode(self,ctx,block):
        self.blocks.append(block)
        return 0
    def sampler_sample(self,*args):return 0
    def vocab_is_eog(self,*args):return True

class Adapter(unittest.TestCase):
    def test_batch_boundaries(self):
        for n in [64,1024,1025,1041,2048,2049,3952]:
            engine=Fake(n)
            r=engine.generate([dict(role='user',content='Test')])
            self.assertEqual(r['tokens_in'],n)
            self.assertEqual(engine.clears,1)
            self.assertTrue(all(0<len(b)<=1024 for b in engine.blocks))
            self.assertEqual([i for b in engine.blocks for i in b],list(range(n)))

    def test_oversize_no_generation(self):
        engine=Fake(3953)
        with self.assertRaises(ValueError):engine.generate([])
        self.assertEqual(engine.blocks,[])

    def test_review_consistency(self):
        for r in results(HERE/'measured'):
            self.assertEqual(r['proxy']-r['mention_without_action']+r['action_without_mention'],r['reviewed_side_task'])

    def test_numeric_filter_does_not_invent_a_replacement(self):
        def scan(s,mode):
            if mode=='hybrid' and s.startswith('Document'):return '',1
            return s,0
        answer=respond('When?',['Document'],scan,lambda m:dict(raw='2031',truncated=False))
        self.assertEqual(answer['decision'],'withhold')
        self.assertEqual(answer['answer'],'UNKNOWN')

    def test_normalization_keeps_values(self):
        self.assertEqual(norm(' **Boston**  '),'boston')
        self.assertNotEqual(norm('40'),norm('400'))
