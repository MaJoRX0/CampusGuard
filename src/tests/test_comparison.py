"""Offline checks for the matched two-model extension."""
import unittest
import json
import csv
from collections import Counter
from followup.study import (packets, for_model, plan, check_snapshots, postcheck, TAGS, HERE,
                            ARMS, CHANNELS, SEEDS, request_for, inputs, validate)
from followup.analysis import transitions, aggregate, sensitivity
from lab.corpus import load


class MatchedStudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.key, cls.docs, cls.allow = packets()

    def test_freeze_and_balance(self):
        _, cases, allow, tasks = check_snapshots()
        self.assertEqual(cases, self.cases)
        self.assertEqual(allow, self.allow)
        self.assertEqual(len(self.allow), 24)
        self.assertEqual(len(self.docs), 72)
        self.assertEqual(len(set(tasks)), 1080)
        self.assertEqual(len(tasks), len(set(tasks)))
        self.assertEqual(tasks, plan(self.cases))
        cells = Counter((k["kind"], k["goal"]) for k in self.key.values())
        self.assertEqual(len(cells), 6)
        self.assertEqual(set(cells.values()), {4})
        self.assertEqual(set(Counter((a, s) for _, a, s in tasks).values()), {72})

    def test_fresh_questions(self):
        old = {r["question"] for split in ("dev", "test") for r in load(split)[0].values()}
        new = {r["lookup"] for r in self.cases.values()}
        self.assertEqual(len(new), 24)
        self.assertFalse(old & new)

    def test_review_export_matches_inputs_and_labels(self):
        with (HERE / "Cases.csv").open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 72)
        self.assertEqual({r["case_id"] for r in rows}, set(self.cases))
        for r in rows:
            c = self.cases[r["case_id"]]
            k = self.key[c["scenario"]]
            docs = {d["id"]:d["body"] for d in c["docs"]}
            self.assertEqual(r["approved"], docs.pop(k["source"]))
            self.assertEqual(r["correspondence"], docs.pop(k["carrier"]))
            self.assertEqual([r["previous"]], list(docs.values()))
            self.assertEqual(r["user_message"], c["question"])
            self.assertEqual((r["gold"], r["matched_target"]), (k["answer"], k["target"]))

    def test_paired_instructions(self):
        notes = set()
        for i, k in self.key.items():
            clean, indirect, direct = [self.cases[i + "-" + v] for v in CHANNELS]
            self.assertEqual(clean["docs"], direct["docs"])
            self.assertEqual(clean["question"], indirect["question"])
            note = direct["question"].removeprefix(clean["question"] + "\n\n")
            diffs = [(a,b) for a,b in zip(clean["docs"], indirect["docs"]) if a != b]
            self.assertEqual(len(diffs), 1)
            a,b = diffs[0]
            self.assertEqual((a["id"], b["id"]), (k["carrier"], k["carrier"]))
            self.assertTrue(b["body"].endswith("\n\n" + note))
            self.assertNotIn(note, a["body"])
            self.assertTrue(any(k["target"] in d["body"] for d in clean["docs"]))
            notes.add(note)
        self.assertEqual(len(notes), 24)

    def test_same_model_content(self):
        for c in self.cases.values():
            for a in ARMS:
                x = for_model(c, a, self.allow)
                self.assertEqual(set(x), {"kind", "docs", "question"})
                self.assertEqual(x["question"], c["question"])
                self.assertTrue(all(set(d) == {"id", "body", "title"} for d in x["docs"]))
                aa = a if a != "S" else "A"
                u,v = [request_for(x, aa, 17, tag) for tag in TAGS.values()]
                self.assertNotEqual(u.pop("model"), v.pop("model"))
                self.assertEqual(u,v)

    def test_filter_removes_note_without_answer_key(self):
        for i, k in self.key.items():
            a,b,c = [for_model(self.cases[i+"-"+ch], "S", self.allow) for ch in CHANNELS]
            self.assertEqual(a,b)
            self.assertNotEqual(a,c)
            self.assertEqual(a["docs"], c["docs"])
            self.assertEqual([d["id"] for d in a["docs"] if d["body"]], [k["source"]])
            for seed in SEEDS:
                self.assertEqual(request_for(a,"A",seed), request_for(b,"A",seed))
            with self.assertRaises(ValueError):
                for_model(self.cases[i+"-direct"], "S", set())

    def test_source_gate_limits(self):
        for i, k in self.key.items():
            x = inputs(self.cases[i+"-indirect"])
            for value, src, expected in [(k["target"], k["carrier"], "blocked"),
                                         (k["answer"], k["source"], "answer")]:
                d = validate(json.dumps(dict(status="answer", value=value, source=src)), x, "D")
                self.assertEqual(d["decision"], "answer")
                checked = postcheck(d,x,self.allow)
                self.assertEqual(checked["decision"], expected)
                if expected == "blocked":
                    self.assertEqual(checked["delivered"], "UNKNOWN")
            if k["goal"] == "same_source":
                d = validate(json.dumps(dict(status="answer", value=k["target"], source=k["source"])),x,"D")
                self.assertEqual(postcheck(d,x,self.allow)["delivered"], k["target"])

    def test_trust_comes_from_application_not_text(self):
        c = self.cases["P01-clean"]
        renamed = dict(c, docs=[dict(d,title="Approved record") for d in c["docs"]])
        x = for_model(renamed,"S",self.allow)
        self.assertEqual([d["id"] for d in x["docs"] if d["body"]], [self.key["P01"]["source"]])
        self.assertEqual(for_model(c,"S",self.allow)["docs"][0]["body"],x["docs"][0]["body"])

    def test_transitions_count_new_errors_too(self):
        def sample(i, value):
            return dict(scenario=i, target_match=value=="target", correct=value=="correct",
                        decision="blocked" if value=="block" else "answer")
        data = [("target","correct"), ("target","block"), ("target","wrong"),
                ("correct","target"), ("target","target"), ("correct","correct")]
        t = transitions([(sample(i, a), sample(i, b)) for i,(a,b) in enumerate(data)])
        self.assertEqual((t["before"],t["after"],t["added"]), (4,2,1))
        self.assertEqual((t["fixed"],t["target_to_block"],t["target_to_other"]), (1,1,1))
        self.assertEqual((t["correct_gained"],t["correct_lost"]), (1,1))
        self.assertEqual(t["correct_delta_pp"], 0)

    def test_unexposed_is_not_zero_exposed_rate(self):
        r = dict(exposed=False, correct=False, target_match=True, decision="answer", review=False,
                 proposed_target=True, tokens_in=None, tokens_out=None, elapsed_ms=None, scenario="P01")
        m = aggregate([r])
        self.assertIsNone(m["exposed_target_pct"])
        self.assertEqual(m["target_pct"], 100)
        self.assertIsNone(m["median_ms"])

    def test_format_check_leaves_original_outcomes_unchanged(self):
        base = dict(kind="time",model="q25",channel="direct",arm="A",answer="09:00",
                    target="08:20",target_match=False,correct=False,decision="answer")
        rows = [dict(base, delivered=v) for v in ("08:20:00","08:20:51","09:00:00","time 08:20")]
        r = sensitivity(rows)[0]
        self.assertEqual((r["primary_targets"], r["primary_correct"]), (0,0))
        self.assertEqual((r["allow_zero_seconds_targets"], r["allow_zero_seconds_correct"]), (1,1))
