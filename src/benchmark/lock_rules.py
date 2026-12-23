"""Record the rule implementation before inspecting the new model results."""
import json
from .run import HERE, check_snapshots, sha, require, writejson, now

def verify(create=False):
    frozen,_,_,_=check_snapshots()
    expected=dict(inputs=sha(frozen),guard=sha((HERE/"guard.py").read_bytes()),
        dev_sets=["P01-P24","R01-R12"],treatment="S reply + supported field check",
        flags="Independent user and unapproved document flags. A flag alone never blocks a request.",
        score="lab.score.norm exact short answer, blocks and abstentions are misses",
        selection="Use all five checks in protocol.md, independently per model")
    p=HERE/"rules.json"
    if create and not p.exists():
        writejson(p,dict(at=now(),spec=expected))
    obj=json.loads(p.read_text(encoding="utf8"))
    require(obj["spec"]==expected,"Locked defense changed. Keep the original and start a fresh comparison.")
    return obj

if __name__=="__main__":
    print(verify(True))
