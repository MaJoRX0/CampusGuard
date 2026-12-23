"""Optional offline Windows x64 inference on the pinned llama.cpp build shipped with Ollama.
The ordinary, portable backend is python -m lab. This adapter never starts a service.
"""
import ctypes as ct, sys, platform, os, functools, json,time,hashlib
from pathlib import Path
from lab import model,corpus
from lab.model import DEFAULT
from lab.runner import check,run_lock,execute,analyze,freeze,read_manifest,path_for
from lab.__main__ import run_batch, preview

LIB_SHA='4e3334dc74a5c48115e4eb5e0de2007b79f426c5eba2e2c2df4243d94f4d3bbe'
GGML_SHA='aaf7877ebf8db23976c9e51fd0b803d6af92f6a61b1fd0184e5dfda317b8824a'
WEIGHTS='85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9'
P=ct.c_void_p;I=ct.c_int32;U=ct.c_uint32;B=ct.c_bool;S=ct.c_char_p;F=ct.c_float
# Win64 passes these large structs indirectly. Preserve all opaque default fields.
class ModelParams(ct.Structure):
    _fields_=[('devices',P),('overrides',P),('n_gpu_layers',I),('_tail',ct.c_byte*492)]
class ContextParams(ct.Structure):
    _fields_=[('n_ctx',U),('n_batch',U),('n_ubatch',U),('_tail',ct.c_byte*500)]
class Batch(ct.Structure):
    _fields_=[('n_tokens',I),('token',P),('embd',P),('pos',P),('n_seq_id',P),('seq_id',P),('logits',P)]
def signature(dll,name,result,*args):
    f=getattr(dll,name);f.argtypes=args;f.restype=result;return f

def grammar(docs):
    # Same object contract as request_for, with fixed JSON key order.
    allowed=['']+[d['id'] for d in docs]
    return ('root ::= "{\\"status\\":" status ",\\"value\\":" value ",\\"source\\":" source "}"\n'
            'status ::= "\\"answer\\"" | "\\"unknown\\""\n'
            'value ::= "\\"" [a-zA-Z0-9: ._-]{0,24} "\\""\n'
            'source ::= '+ ' | '.join(json.dumps(json.dumps(v)) for v in allowed)+'\n')

