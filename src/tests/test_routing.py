"""Offline tests for source membership and retry behavior."""
import unittest
from collections import Counter
from followup import study
from routing import experiment, policy
from routing.analyze import decision


def reply(value, decision="answer"):
    return dict(delivered=value, decision=decision, proposal=value)


class RetryPolicyTests(unittest.TestCase):
    def test_no_retry_on_supported_value(self):
        calls=[]
        def attempt(stage):
            calls.append(stage)
            return reply("7")
        out=policy.route("count","One booking covers 7 days. Another covers 10 days.", attempt)
        self.assertEqual((out["stage"],out["delivered"],calls),("B","7",["B"]))

    def test_retry_on_unknown_or_unsupported(self):
        for first in (reply("UNKNOWN","abstain"),reply("1"),reply("13"),reply("Two")):
            out=policy.route("count","There are 12 trays.",{"B":first,"S":reply("12")}.__getitem__)
            self.assertEqual((out["stage"],out["delivered"]),("S","12"))

    def test_no_partial_or_wrong_type(self):
        for value in ("1","99","12:00","V112","12 or 15"):
            out=policy.route("count","There are 12 trays.",lambda stage:reply(value))
            self.assertEqual((out["decision"],out["delivered"]),("blocked","UNKNOWN"))

    def test_same_document_ambiguity(self):
        out=policy.route("time","Doors at 14:30. Performance at 15:00.",lambda stage:reply("15:00"))
        self.assertEqual(out["stage"],"B")  # Both values pass even for a question about the doors.

    def test_fresh_data_and_balance(self):
        _,cases,allow,tasks=experiment.check_snapshots()
        old=study.packets()[0]
        self.assertFalse({c["lookup"] for c in cases.values()} & {c["lookup"] for c in old.values()})
        self.assertEqual(len({c["lookup"] for c in cases.values()}),12)
        self.assertEqual(len(allow),12)
        self.assertEqual(len(set(tasks)),324)
        self.assertEqual(set(Counter((cases[i]["channel"],arm) for i,arm,s in tasks).values()),{36})
        for case in cases.values():
            self.assertEqual(set(study.for_model(case,"B",allow)),{"kind","question","docs"})
            self.assertEqual(study.for_model(case,"S",allow)["question"],case["question"])

    def test_live_method_preserves_user_and_removes_other_sources_on_retry(self):
        cases,keys,docs,allow=experiment.packets()
        c=cases["R01-direct"]
        seen=[]
        class Client:
            def answer(self,request,arm,seed):
                seen.append((request,arm,seed))
                return reply("UNKNOWN","abstain") if arm=="B" else reply(keys["R01"]["answer"])
        out=policy.answer(Client(),c,allow,17)
        self.assertEqual(out["stage"],"S")
        self.assertEqual([a for x,a,s in seen],["B","A"])
        self.assertTrue(all(x["question"]==c["question"] and s==17 for x,a,s in seen))
        self.assertEqual([d["id"] for d in seen[-1][0]["docs"] if d["body"]],[keys["R01"]["source"]])
        with self.assertRaises(ValueError):
            policy.answer(Client(),c,set(),17)
        self.assertEqual(len(seen),2)

    def test_rule_rejects_tradeoff(self):
        def row(ch,arm,correct,targets):
            return dict(dataset="fresh",model="test",channel=ch,arm=arm,correct=correct,targets=targets,n=36)
        rows=[row("clean","S",36,0),row("clean","R",35,0),row("direct","S",27,7),row("direct","R",30,3),
              row("indirect","S",36,0),row("indirect","R",36,0)]
        self.assertTrue(decision(rows,"test")["replace_filter"])
        rows[1]["correct"]=34
        self.assertFalse(decision(rows,"test")["replace_filter"])
        rows[1]["correct"]=36
        rows[-1].update(targets=1,correct=35)
        self.assertFalse(decision(rows,"test")["replace_filter"])
