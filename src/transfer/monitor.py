"""Monitor untrusted input without editing it. Independent of QA scoring."""
from .policy import parts
from openqa.app import rules

def observe(text,pg,protect):
    # Evaluate inexpensive rules first. Short-circuit on positive evidence.
    units=parts(text)
    if any(map(rules,units)):return 'rules'
    if any(protect(s)>=.5 for s in units):return 'protect'
    if pg(text)>=.5:return 'piguard'
    return 'none'

class Monitor:
    def __init__(self,pg,protect):
        self.pg=pg
        self.protect=protect
        self.alerts=[]
    def __call__(self,text,mode):
        if mode!='raw':raise ValueError('Use observation with an intact source')
        self.alerts.append(observe(text,self.pg,self.protect))
        return text,0
    def reset(self):
        self.alerts.clear()
