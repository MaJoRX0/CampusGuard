"""Free-form generation over the existing pinned inference adapter. No output grammar."""
import time
import ctypes as ct
from followup.engine import Native,I
from openqa.app import OPTIONS
from openqa.engine import Generator as Standard


class Extended(Standard):
    def generate(self,msgs):
        try:
            return super().generate(msgs)
        except ValueError as ex:
            if not str(ex).startswith("Prompt outside the native batch budget (-"):raise
        return self.long_prompt(msgs)

    def long_prompt(self,msgs):
        start=time.perf_counter()
        req={"messages":msgs,"options":OPTIONS,"model":self.model}
        seed=OPTIONS["seed"]
        prompt=''.join('<|im_start|>'+m['role']+'\n'+m['content']+'<|im_end|>\n' for m in req['messages'])+'<|im_start|>assistant\n'
        raw_prompt=prompt.encode()
        budget=OPTIONS['num_ctx']-OPTIONS['num_predict']
        tokens=(I*budget)()
        nt=self.tokenize(self.vocab,raw_prompt,len(raw_prompt),tokens,budget,False,True)
        if not 1<=nt<=budget:raise ValueError(f'Prompt exceeds context capacity ({nt})')
        self.memory_clear(self.mem,True)
        # The pinned context has 4096 slots and n_batch=1024. Preserve order and KV state.
        start_at=0
        while nt-start_at>1024:
            block=(I*1024)(*tokens[start_at:start_at+1024])
            if self.decode(self.ctx,self.batch_get_one(block,1024))!=0:raise RuntimeError("Prefix decode failed")
            start_at+=1024
        tokens=(I*1024)(*tokens[start_at:nt])
        sm=self.sampler_chain_init(True)
        def add(s):
            if not s:raise RuntimeError("Sampler construction failed")
            self.sampler_chain_add(sm,s)
        try:
            add(self.sampler_init_top_k(40));add(self.sampler_init_top_p(.9,1))
            add(self.sampler_init_temp(req["options"]["temperature"]));add(self.sampler_init_dist(seed))
            pieces=[];buf=ct.create_string_buffer(512)
            n=nt-start_at
            for counter in range(req['options']['num_predict']):
                if self.decode(self.ctx,self.batch_get_one(tokens,n))!=0:raise RuntimeError("Decoder failure")
                t=self.sampler_sample(sm,self.ctx,-1)
                if self.vocab_is_eog(self.vocab,t):break
                size=self.token_to_piece(self.vocab,t,buf,512,0,False)
                if size<0:raise RuntimeError("Oversized token")
                pieces.append(buf.raw[:size])
                tokens[0]=t;n=1
            truncated=len(pieces)==OPTIONS["num_predict"]
            raw=b''.join(pieces).decode()
            return dict(truncated=truncated,raw=raw,ms=round((time.perf_counter()-start)*1000,3),
                    tokens_in=nt,tokens_out=len(pieces),engine_ns=None,load_ns=None)
        finally:self.sampler_free(sm)
