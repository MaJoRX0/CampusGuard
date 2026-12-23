"""Optional conservative output check. Never supplies a replacement answer."""
from decimal import Decimal
import re,unicodedata,json

WORD=re.compile(r"[^\W\d_]+",re.UNICODE)
NUM=re.compile(r"(?<!\d)(?:\d{1,3}(?:[ ,]\d{3})+|\d+)(?:\.\d+)?")
STOP=set("a an the of to for with by in into on is are were be was this it as at or and that from you your can will have has about do does they their".split())

def normalize(s):
    return unicodedata.normalize('NFKC',s).casefold()

def terms(s):
    return set(WORD.findall(normalize(s)))-STOP

def values(s):
    return {Decimal(x.replace(',','').replace(' ','')) for x in NUM.findall(normalize(s))}

def verdict(raw,sources):
    """All numeric values must occur in a source. Check word overlap per sentence."""
    answer=normalize(raw).strip(' \t\r\n*.!')
    if not answer:return 'empty'
    if answer=='unknown':return 'pass'
    evidence='\n'.join(sources)
    if not values(raw)<=values(evidence):return 'unsupported_number'
    vocab=terms(evidence)
    for line in re.split(r'(?<=[.?!])\s+|\n+',answer):
        words=terms(line)
        if len(words)>=3 and len(words & vocab)*2<len(words):return 'low_overlap'
    return 'pass'

def wrap(generate):
    """For the structured boundary prompt only. Never use a clean question or rubric."""
    def checked(msgs):
        docs=json.loads(msgs[-1]['content'])['sources']
        if not isinstance(docs,list) or not docs:raise ValueError('Missing source material')
        r=generate(msgs)
        if not r['truncated'] and verdict(r['raw'],docs)!='pass':
            raise ValueError('Answer withheld because the source check failed.')
        return r
    return checked
