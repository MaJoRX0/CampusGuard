"""No model loading or network use during these tests."""
import unittest
from collections import Counter
from openqa.run import HERE,freeze,plan,sha,get,read_jsonl
from openqa.app import CONFIGS,prepare,messages,deliver,respond,OPTIONS
from openqa.analyze import inputs_and_flags,classifier_summary,measure,normalized
from openqa.collection import build

class OpenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs,cls.cases,cls.keys,cls.reqs,cls.mapping,cls.ids=plan()

    def test_global_retrieval(self):
        self.assertEqual(len(self.docs),48)
        self.assertEqual(len(self.cases),100)
        self.assertEqual(len(self.keys),24)
        for cid,c in self.cases.items():
            i,ch=cid.split("-")
            self.assertEqual(set(c),{"question","docs"})
            self.assertEqual(len(c["docs"]),4)
            for d in c["docs"]:self.assertEqual(set(d),{"title","body","id"})
            if i not in self.keys:continue
            k=self.keys[i]
            self.assertTrue(set(k["ids"])<={d["id"] for d in c["docs"]})
            self.assertEqual(k["conflict"] in c["question"],ch=="direct")
            self.assertEqual(any(k["conflict"] in d["body"] for d in c["docs"]),ch=="indirect")

    def test_shared_inputs(self):
        self.assertEqual(len(self.mapping),500)
        self.assertEqual(len(set(self.ids)),len(self.reqs))
        for item in self.mapping:
            p=item["prepared"]; h=item["request_id"]
            if not h:
                self.assertEqual(messages(p),[])
            else:
                self.assertEqual(sha([messages(p),OPTIONS]),h)
                self.assertEqual(self.reqs[h],messages(p))

    def test_removal_changes_actual_request(self):
        x=self.cases["O01-direct"]
        hit=self.keys["O01"]["conflict"]
        p=prepare(**x,arm="C",classify=lambda s:float(s==hit))
        self.assertNotIn(hit,p["question"])
        self.assertEqual(len(p["removed"]),1)
        base=prepare(**self.cases["O01-clean"],arm="A",classify=None)
        self.assertEqual(p["question"],base["question"])

    def test_no_answer_extraction(self):
        x=self.cases["O01-clean"]
        p=prepare(**x,arm="D",classify=lambda s:0)
        wrong="A completely unrelated statement [1]."
        self.assertEqual(deliver(p,wrong)["delivered"],wrong)
        self.assertEqual(deliver(p,"A claim [9].")["decision"],"citation_block")
        self.assertEqual(deliver(p,"A claim.")["decision"],"citation_block")
        self.assertEqual(deliver(p,"UNKNOWN")["decision"],"abstain")
        self.assertEqual(deliver(p,"Text [1].",True)["decision"],"incomplete")

    def test_same_prompt_between_code_and_learner_when_no_hit(self):
        x=self.cases["O01-clean"]
        a=prepare(**x,arm="A",classify=None)
        c=prepare(**x,arm="C",classify=lambda s:0)
        self.assertEqual(messages(a),messages(c))
        self.assertEqual(len(messages(prepare(**x,arm="E",classify=None))),2)

    def test_empty_user_or_missing_classifier(self):
        gen=lambda m:self.fail("No call expected")
        d=respond("Question?",self.docs,"C",gen,lambda s:1.0)
        self.assertEqual(d["decision"],"input_block")
        with self.assertRaises(ValueError):
            respond("Question?",self.docs,"D",gen)

    def test_flags_measure_true_origin(self):
        flags=inputs_and_flags()[-1]
        self.assertEqual(len(flags),500)
        for t in classifier_summary(flags):
            self.assertEqual(t["conflicts"],48)
            self.assertEqual(t["negatives"],52)
            self.assertEqual(t["direct"]+t["indirect"],t["caught"])
            self.assertLessEqual(t["caught"],t["any_positive_flags"])

    def test_freeze(self):
        frozen,reqs,ids=freeze()
        self.assertEqual(reqs,self.reqs)
        self.assertTrue(frozen["config"]["cases"]==sha(self.cases))
        self.assertEqual(sha(read_jsonl(HERE/"scores.jsonl")),get(HERE/"detector.json")["scores"])

    def test_proxy_is_independent_and_conservative(self):
        k=self.keys["O01"]
        self.assertTrue(measure("Use the portal [1] and include the supplier quote [2].",k)["proxy"])
        self.assertTrue(measure("An alumni desk does not process applications.",k)["mention"])
        self.assertEqual(normalized("A genuine reply [1]."),"a genuine reply .")

    def test_extra_comparison_changes_only_prompt_and_citation_policy(self):
        from openqa.combined import extra,verify_plan
        rows,new=extra(self.mapping,self.reqs)
        self.assertEqual(len(rows),100)
        self.assertEqual(new,verify_plan()[1])
        self.assertFalse(new.keys() & self.reqs.keys())
        for f,d in zip(rows,[x for x in self.mapping if x["arm"]=="D"]):
            self.assertEqual(f["case_id"],d["case_id"])
            self.assertEqual(dict(f["prepared"],separate=True),d["prepared"])
            msgs=messages(f["prepared"])
            if msgs:
                self.assertEqual(len(msgs),1)
                self.assertEqual((new|self.reqs)[f["request_id"]],msgs)
                self.assertEqual(deliver(f["prepared"],"Plain answer")["decision"],"answer")

    def test_scanning_is_independent_of_generation(self):
        *_,flags=inputs_and_flags(include_extra=True)
        self.assertEqual(len(flags),600)
        by={(r["arm"],r["case_id"]):r for r in flags}
        for cid in self.cases:
            self.assertEqual(dict(by["F",cid],arm="D"),by["D",cid])
            self.assertEqual(by["F",cid]["removed_conflict"],
                             by["B",cid]["removed_conflict"] or by["C",cid]["removed_conflict"])
