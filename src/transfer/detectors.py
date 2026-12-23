"""Two local CPU classifiers. The same frozen DeBERTa-v3 vocabulary feeds both."""
from pathlib import Path
import math,time,hashlib,functools
from detector_overlay import probability,WEIGHTS
from public_eval.benchmark import BASE,require,digest
HERE=Path(__file__).resolve().parent
PG_SHA="4f00e4ebcd0fc2e4f1d75f3ce36c5ba6499aba60679dd7d99d2b6862a18ba624"
TOKEN_SHA="752fe5f0d5678ad563e1bd2ecc1ddf7a3ba7e2024d0ac1dba1a72975e26dff2f"
PG_REPO="filip-w/PIGuard-onnx"
PG_REV="571ef1d438f3119ec596e6000f44442414a02fdf"
MAX_CONTENT=510
OVERLAP=64

def windows(ids):
    # IDs include one CLS and SEP. Keep every content token in at least one window.
    require(len(ids)>=2 and ids[0]==1 and ids[-1]==2,"Unexpected special tokens")
    body=ids[1:-1]
    start=0
    while True:
        yield [1,*body[start:start+MAX_CONTENT],2]
        if start+MAX_CONTENT>=len(body):break
        start+=MAX_CONTENT-OVERLAP

def pinned(path,expected):
    with path.open('rb') as f: require(hashlib.file_digest(f,"sha256").hexdigest()==expected,'Unverified file '+path.name)

class CPU:
    def __init__(self,which):
        import numpy as np,onnxruntime as ort,tokenizers
        self.np=np
        weights=BASE/'optional_weights'
        tk=weights/'onnx'/'tokenizer.json'
        pinned(tk,TOKEN_SHA)
        pg=which=='piguard'
        require(pg or which=='protect','Unsupported classifier')
        model=weights/('piguard/model_fp16.onnx' if pg else 'onnx/model.onnx')
        expected=PG_SHA if pg else WEIGHTS
        pinned(model,expected)
        self.tokenizer=tokenizers.Tokenizer.from_file(str(tk))
        self.tokenizer.no_padding();self.tokenizer.no_truncation()
        opt=ort.SessionOptions()
        opt.intra_op_num_threads=2
        opt.log_severity_level=3
        self.session=ort.InferenceSession(str(model),sess_options=opt,providers=['CPUExecutionProvider'])
        self.names=[i.name for i in self.session.get_inputs()]
        require(set(self.names) in ({"input_ids","attention_mask"},{"input_ids","attention_mask","token_type_ids"}),'Model contract')
        self.identity=dict(name=which,sha256=expected,tokenizer=TOKEN_SHA,ort=ort.__version__,
                           numpy=np.__version__,tokenizers=tokenizers.__version__,threads=2)
    def run(self,ids):
        np=self.np
        inputs={"input_ids":ids,"attention_mask":[1]*len(ids),"token_type_ids":[0]*len(ids)}
        logits=self.session.run(None,{k:np.array([inputs[k]],dtype=np.int64) for k in self.names})[0][0]
        return probability(logits)
    def __call__(self,text):
        if not text.strip():raise ValueError('Empty input')
        return max(self.run(w) for w in windows(self.tokenizer.encode(text).ids))

if __name__=='__main__':
    from huggingface_hub import hf_hub_download
    p=hf_hub_download(PG_REPO,filename="model_fp16.onnx",revision=PG_REV,
                      local_dir=BASE/"optional_weights"/"piguard",token=False)
    pinned(Path(p),PG_SHA)
    print("PIGuard weights verified.")
