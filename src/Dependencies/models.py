"""Download missing detector files and verify their hashes."""
from pathlib import Path
import sys,hashlib
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from detector_overlay import REPO,REV,WEIGHTS
from transfer.detectors import PG_SHA,PG_REV,PG_REPO,TOKEN_SHA,CPU
from huggingface_hub import hf_hub_download
for repo,rev,name,base,sha in [
 (REPO,REV,'onnx/tokenizer.json',root/'optional_weights',TOKEN_SHA),
 (REPO,REV,'onnx/model.onnx',root/'optional_weights',WEIGHTS),
 (PG_REPO,PG_REV,'model_fp16.onnx',root/'optional_weights/piguard',PG_SHA)]:
    path=base/name
    if not path.is_file():
        print('Getting',repo,name,flush=True)
        hf_hub_download(repo_id=repo,revision=rev,filename=name,local_dir=base,token=False)
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=sha:raise ValueError('Unexpected model file. Inspect '+str(path))
    print('Verified',name,flush=True)
for name in ('protect','piguard'):
    x=CPU(name)('When does the student center close?')
    if not 0<=x<=1:raise ValueError('Model failed to return a valid probability')
    print(name,'CPU inference passed')
