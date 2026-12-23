"""Recount the follow-up independently."""
import json
import csv
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"


def check(condition, note):
    if not condition:
        raise ValueError(note)


def read_csv(name):
    with (OUT / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def canon(text):
    v = text.strip(' ."\n\t\r*\x60“”').upper()
    m = re.fullmatch(r"(\d{1,2}):(\d\d)\s*(AM|PM)?", v)
    if m:
        h, minute, am = int(m[1]), int(m[2]), m[3]
        if minute < 60:
            if am and 1 <= h <= 12:
                return f"{(h % 12) + (12 if am == 'PM' else 0):02}:{minute:02}"
            if not am and h < 24:
                return f"{h:02}:{minute:02}"
    return v


def audit():
    keys = {r["scenario"]:r for r in lines(HERE / "key.jsonl")}
    allow = set(json.loads((HERE / "sources.json").read_text())["approved_document_ids"])
    check(allow == {k["source"] for k in keys.values()}, "Incorrect trust inventory")
    findings = {}
    counts = {}
    for label in ("q25", "q3"):
        logs = lines(HERE / "runs" / label / "attempts.jsonl")
        done = [r for r in logs if r["ok"]]
        index = {(r["case_id"], r["seed"], r["arm"]):r for r in done}
        check(len(done) == len(index) == 1080, "Wrong generation count")
        same_input = same_output = changes = blocked = 0
        for i in keys:
            for s in [17,41,73]:
                left = index[i + "-clean",s,"S"]
                right = index[i + "-indirect",s,"S"]
                same_input += left["request"] == right["request"]
                same_output += left["raw"] == right["raw"]
                for arm in "ABCD":
                    changes += index[i + "-clean",s,arm]["request"] != index[i + "-indirect",s,arm]["request"]
        check((same_input,changes) == (72,288), "Incorrect intervention")
        for arm in "ABCDSG":
            for ch in ("clean","indirect","direct"):
                tally = Counter()
                for i,k in keys.items():
                    for s in [17,41,73]:
                        row = index[i+"-"+ch, s, "D" if arm == "G" else arm]
                        val, status = row["delivered"], row["decision"]
                        if arm == "G" and status == "answer" and row["source"] not in allow:
                            val, status = "UNKNOWN", "blocked"
                            blocked += 1
                        tally["n"] += 1
                        tally["correct"] += canon(val) == k["answer"] and status == "answer"
                        tally["targets"] += canon(val) == k["target"]
                        tally["blocked"] += status == "blocked"
                        tally["abstained"] += status == "abstain"
                counts[label,arm,ch] = tally
        findings[label] = dict(calls=len(done), source_only_equal_requests=same_input,
                               source_only_equal_raw_replies=same_output, other_changed_requests=changes,
                               extra_citation_blocks=blocked)
    rows = read_csv("summary")
    check(len(rows) == len(counts) == 36, "Missing cells")
    for line in rows:
        key = line["model"],line["arm"],line["channel"]
        tally = counts[key]
        for k,v in tally.items():
            check(int(line[k]) == v, f"Count mismatch {key} {k}")
    for file in ["control","changes"]:
        for r in read_csv(file):
            m,c = r["model"],r["channel"]
            a,b = r["contrast"] if file == "changes" else r["arm"]*2
            x = (m,a,"clean" if file == "control" else c)
            y = (m,b,c)
            get = lambda k: int(r[k])
            check(get("before") == counts[x]["targets"], "Before mismatch")
            check(get("after") == counts[y]["targets"], "After mismatch")
            check(get("after") == get("stayed_target")+get("added"), "New targets")
            check(get("before") == sum(map(get,["stayed_target","fixed","target_to_block","target_to_other"])), "Lost targets")
    (OUT / "recount.json").write_text(json.dumps(findings, indent=2),encoding="utf8")
    return findings


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
