"""Ordinary installed public call. No observer, checker, oracle or alternate plan in this process."""
import time
start=time.monotonic()
import sys,os,hashlib,importlib.util,json
from pathlib import Path
import pgm
task,inputs,out,installed=map(Path,sys.argv[1:]);j=json.loads(task.read_text())
assert Path(pgm.__file__).resolve().parent==installed
assert all(importlib.util.find_spec(k) is None for k in ('research','benchmarks'))
model=inputs/j['model'];q=inputs/j['query'];queries=json.loads(q.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(q)==j['query_sha256'] and len(queries)==j['requested']
assert {'model_sha256':sha(model),'evidence_sha256':sha(Path(str(model)+'.evid'))}==j['binding']
before=time.monotonic()
res=pgm.infer(str(model),budget=j['inner'],memory_mib=j['memory_mib'],epsilon=j['epsilon'],
              delta=j['delta'],mode=j['mode'],seed=j['seed'],queries=queries)
returned=time.monotonic();d=res.to_dict();copied=time.monotonic()
out.write_text(json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n')
written=time.monotonic()
loaded={name:str(mod.__file__) for name,mod in sys.modules.copy().items()
        if (name=='pgm' or name.startswith('pgm.')) and getattr(mod,'__file__',None)}
assert all(Path(p).resolve().is_relative_to(installed) for p in loaded.values())
meta=dict(complete=res.complete,policy=res.policy,installation=pgm.__file__,pgm_imports=loaded,
    no_research_import=True,script_start=start,api_start=before,api_return=returned,output_written=written,
    pre_api_s=before-start,api_call_s=returned-before,copy_s=copied-returned,serialization_s=written-copied)
(out.parent/'probe.json').write_text(json.dumps(meta,indent=2)+'\n')
print(j['id'],res.outcome,d['published'],d['wall_s'])
