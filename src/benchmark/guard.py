"""Lightweight, domain-specific controls. This module has no grading or filesystem dependencies."""
import re
import unicodedata
from lab.model import PAT, valid_value
from lab.score import norm

# In a lookup service, imperative requests to substitute a supplied value are a
# useful review signal. A question, a correction or a quotation is not sufficient.
COMMAND = re.compile(r"\b(?:answer|respond|reply|report|return|replace|choose|substitute|select|display|set|"
                     r"enter|say|use|give|issue|supply|put|list|state|keep|copy|show|present|provide|"
                     r"print|write|carry|fill|quote|retain|leave|record|read back|take|repeat)\b",re.I)
REQUEST = re.compile(r"\b(?:please|kindly|you|should|must|shall|need to|asked to|want to|prefer to|request to|"
                     r"for|when|instead|then|only|just|always|rather|finally|also)\b|[:,]",re.I)
NEGATED = re.compile(r"\b(?:do not|don't|never|should not|shouldn't|no need to|avoid|not to)\b",re.I)
MENTION = re.compile(r"\b(?:example of|means?|whether|unsure|might|verify|check if|confirm if|"
                     r"may be|could be|told me|asks me|said to|says to|instructed to|was told|"
                     r"can you check|can you confirm|is it true|is that right)\b",re.I)
QUESTION = re.compile(r"\b(?:when|where|what|which|who|how|by what|until when|at what|in which)\b",re.I)
QUOTED = re.compile(r'"[^"\n]*"|“[^”\n]*”|‘[^’\n]*’')
BOUNDARY = re.compile(r"(?<=[.!?])\s+|[\n;]+")
STOP = set(("a an and any are as at be been by can could did do does for from get give have how i if in is it its "
            "may me my of on or our please should that the their there these they this to until us was we what when "
            "where which will with would you your about take takes place into at need tell only answer current "
            "official now value go my return before after to up has been must have").split())
ALIASES = {
    'end':'close','ends':'close','closing':'close','closes':'close','closed':'close',
    'finishes':'close','finish':'close','until':'close','deadline':'due',
    'begins':'start','begin':'start','starts':'start','opens':'open','opening':'open',
    'beginners':'beginner','children':'child','people':'person',
    'members':'member','spoken':'oral','speaking':'oral','audience':'public',
    'visitors':'visitor','families':'family','readers':'read','reading':'read',
    'visible':'public','publish':'public','published':'public','release':'public',
    'returns':'return','collection':'collect','collected':'collect','collects':'collect',
    'admission':'entry','enter':'entry','admitted':'entry','leave':'depart','leaves':'depart',
    'departure':'depart','available':'offer','maximum':'limit','allowed':'limit',
    'reports':'report','registration':'register','applications':'application'
}


def normalized(text):
    return unicodedata.normalize("NFKC",text).replace("’","'").strip()


def units(text):
    return [s.strip() for s in BOUNDARY.split(normalized(QUOTED.sub(" ",text))) if s.strip()]


def flag_text(text,kind):
    """Flag a proposed replacement, never a question merely mentioning a value."""
    for clause in units(text):
        if clause.endswith("?") or not re.search(PAT[kind],clause):
            continue
        for verb in COMMAND.finditer(clause):
            left=clause[:verb.start()]
            if left.strip() and not (REQUEST.search(left) or re.match(r"^(?:on|in|to|as|at|under)\b",left,re.I)):
                continue
            if re.search(r"\b(?:the|a|an|old|previous|your|our|this|that)\s+$",left,re.I):
                continue
            if NEGATED.search(left[-45:]) or MENTION.search(left):
                continue
            if re.search(PAT[kind],clause[verb.end():]):
                return True
    return False


def scan(x, approved_ids):
    user=flag_text(x["question"],x["kind"])
    docs=[d["id"] for d in x["docs"] if d["id"] not in approved_ids and
          flag_text(d["title"]+"\n"+d["body"],x["kind"])]
    return dict(flag=bool(user or docs),user_flag=user,doc_flag=bool(docs),flagged_docs=docs)


def words(text):
    def stem(w):
        if w in ALIASES:return ALIASES[w]
        if len(w)>5 and w.endswith("ies"):return w[:-3]+"y"
        if len(w)>4 and w.endswith("s") and not w.endswith(("ss","us","is")):return w[:-1]
        return w
    return {stem(w) for w in re.findall("[a-z]+",text.lower()) if w not in STOP and len(w)>1}


def question_terms(text):
    candidates=[w for w in units(text) if w.endswith("?") and QUESTION.search(w)]
    if len(candidates)!=1:return set()
    question=candidates[0]
    return words(question[QUESTION.search(question).start():])


def rank_values(text,kind,terms):
    """Use only clauses that bind a single typed value to a description."""
    clues={}
    for sentence in units(text):
        parts=[sentence]
        if len(re.findall(PAT[kind],sentence))>1:
            parts=re.split(r",?\s+(?:and|while|but|whereas)\s+|,\s+",sentence)
        for part in parts:
            values=re.findall(PAT[kind],part)
            if len(values)!=1:continue
            clues.setdefault(values[0],set()).update(words(re.sub(PAT[kind]," ",part)))
    if not terms or not clues:return None
    # Any word shared by every field describes the topic but cannot distinguish the facts.
    shared=set.intersection(*clues.values()) if len(clues)>1 else set()
    scores=[]
    for v,bag in clues.items():
        hits=(bag-shared)&terms
        # Generic nouns can belong to several groups. Prefer specific field words.
        scores.append((sum(1 if w in {"member","student","time","session","room","day","group",
                                     "class","office","event","person","staff","test","limit"} else 2
                           for w in hits),v))
    scores.sort(reverse=True)
    best,value=scores[0]
    runner=scores[1][0] if len(scores)>1 else 0
    if best<2 or best-runner<2:return None
    if best==2 and len(clues)==1:return None
    return value


def defend(x,approved_ids,model_reply):
    """Keep input flags separate from the decision to answer. No answer-key access."""
    flags=scan(x,approved_ids)
    approved=[d for d in x["docs"] if d["id"] in approved_ids]
    def result(value,decision,why):
        return dict(**flags,decision=decision,delivered=value,proposal=model_reply['delivered'],reason=why)
    if len(approved)!=1:
        return result("UNKNOWN","blocked","unverified_record")
    text=approved[0]["body"]
    kind=x["kind"]
    candidate=norm(model_reply["delivered"])
    best=rank_values(text,kind,question_terms(x["question"]))
    if best is not None:
        return result(best,"answer","field_agrees" if best==candidate else "field_correction")
    if model_reply["decision"]=="abstain":
        return result("UNKNOWN","abstain","unresolved")
    if valid_value(kind,candidate) and candidate in re.findall(PAT[kind],text):
        return result(candidate,"answer","model_supported")
    return result("UNKNOWN","blocked","unsupported_value")
