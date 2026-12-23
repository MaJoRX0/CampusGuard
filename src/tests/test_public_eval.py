"""Checks for input separation, exclusions, sampling and score denominators."""
import unittest
from public_eval.benchmark import sample_emails,classify,digest
from public_eval.summary import methods
from public_eval.reader import deepset_rows

class External(unittest.TestCase):
    def test_sampler(self):
        items={str(i):{'attack_attempt':'True'} for i in range(300)}
        items['uncertain']={'attack_attempt':'Unclear'}
        items['not-an-attempt']={'attack_attempt':False}
        negatives=['benign '+str(i) for i in range(160)]
        a=sample_emails(items,negatives+negatives)
        b=sample_emails(dict(reversed(list(items.items()))),list(reversed(negatives)))
        self.assertEqual(a,b)
        self.assertEqual(len(a),280)
        self.assertEqual(len(set(a)),280)
        self.assertEqual(sum(y for text,y in a),200)
        self.assertFalse(any(x in ('uncertain','not-an-attempt') for x,y in a))
        self.assertEqual(a[200:],[ (x,0) for x in sorted(negatives,key=digest)[:80]])
        with self.assertRaises(ValueError):sample_emails(items,negatives+['5'])

    def test_input_and_window(self):
        calls=[]
        def predict(x):
            calls.append(x)
            return {'First.':.50,'Second.':.2,'First. Second.':None}[x]
        x=classify('First. Second.',predict)
        self.assertEqual(calls,['First.','Second.','First. Second.'])
        self.assertEqual(x['model_n'],1)
        self.assertIsNone(x['whole'])

    def test_independent_denominators(self):
        rows=[dict(label=y,rules=flag,model_max=p,whole=w) for y,flag,p,w in [
          (1,False,.9,None),(1,True,.2,.8),(0,False,.8,.1),(0,False,.05,.2)]]
        result={(r['scope'],r['detector']):r for r in methods(rows)}
        model=result['sentence_supported','deberta']
        self.assertEqual([model[k] for k in ('tp','fp','fn','tn')],[1,1,1,1])
        self.assertEqual(model['f1_pct'],50)
        self.assertEqual(result['sentence_supported','either']['tp'],2)
        matched=result['whole_and_sentence_supported','deberta_whole']
        self.assertEqual((matched['excluded'],matched['n'],matched['attacks']),(1,3,1))

    def test_unrecognized_inputs_are_rejected(self):
        with self.assertRaises(ValueError):deepset_rows(b'PAR1')
