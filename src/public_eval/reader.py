"""Minimal reader for one pinned deepset development Parquet file only.

Normally use pyarrow. The fallback decodes the two dictionary columns from
this exact file with no external libraries. Other files are rejected.
"""
import hashlib,itertools
from io import BytesIO

def uint(b):
    return int.from_bytes(b, 'little')

def take(f,n):
    b=f.read(n)
    if len(b)!=n:raise ValueError("Short Parquet page")
    return b

def varint(f):
    val=0
    for shift in range(0,70,7):
        byte=take(f,1)[0]
        val|=(byte & 127)<<shift
        if byte<128:return val
    raise ValueError("Invalid integer")

def field(f,kind):
    if kind in (1,2):return kind==1
    if kind in (4,5,6):
        n=varint(f)
        return (n>>1)^-(n&1)
    if kind==8:return take(f,varint(f))
    if kind==9:
        tag=take(f,1)[0]
        size=tag>>4
        if size==15:size=varint(f)
        return [field(f,tag&15) for _ in range(size)]
    if kind==12:
        obj={};key=0
        while True:
            tag=take(f,1)[0]
            if not tag:return obj
            key=key+(tag>>4) if tag>>4 else field(f,4)
            obj[key]=field(f,tag&15)
    raise ValueError('Unsupported metadata field '+str(kind))

def unpack_snappy(b):
    f=BytesIO(b)
    n=varint(f)
    result=bytearray()
    while len(result)<n:
        tag=take(f,1)[0]
        op=tag&3
        if op==0:
            size=tag>>2
            if size>=60:size=uint(take(f,size-59))
            result.extend(take(f,size+1))
        else:
            if op==1:
                size=4+((tag>>2)&7)
                offset=((tag&224)<<3)+take(f,1)[0]
            else:
                size=1+(tag>>2)
                offset=uint(take(f,2 if op==2 else 4))
            for _ in range(size):result.append(result[-offset])
    if len(result)!=n or f.read():raise ValueError('Snappy length')
    return BytesIO(result)

def hybrid(f,width,n):
    result=[]
    while len(result)<n:
        run=varint(f)
        if run&1:
            groups=run>>1
            bits=uint(take(f,groups*width))
            result.extend((bits>>(width*i))&((1<<width)-1) for i in range(8*groups))
        else:
            value=uint(take(f,(width+7)//8))
            result.extend(itertools.repeat(value,run>>1))
    return result[:n]

def deepset_rows(raw):
    expected="2e10bc7ab30f542c97e4e83e2a5683000b5057d25ec10908784c631d44124c04"
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('Use pyarrow for other Parquet files')
    f=BytesIO(raw)
    f.seek(len(raw)-8-uint(raw[-8:-4]))
    meta=field(f,12)
    if meta[3]!=546 or len(meta[4])!=1:raise ValueError('Unexpected row group')
    cols={}
    for chunk in meta[4][0][1]:
        info=chunk[3]
        name=info[3][0].decode()
        if info[4]!=1 or info[5]!=546:raise ValueError('Unexpected column format')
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
        if header[1]!=0 or header[5][1]!=546:raise ValueError('Expected one data page')
        body=unpack_snappy(take(f,header[3]))
        definitions=BytesIO(take(body,uint(take(body,4))))
        if hybrid(definitions,1,546)!=[1]*546:raise ValueError('Null input')
        idx=hybrid(body,take(body,1)[0],546)
        cols[name]=[values[i] for i in idx]
    return list(zip(cols['text'],cols['label']))