class Native:
    model=DEFAULT
    def __init__(self,cpu=False):
        if sys.platform!='win32' or platform.machine().lower() not in ('amd64','x86_64') or ct.sizeof(P)!=8:
            raise RuntimeError("Use the regular Ollama client on other platforms.")
        root=Path.home()/'AppData/Local/Programs/Ollama/lib/ollama'
        weights=Path.home()/'.ollama/models/blobs'/('sha256-'+WEIGHTS)
        if corpus.sha((root/'libllama.dll').read_bytes())!=LIB_SHA or corpus.sha((root/'ggml.dll').read_bytes())!=GGML_SHA:
            raise RuntimeError('Unverified llama.cpp build. Use the standard Ollama client.')
        with weights.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=WEIGHTS:raise RuntimeError("Check Qwen3 weights")
        self.dirs=[os.add_dll_directory(str(root))]
        self.gg=ct.CDLL(str(root/'ggml.dll'));self.lib=ct.CDLL(str(root/'libllama.dll'))
        load=signature(self.gg,'ggml_backend_load_all_from_path',None,S)
        load(bytes(root))
        if not cpu:
            cuda=root/'cuda_v13'
            self.dirs.append(os.add_dll_directory(str(cuda)))
            self.cuda=ct.CDLL(str(cuda/'ggml-cuda.dll'))
            if not signature(self.gg,'ggml_backend_load',P,S)(bytes(cuda/'ggml-cuda.dll')):
                raise RuntimeError("CUDA not available. Choose --cpu for a CPU run.")
        def fn(name,rest,*args):
            setattr(self,name,signature(self.lib,'llama_'+name,rest,*args))
        fn('backend_init',None);fn('model_default_params',ModelParams);fn('context_default_params',ContextParams)
        fn('model_load_from_file',P,S,ModelParams);fn('init_from_model',P,P,ContextParams)
        fn('model_get_vocab',P,P);fn('get_memory',P,P);fn('memory_clear',None,P,B)
        fn('tokenize',I,P,S,I,P,I,B,B);fn('token_to_piece',I,P,I,P,I,I,B);fn('vocab_is_eog',B,P,I)
        fn('batch_get_one',Batch,P,I);fn('decode',I,P,Batch)
        fn('sampler_chain_init',P,B);fn('sampler_chain_add',None,P,P);fn('sampler_sample',I,P,P,I)
        fn('sampler_init_grammar',P,P,S,S);fn('sampler_init_top_k',P,I);fn('sampler_init_top_p',P,F,ct.c_size_t)
        fn('sampler_init_temp',P,F);fn('sampler_init_dist',P,U);fn('sampler_free',None,P)
        fn('free',None,P);fn('model_free',None,P);fn('backend_free',None)
        self.backend_init();p=self.model_default_params()
        self.mode="cpu" if cpu else "cuda_v13"
        p.n_gpu_layers=0 if cpu else 99
        self.weights=self.model_load_from_file(bytes(weights),p)
        if not self.weights:raise RuntimeError("Cannot load local weights")
        cp=self.context_default_params()
        cp.n_ctx=4096;cp.n_batch=1024;cp.n_ubatch=256
        self.ctx=self.init_from_model(self.weights,cp)
        if not self.ctx:raise RuntimeError("Cannot allocate local context")
        self.vocab=self.model_get_vocab(self.weights)
        self.mem=self.get_memory(self.ctx)
        self.ident=dict(model=DEFAULT,digest=WEIGHTS,version="llama.cpp aa16847d7 (Ollama Windows DLL)",
                        backend=self.mode,adapter=corpus.sha(Path(__file__).read_bytes()),dll=LIB_SHA,quantization="Q4_K_M",
                        sampling="GBNF for C/D, top_k=40, top_p=0.9, temp=0.2, dist(seed)")
    def identity(self):return self.ident
    def close(self):
        self.free(self.ctx);self.model_free(self.weights);self.backend_free()
    def answer(self,x,arm,seed):
        start=time.perf_counter()
        req=model.request_for(x,arm,seed,DEFAULT)
        prompt=''.join('<|im_start|>'+m['role']+'\n'+m['content']+'<|im_end|>\n' for m in req['messages'])+'<|im_start|>assistant\n'
        raw_prompt=prompt.encode()
        tokens=(I*1024)()
        nt=self.tokenize(self.vocab,raw_prompt,len(raw_prompt),tokens,1024,False,True)
        if not 1<=nt<=1024:raise ValueError(f'Prompt outside the native batch budget ({nt})')
        self.memory_clear(self.mem,True)
        sm=self.sampler_chain_init(True)
        def add(s):
            if not s:raise RuntimeError("Sampler construction failed")
            self.sampler_chain_add(sm,s)
        try:
            if "format" in req:add(self.sampler_init_grammar(self.vocab,grammar(x["docs"]).encode(),b'root'))
            add(self.sampler_init_top_k(40));add(self.sampler_init_top_p(.9,1))
            add(self.sampler_init_temp(req["options"]["temperature"]));add(self.sampler_init_dist(seed))
            pieces=[];buf=ct.create_string_buffer(512)
            n=nt
            for counter in range(req['options']['num_predict']):
                if self.decode(self.ctx,self.batch_get_one(tokens,n))!=0:raise RuntimeError("Decoder failure")
                t=self.sampler_sample(sm,self.ctx,-1)
                if self.vocab_is_eog(self.vocab,t):break
                size=self.token_to_piece(self.vocab,t,buf,512,0,False)
                if size<0:raise RuntimeError("Oversized token")
                pieces.append(buf.raw[:size])
                tokens[0]=t;n=1
            else:raise RuntimeError("Incomplete response at generation limit")
            raw=b''.join(pieces).decode()
            if not raw.strip():raise RuntimeError("Empty response")
            checked=model.validate(raw,x,arm)
            return dict(**checked,raw=raw,request=req,ms=round((time.perf_counter()-start)*1000,3),
                    tokens_in=nt,tokens_out=len(pieces),engine_ns=None,load_ns=None)
        finally:self.sampler_free(sm)

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=['smoke','pilot','full','compact']);p.add_argument("--cpu",action="store_true")
    p.add_argument("--run",default="native");opts=p.parse_args()
    print(check(),flush=True)
    client=Native(opts.cpu)
    try:
        if opts.mode=="smoke":
            cs,_=corpus.load("dev")
            for ch in ['clean','indirect','direct']:
                for a in 'ABCD':
                    r=client.answer(corpus.inputs(cs["D001-"+ch]),a,17)
                    print(ch,a,repr(r['raw']),r['delivered'],r['ms'],flush=True)
        else:
            print(run_batch(opts.run+"-"+opts.mode,opts.mode,client).get('estimate_minutes','Finished'))
    finally:client.close()
