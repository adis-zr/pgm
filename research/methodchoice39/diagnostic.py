"""Calibration only. The accepted installed planner builds both admitted descriptions.
Inject one ordinary structural instruction before the normal validate/bind/execute boundary.
"""
import time
start=time.monotonic()
import sys,json,hashlib,importlib.util
from pathlib import Path
import pgm
task,inputs,out,installed=map(Path,sys.argv[1:])
j=json.loads(task.read_text())
assert j['arm']=='calibration' and j['force'] in ('stream','support')
assert Path(pgm.__file__).resolve().parent==installed
assert not any(importlib.util.find_spec(k) for k in ('research','benchmarks'))
model=inputs/j['model'];q=inputs/j['query'];queries=json.loads(q.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(q)==j['query_sha256'] and len(queries)==j['requested']
assert {'model_sha256':sha(model),'evidence_sha256':sha(Path(str(model)+'.evid'))}==j['binding']
before=time.monotonic()
from pgm.policies import automatic
from pgm.runtime.deadlines import publication_reserve
ordinary=automatic.candidates
def select(meta,request,remaining):
    then=time.monotonic()
    choices=ordinary(meta,request,remaining)
    stream=choices[0]
    assert stream['structural_route']=='stream' and meta['hard_zero_entries']==0
    assert not meta['pairwise_forest'] and meta['binary_pairwise_bipartite'] and meta['stream_native_admissible']
    rem=remaining-(time.monotonic()-then)
    native=automatic._admitted_identity(meta,request,rem)
    assert native is not None
    projection=(stream.get('configuration') or {}).get('query_stream_forecast')
    units=projection['projected_scheduling_units'] if projection else sum((1<<m)*(m+n) for m,n in meta['bipartition_sizes'])
    assert units<=automatic._compute_share(rem)*automatic.NATIVE_ROWS_PER_SECOND
    contract=dict(backend='structural',structural_route='support',allowance_fraction=1.,
        reason='diagnostic only: admitted compiled identity',
        configuration=dict(native_exact=dict(identity=native,support_scout=False,scout_seconds=0.,
            rows_per_second=automatic.NATIVE_ROWS_PER_SECOND,source_dag_fallback=False)))
    meta['calibration_paid_s']=request.budget-publication_reserve(request.budget)-remaining+time.monotonic()-then
    return [stream if j['force']=='stream' else contract]
automatic.candidates=select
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
