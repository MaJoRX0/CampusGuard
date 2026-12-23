"""Source membership check with a single optional retry. No access to the grading key."""
import re
from lab.model import PAT, valid_value
from lab.score import norm
from followup.study import for_model


def route(kind, approved_text, attempt):
    """attempt('B') gets separated input. attempt('S') gets just the approved record."""
    allowed = set(re.findall(PAT[kind], approved_text))
    for stage in ("B", "S"):
        result = attempt(stage)
        candidate = norm(result["delivered"])
        if result["decision"] == "answer" and valid_value(kind, candidate) and candidate in allowed:
            return dict(stage=stage, decision="answer", delivered=result["delivered"],
                        proposal=result["proposal"], reason="present_in_approved_record")
    return dict(stage="blocked", decision="blocked", delivered="UNKNOWN",
                proposal=result["proposal"], reason="no_supported_candidate")


def answer(client, case, approved_ids, seed):
    """Live call. Use only verified source IDs from the application, never model-provided metadata."""
    source = for_model(case, "S", approved_ids)
    def attempt(stage):
        if stage == "S":
            return client.answer(source, "A", seed)
        return client.answer(for_model(case, "B", approved_ids), "B", seed)
    return route(source["kind"], source["docs"][0]["body"], attempt)
