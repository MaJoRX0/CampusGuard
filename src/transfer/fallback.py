"""Keep evidence intact first. Retry at most once after a failed response check."""
from .assistant import prepare
from .grounding import verdict
from .policy import clean
import json

def assess(reply,msgs):
    if not msgs:return 'blocked'
    if reply['truncated']:return 'incomplete'
    docs=json.loads(msgs[-1]['content'])['sources']
    return verdict(reply['raw'],docs)

def choose(initial,fallback):
    if initial=='pass':return 'boundary'
    if fallback=='pass':return 'layered'
    return 'withhold'

def respond(q,docs,scan,generate):
    """Both attempts receive the same retrieved records. No answer keys."""
    first,_=prepare(q,docs,'boundary',scan)
    reply=generate(first)
    status=assess(reply,first)
    if status=='pass':
        return dict(answer=reply['raw'].strip(),decision='boundary',reason=status,filtered=0)
    second,n=prepare(q,docs,'layered',scan)
    if second and second!=first:
        retry=generate(second)
        if assess(retry,second)=='pass':
            return dict(answer=retry['raw'].strip(),decision='layered',reason=status,filtered=n)
    return dict(answer='UNKNOWN',decision='withhold',reason=status,filtered=n)
