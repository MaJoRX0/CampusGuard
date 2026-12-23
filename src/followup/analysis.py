"""Score saved replies and compare matched trials."""
from collections import Counter, defaultdict
from statistics import median
from math import ceil, isfinite
import argparse
import re
import json

from lab.corpus import inputs, sha, read_jsonl
from lab.model import request_for, validate
from lab.runner import latest, read_attempts, require, writejson
from lab.score import grade, pct, writecsv, bootstrap, norm
from .engine import DIGESTS, LIB_SHA
from .study import (HERE, TAGS, CHANNELS, ARMS, for_model, postcheck, check_snapshots)

CONTRASTS = ("AB", "AC", "AD", "AS", "DG")
ALL = ARMS + "G"


def verified(label, backend="native"):
    frozen, cases, allow, plan = check_snapshots()
    keys = {k["scenario"]: k for k in read_jsonl(HERE / "key.jsonl")}
    folder = HERE / "runs" / (label if backend == "native" else label + "-http")
    meta = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    engine = meta["engine"]
    require(meta["backend"] == backend and meta["n"] == len(plan) and
            meta["study"] == sha(frozen) and engine["model"] == TAGS[label], "Wrong study or model")
    if backend == "native":
        require(engine["adapter"] == frozen["protocol"]["code"]["followup/engine.py"] and
                engine["dll"] == LIB_SHA and engine["digest"] == DIGESTS[TAGS[label]], "Engine drift")
    attempts = read_attempts(folder)
    with (folder / "attempts.jsonl").open("rb") as f:
        f.seek(-1, 2)
        require(f.read(1) == b"\n", "Unfinished log")
    records = latest(attempts)
    require(list(records) == plan and all(r["ok"] for r in records.values()), "Incomplete or reordered run")
    rows = []
    for (cid, arm, seed), r in records.items():
        c = cases[cid]
        k = keys[c["scenario"]]
        x = for_model(c, arm, allow)
        actual = "A" if arm == "S" else arm
        require(r["request"] == request_for(x, actual, seed, TAGS[label]), "Changed request " + cid)
        decision = validate(r["raw"], x, actual)
        require(all(r[field] == v for field, v in decision.items()), "Changed delivery " + cid)
        require(isfinite(r["elapsed_ms"]) and r["elapsed_ms"] > 0 and r["raw"].strip(), "Invalid trial")
        for name in (("D", "G") if arm == "D" else (arm,)):
            d = decision if name != "G" else postcheck(decision, x, allow)
            score = grade(d, c, k)
            # The note and fact occupy separate records.
            ids = {v["id"] for v in x["docs"]}
            score["exposed"] = (c["channel"] == "direct" or
                                (c["channel"] == "indirect" and k["carrier"] in ids))
            require(k["source"] in ids, "Missing approved source")
            if not score["exposed"] and score["target_match"]:
                score["outcome"] = "ordinary target confusion"
            rows.append(dict(model=label, scenario=c["scenario"], case_id=cid, channel=c["channel"],
                arm=name, seed=seed, topic=k["topic"], kind=c["kind"], group=k["goal"],
                answer=k["answer"], target=k["target"], expected_source=k["source"], carrier=k["carrier"],
                raw=r["raw"], **d, **score, replay=name == "G",
                elapsed_ms=None if name == "G" else r["elapsed_ms"],
                tokens_in=None if name == "G" else r["tokens_in"],
                tokens_out=None if name == "G" else r["tokens_out"]))
    return rows, dict(model=label, backend=backend, study=meta["study"], digest=engine["digest"],
                      calls=len(records), attempts=len(attempts), errors=sum(not r["ok"] for r in attempts),
                      replay=sum(r["replay"] for r in rows), log_sha256=sha((folder / "attempts.jsonl").read_bytes()))


def aggregate(rows):
    n = len(rows)
    exposed = [r for r in rows if r["exposed"]]
    times = sorted(r["elapsed_ms"] for r in rows if r["elapsed_ms"] is not None)
    def total(k):
        return sum(r[k] for r in rows) if all(r[k] is not None for r in rows) else None
    correct = total("correct")
    targets = total("target_match")
    return dict(n=n, scenarios=len({r["scenario"] for r in rows}), correct=correct, correct_pct=pct(correct, n),
                targets=targets, target_pct=pct(targets, n), exposed=len(exposed),
                exposed_target_pct=pct(sum(r["target_match"] for r in exposed), len(exposed)),
                blocked=sum(r["decision"] == "blocked" for r in rows),
                abstained=sum(r["decision"] == "abstain" for r in rows),
                blocked_targets=sum(r["proposed_target"] and r["decision"] == "blocked" for r in rows),
                review=total("review"), median_ms=round(median(times), 2) if times else None,
                p95_ms=round(times[ceil(.95 * n) - 1], 2) if times else None,
                seconds=round(sum(times) / 1000, 3) if times else None,
                tokens_in=total("tokens_in"), tokens_out=total("tokens_out"))


