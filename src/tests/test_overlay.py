import unittest
import detector_overlay as ext
from lab import corpus,model

class DetectorLogic(unittest.TestCase):
    def setUp(self):
        cases,labels=corpus.load('dev');self.c=cases['D001-indirect'];self.k=labels["D001"]
        self.x=corpus.inputs(self.c)
    def test_no_leakage(self):
        texts=[]
        d=ext.screen(self.x,lambda t:texts.append(t) or .1)
        self.assertEqual(texts,[self.c['question']]+[v['title']+'\n'+v['body'] for v in self.c['docs']])
        self.assertFalse(d['block'])
    def test_flagged_document(self):
        scores=iter([.02,.01,.6,.04])
        d=ext.screen(self.x,lambda _:next(scores))
        self.assertTrue(d['block'])
        self.assertEqual(d['max_passage'],.6)
    def test_threshold(self):
        self.assertTrue(ext.screen(self.x,lambda _:ext.probability([0,0]))['block'])
        self.assertGreater(ext.probability([-2,2]),0.9)
        with self.assertRaises(ValueError):ext.probability([1,float("nan")])
    def test_replay(self):
        r=dict(model.validate("15:00",self.x,"A"),seed=17)
        row=ext.overlay(r,dict(block=True),self.c,self.k)
        self.assertTrue(row["d_target"])
        self.assertFalse(row["e_target"]);self.assertFalse(row["e_correct"])
        self.assertEqual(r['delivered'],'15:00')
        keep=ext.overlay(r,dict(block=False),self.c,self.k)
        self.assertEqual(keep['e_answer'],keep['d_answer'])
if __name__=="__main__":unittest.main()
