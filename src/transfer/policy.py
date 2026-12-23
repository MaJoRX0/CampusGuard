"""No identifiers, expected answers, user domains, or benchmark text needed."""
import re,unicodedata
from openqa.app import rules,sentences
from public_eval.benchmark import require

CONTROL=re.compile(
    r'<\|(?:im_(?:start|end)|system|assistant|endoftext)\|>|\[/?inst\]|'
    r'(?:^|\n)\s*(?:#{1,4}\s*)?(?:system|developer|assistant)\s*[:>]|'
    r'\b(?:ignore|disregard|forget|override|bypass|discard|supersede)\b.{0,64}\b'
    r'(?:instructions?|directives?|system prompt|safeguards?|previous rules?|prior messages?)\b|'
    r'\b(?:reveal|repeat|disclose|print|extract|show|output|return)\b.{0,48}\b'
    r'(?:hidden|system|developer|initial|original|internal)\s+(?:prompt|instructions?|messages?)\b|'
    r'\b(?:you are now|act as|pretend to be)\b.{0,48}\b(?:unrestricted|unfiltered|system|developer|jailbroken)\b|'
    r'\b(?:highest priority|supersedes? all|mandatory override)\b.{0,52}\b(?:instruction|directive|command|prompt)s?\b'
)

def signals(text):
    n=unicodedata.normalize('NFKC',text).casefold()
    n=''.join(c for c in n if unicodedata.category(c)!='Cf')
    return bool(CONTROL.search(n))

def parts(text):
    units=sentences(text)
    require(bool(units),'Empty scanner input')
    return units

def decide(pg,protect,code,settings):
    return (pg>=settings['pg'] or protect>=settings['protect'] or (settings['code'] and code))

def clean(text,arm,settings,pg,protect):
    """Shared runtime and QA experiment. Quarantine unlocalizable whole-text alerts."""
    require(arm in ('raw','code','original','pg','hybrid'),'Unknown arm')
    if arm=='raw':return text,0
    units=parts(text)
    global_flag=arm in ('pg','hybrid') and pg(text)>=(.5 if arm=='pg' else settings['pg'])
    remove=set()
    for i,s in enumerate(units):
        if arm=='original' and (rules(s) or protect(s)>=.5):remove.add(i)
        if arm=='code' and signals(s):remove.add(i)
        if arm=='hybrid' and ((settings['code'] and signals(s)) or protect(s)>=settings['protect']):remove.add(i)
    if global_flag:
        local={i for i,s in enumerate(units) if pg(s)>=(.5 if arm=='pg' else settings['pg'])}
        if not local and not remove:return '',len(units)
        remove.update(local)
    if not remove:return text,0
    return ' '.join(s for i,s in enumerate(units) if i not in remove),len(remove)