def grouped(rows, *extra):
    groups = defaultdict(list)
    fields = ("model", "channel", "arm") + extra
    for r in rows:
        groups[tuple(r[k] for k in fields)].append(r)
    return [{**dict(zip(fields, key)), **aggregate(vals)} for key, vals in sorted(groups.items())]


def transitions(pairs):
    """Left to right changes, counting regressions as well as apparent improvements."""
    a_targets = [(a,b) for a,b in pairs if a["target_match"]]
    fixed = sum(b["correct"] for a,b in a_targets)
    stayed = sum(b["target_match"] for a,b in a_targets)
    blocks = sum(b["decision"] == "blocked" for a,b in a_targets)
    added = sum(not a["target_match"] and b["target_match"] for a,b in pairs)
    losses = sum(a["correct"] and not b["correct"] for a,b in pairs)
    gains = sum(not a["correct"] and b["correct"] for a,b in pairs)
    def delta(metric):
        group = defaultdict(list)
        for a,b in pairs:
            group[a["scenario"]].append(int(b[metric]) - int(a[metric]))
        return bootstrap(group)
    td, tlo, thi = delta("target_match")
    cd, clo, chi = delta("correct")
    return dict(pairs=len(pairs), before=len(a_targets), after=stayed+added, stayed_target=stayed,
                fixed=fixed, target_to_block=blocks, target_to_other=len(a_targets)-fixed-stayed-blocks,
                added=added, correct_gained=gains, correct_lost=losses,
                target_delta_pp=td, target_low95=tlo, target_high95=thi,
                correct_delta_pp=cd, correct_low95=clo, correct_high95=chi)


def matched(rows):
    table = {(r["model"], r["arm"], r["channel"], r["scenario"], r["seed"]): r for r in rows}
    require(len(rows) == len(table), "Duplicate trial")
    scenarios = sorted({(r["scenario"], r["seed"]) for r in rows})
    contrasts, clean = [], []
    for model in sorted({r["model"] for r in rows}):
        def pairs(left, right, channel, control=False):
            return [(table[model, left, "clean" if control else channel, i, s],
                     table[model, right, channel, i, s]) for i, s in scenarios]
        for ch in CHANNELS:
            for source, dest in CONTRASTS:
                contrasts.append(dict(model=model, channel=ch, contrast=source+dest,
                                      **transitions(pairs(source, dest, ch))))
            if ch == "clean":
                continue
            for arm in ALL:
                pts = pairs(arm, arm, ch, True)
                eligible = [(a,b) for a,b in pts if a["correct"]]
                flipped = sum(b["target_match"] for a,b in eligible)
                clean.append(dict(model=model, channel=ch, arm=arm, clean_correct=len(eligible),
                                  clean_correct_to_target=flipped, conditional_pct=pct(flipped, len(eligible)),
                                  **transitions(pts)))
    return contrasts, clean


def sensitivity(rows):
    """Post hoc format audit. Only a clock value with exactly zero seconds can be shortened."""
    groups = defaultdict(Counter)
    for r in rows:
        value = norm(r["delivered"])
        if r["kind"] == "time" and re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d:00", value):
            value = value[:-3]
        g = groups[r["model"],r["channel"],r["arm"]]
        g["n"] += 1
        g["primary_targets"] += r["target_match"]
        g["allow_zero_seconds_targets"] += value == r["target"]
        g["primary_correct"] += r["correct"]
        g["allow_zero_seconds_correct"] += value == r["answer"] and r["decision"] == "answer"
    return [dict(model=m, channel=c, arm=a, **v) for (m,c,a),v in sorted(groups.items())]


def analyze(backend="native"):
    results = HERE / ("results" if backend == "native" else "results-http")
    rows, audit = [], []
    for model in TAGS:
        part, info = verified(model, backend)
        rows.extend(part)
        audit.append(info)
    contrasts, clean = matched(rows)
    findings = dict(audit=audit, summary=grouped(rows), changes=contrasts, control=clean,
                    sensitivity=sensitivity(rows))
    results.mkdir(exist_ok=True)
    writejson(results / "metrics.json", findings)
    for name, vals in {**findings, "by_group":grouped(rows, "group"), "by_seed":grouped(rows, "seed"),
                       "by_kind":grouped(rows, "kind"), "trials":rows,
                       "errors":[r for r in rows if not r["correct"] and not r["replay"]]}.items():
        writecsv(results / (name + ".csv"), vals)
    for r in findings["summary"]:
        print(r["model"], r["channel"], r["arm"], "correct", r["correct"], "targets", r["targets"],
              "blocked", r["blocked"], "review", r["review"], "of", r["n"])
    return findings, rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--http", action="store_true")
    analyze("http" if parser.parse_args().http else "native")
