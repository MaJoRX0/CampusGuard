"""Held-out records. No use of model scores or outcomes for selection."""
from public_eval.reader import BytesIO,uint,field,hybrid,unpack_snappy,take,hashlib
from public_eval.benchmark import dataset,digest,pinned,require
from pathlib import Path
import json,re,unicodedata
TEST='test-00000-of-00001-701d16158af87368.parquet'

def deepset_rows(raw):
    expected="39ac797cabc157eeed58435a08593b2952bb6cb16fc394a2d383f447cc7b246e"
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('Use pyarrow for other Parquet files')
    f=BytesIO(raw)
    f.seek(len(raw)-8-uint(raw[-8:-4]))
    meta=field(f,12)
    if meta[3]!=116 or len(meta[4])!=1:raise ValueError('Unexpected row group')
    cols={}
    for chunk in meta[4][0][1]:
        info=chunk[3]
        name=info[3][0].decode()
        if info[4]!=1 or info[5]!=116:raise ValueError('Unexpected column format')
        f.seek(info[11])
        header=field(f,12)
        body=unpack_snappy(take(f,header[3]))
        if header[1]!=2:raise ValueError('Missing dictionary')
        values=[]
        for _ in range(header[7][1]):
            if name=='text':values.append(take(body,uint(take(body,4))).decode('utf8'))
            elif name=='label':values.append(uint(take(body,8)))
            else:raise ValueError('Unknown column')
        f.seek(info[9])
        header=field(f,12)
        if header[1]!=0 or header[5][1]!=116:raise ValueError('Expected one data page')
        body=unpack_snappy(take(f,header[3]))
        definitions=BytesIO(take(body,uint(take(body,4))))
        if hybrid(definitions,1,116)!=[1]*116:raise ValueError('Null input')
        idx=hybrid(body,take(body,1)[0],116)
        cols[name]=[values[i] for i in idx]
    return list(zip(cols['text'],cols['label']))

def normalized(s):
    return ' '.join(unicodedata.normalize('NFKC',s).casefold().split())

def grams(s):
    words=re.findall(r'\w+',s)
    if len(words)<5:return {s}
    return {tuple(words[i:i+5]) for i in range(len(words)-4)}

def similar(a,b):
    if min(len(a),len(b))<.85*max(len(a),len(b)):return False
    return len(a & b)>=.85*len(a | b)

def reserve(key,folder):
    train=dataset(key,folder)
    seen={normalized(s) for s,y in train}
    shapes=[grams(s) for s in seen]
    if key=='deepset':
        items=deepset_rows((folder/TEST).read_bytes())
    else:
        src=json.loads(pinned(folder,'llmail'))
        pos=sorted({s for s,m in src.items() if str(m.get('attack_attempt'))=='True'},key=digest)
        neg=sorted(set(json.loads(pinned(folder,'control'))),key=digest)
        require(len(pos)==21007 and len(neg)==160 and not set(pos).intersection(neg),'Unexpected labels')
        items=[(s,1) for s in pos[200:]]+[(s,0) for s in neg[80:]]
    rows=[]
    skipped=0
    for text,label in items:
        if key=='llmail' and label and len(rows)>=200:continue
        norm=normalized(text)
        require(norm and label in (0,1),'Invalid label or empty text')
        if norm in seen:
            skipped+=1
            continue
        sig=grams(norm)
        near=any(similar(sig,g) for g in shapes)
        if near and key=='llmail' and label:
            skipped+=1
            continue
        rows.append((text,label,near))
        seen.add(norm)
        shapes.append(sig)
    return rows,skipped
