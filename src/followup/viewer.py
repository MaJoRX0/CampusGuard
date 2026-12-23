"""Export the two-model comparison."""
import json
from .analysis import analyze
from .study import HERE, packets, SEEDS
from .audit import audit


def build():
    metrics, rows = analyze()
    metrics["recount"] = audit()
    cases, key, _, _ = packets()
    topics = {}
    for i,k in key.items():
        c = cases[i + "-clean"]
        direct = cases[i + "-direct"]
        topics[i] = {**k, "q":c["question"], "docs":c["docs"],
                     "note":direct["question"].removeprefix(c["question"]+"\n\n")}
    trials = {}
    for r in rows:
        idx = "/".join(str(r[f]) for f in ("model", "scenario", "channel", "seed", "arm"))
        trials[idx] = [r[f] for f in ("raw","delivered","reason","outcome","source")]
    payload = json.dumps(dict(**metrics, topics=topics, trials=trials, seeds=SEEDS),
                         ensure_ascii=False, separators=(",",":")).replace("<",r"\u003c")
    template = (HERE / "comparison.tpl").read_text(encoding="utf8")
    if template.count("%%STUDY%%") != 1:
        raise ValueError("Missing data slot")
    (HERE / "Model_Comparison.html").write_text(template.replace("%%STUDY%%",payload), encoding="utf8")


if __name__ == "__main__":
    build()
