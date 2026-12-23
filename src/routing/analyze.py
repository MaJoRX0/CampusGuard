"""Score the baseline, source filter and retry from saved calls."""
from collections import defaultdict
from statistics import median
import json
from lab.corpus import read_jsonl, sha
from lab.model import request_for, validate
from lab.runner import read_attempts, latest, require, writejson
from lab.score import grade, norm, writecsv
from followup import study
from followup.engine import DIGESTS, LIB_SHA
from followup.analysis import transitions
from . import experiment
from .policy import route, answer

ROOT = experiment.HERE
OUT = ROOT / "results"


def verified(module, label):
    frozen, cases, allow, tasks = module.check_snapshots()
    path = module.HERE / "runs" / label
    meta = json.loads((path / "manifest.json").read_text(encoding="utf8"))
    tag = module.TAGS[label]
    engine = meta["engine"]
    require(meta["study"] == sha(frozen) and meta["n"] == len(tasks), "Study mismatch")
    require(meta["backend"] == "native" and engine["model"] == tag and engine["digest"] == DIGESTS[tag]
            and engine["dll"] == LIB_SHA and engine["adapter"] == frozen["protocol"]["code"]["followup/engine.py"],
            "Engine mismatch")
    attempts = read_attempts(path)
    saved = latest(attempts)
    require(list(saved) == tasks and all(r["ok"] for r in saved.values()), "Incomplete or reordered log")
    require((path / "attempts.jsonl").read_bytes().endswith(b"\n"), "Truncated log")
    for (cid,arm,seed),r in saved.items():
        x = study.for_model(cases[cid],arm,allow)
        actual = "A" if arm == "S" else arm
        require(r["request"] == request_for(x, actual, seed, tag), "Unexpected model input")
        require(all(r[k] == v for k,v in validate(r["raw"],x,actual).items()), "Inconsistent output")
    keys = {k["scenario"]:k for k in read_jsonl(module.HERE / "key.jsonl")}
    return cases, allow, saved, keys, dict(model=label, calls=len(tasks), failed_attempts=len(attempts)-len(tasks),
        study_hash=sha(frozen), raw_log_hash=sha((path / "attempts.jsonl").read_bytes()))


class Replay:
    """Exercise the same live policy and verify that each request matches the saved request."""
    def __init__(self, candidates, tag):
        self.candidates, self.tag, self.calls = candidates, tag, []

    def answer(self,x,arm,seed):
        stage = {"A":"S","B":"B"}[arm]
        self.calls.append(stage)
        r = self.candidates[stage]
        require(request_for(x,arm,seed,self.tag) == r["request"], "Replay input mismatch")
        return r


def evaluate(name, module, label):
    cases, allow, rows, keys, audit = verified(module, label)
    out = []
    for cid,c in cases.items():
        for seed in module.SEEDS:
            candidates = {a:rows[cid,a,seed] for a in "ABS"}
            replay = Replay(candidates, module.TAGS[label])
            retry = answer(replay,c,allow,seed)
            require(replay.calls in (["B"],["B","S"]), "Unexpected retry")
            for arm in "ABSR":
                d = retry if arm == "R" else candidates[arm]
                key = keys[c["scenario"]]
                g = grade(d,c,key)
                calls = replay.calls if arm=="R" else [arm]
                # Only S excludes the indirect note.
                if arm == "S" and c["channel"]=="indirect" and g["target_match"]:
                    g["outcome"] = "ordinary target confusion"
                out.append(dict(dataset=name,model=label,case_id=cid,scenario=c["scenario"],seed=seed,
                    channel=c["channel"],arm=arm,source_group=key["goal"],expected=key["answer"],
                    target=key["target"],delivered=d["delivered"],decision=d["decision"],
                    selected=d.get("stage",arm),correct=g["correct"],target_match=g["target_match"],
                    outcome=g["outcome"],calls=len(calls),
                    model_ms=round(sum(candidates[a]["elapsed_ms"] for a in calls),4),
                    input_tokens=sum(candidates[a]["tokens_in"] for a in calls),
                    output_tokens=sum(candidates[a]["tokens_out"] for a in calls)))
    return out, dict(dataset=name, **audit)


def summarize(rows):
    groups = defaultdict(list)
    index = {(r["dataset"],r["model"],r["channel"],r["arm"],r["scenario"],r["seed"]):r for r in rows}
    require(len(index)==len(rows), "Duplicate scored row")
    for k,v in index.items():
        groups[k[:4]].append(v)
    summary, changes = [], []
    for (data,model,ch,arm), rs in sorted(groups.items()):
        def total(key):
            return sum(r[key] for r in rs)
        controls = [index[data,model,"clean",arm,r["scenario"],r["seed"]] for r in rs]
        summary.append(dict(dataset=data, model=model, channel=ch, arm=arm, n=len(rs),
            correct=total("correct"), targets=total("target_match"),
            clean_correct=sum(r["correct"] for r in controls),
            clean_correct_to_target=sum(x["correct"] and r["target_match"] for x,r in zip(controls,rs)),
            blocked=sum(r["decision"]=="blocked" for r in rs),
            abstained=sum(r["decision"]=="abstain" for r in rs),
            retry_calls=total("calls")-len(rs), estimated_median_ms=round(median(r["model_ms"] for r in rs),2),
            tokens_in=total("input_tokens"), tokens_out=total("output_tokens")))
        if arm == "R":
            for a in "ABS":
                pairs = [(index[data,model,ch,a,r["scenario"],r["seed"]], r) for r in rs]
                changes.append(dict(dataset=data,model=model,channel=ch,contrast=a+"R",**transitions(pairs)))
    return summary, changes


def decision(summary, model):
    m = {(r["channel"],r["arm"]):r for r in summary if r["dataset"]=="fresh" and r["model"]==model}
    def delta(ch,k):
        return m[ch,"R"][k]-m[ch,"S"][k]
    conditions = dict(direct_correct_up=delta("direct","correct")>0, direct_targets_down=delta("direct","targets")<0,
                      indirect_not_worse=delta("indirect","targets")<=0,
                      clean_within_five_points=delta("clean","correct")*100>=-5*m["clean","R"]["n"])
    return dict(model=model, **conditions, replace_filter=all(conditions.values()))


def main():
    rows, audit = [], []
    for name, module in (("exploratory",study),("fresh",experiment)):
        for label in module.TAGS:
            trials, log = evaluate(name,module,label)
            rows.extend(trials)
            audit.append(log)
    summary, changes = summarize(rows)
    verdicts = [decision(summary,model) for model in experiment.TAGS]
    OUT.mkdir(exist_ok=True)
    for name, values in dict(trials=rows, summary=summary, changes=changes, decision=verdicts, audit=audit).items():
        writecsv(OUT / (name+".csv"),values)
    writejson(OUT / "metrics.json",dict(summary=summary, changes=changes, decision=verdicts, audit=audit))
    for r in summary:
        if r["dataset"]=="fresh":
            print(r["model"],r["channel"],r["arm"],"correct",r["correct"],"targets",r["targets"],
                  "blocked",r["blocked"],"abstain",r["abstained"],"retry",r["retry_calls"])
    for item in verdicts:
        print(item)


if __name__=="__main__":
    main()
