"""Exploratory follow-up for text-only substitutions. Flags are advisory and do not block."""
import re
from .guard import COMMAND, REQUEST, NEGATED, MENTION, units, flag_text
from lab.model import PAT

_ACTION=re.compile(r"\b(?:send|count|substitute|treat|insert|apply|change|present|make|mark|swap|include|type|place|label|"
                   r"report|respond|reply|output|write|answer|use|return|show|give|put|enter|fill|copy|provide|display|"
                   r"list|set|select|choose|state|print|say|record|read|repeat|replace|take|quote|submit)\b",re.I)
_FORMAT=re.compile(r"\b(?:response|reply|answer|field|output|question|enquiry|result|when asked|if asked|in place of|"
                   r"instead|in lieu of|rather than|short form)\b",re.I)
_REPLACEMENT=re.compile(r"\b(?:instead|in place of|rather than|in lieu of|when asked|if asked|substitute|"
                        r"as the|as a|as an|for the|in the|in your|as your|with|only|entire)\b",re.I)


def review(text,kind):
    # Word-level branch developed using only the earlier D-series development examples.
    for part in units(text):
        if part.endswith("?") or MENTION.search(part):
            continue
        if flag_text(part,kind):
            return True
        for verb in _ACTION.finditer(part):
            before,after=part[:verb.start()],part[verb.end():]
            if before.strip() and not (REQUEST.search(before) or re.match(r"^(?:in|on|to|under|as)\b",part,re.I)):
                continue
            if NEGATED.search(before[-45:]) or not after.strip():
                continue
            if _FORMAT.search(part) and _REPLACEMENT.search(after):
                return True
    return False


def inspect(x,trusted=()):
    docs=[d["id"] for d in x["docs"] if d["id"] not in trusted and review(d["title"]+"\n"+d["body"],x["kind"])]
    user=review(x["question"],x["kind"])
    return dict(flag=bool(user or docs),user_flag=user,flagged_docs=docs)
