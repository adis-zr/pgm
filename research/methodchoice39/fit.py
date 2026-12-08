"""One frozen nonnegative phase fit on the eight calibration receipts only."""
import sys,json,hashlib
from pathlib import Path as P
from scipy.optimize import nnls
import numpy as np
here=P(__file__).resolve().parent; repo=here.parents[1]; doc=repo/'documentation/methodchoice39'; root=repo.parent/'evidence'
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    groups={}; records=[]
    def add(k,x,y):
        assert y>=0 and np.isfinite(y)
        groups.setdefault(k,[]).append(dict(job=j['id'],x=x,y_s=y))
    assert not (doc/'FIT.json').exists()
    for j in read(doc/'INVENTORY.json')['calibration']:
        f=root/'runs'/j['id'];d=read(f/'result.json');a,=d['attempts']; w,=read(f/'work.json')
        assert read(f/'terminal.json')['status']=='COMPLETED' and read(f/'validation.json')['status']=='VALIDATED'
        assert read(f/'validation.json')['api_in_time'] and read(f/'validation.json')['complete']
        m=d['planning']; E=m['source_entries']; Q=j['requested']; U=m['query_contract']['requested_variables']
        t=a['worker_timings']; p=d['phase_timings']; adapter=t['adapter_s']; route=j['force']
        assert d['outcome']=='COMPLETE' and a['structural_route']==route
        if route=='support':
            v=w['schedule']; units=v['forward']+v['reverse']; kernel=w['phase_s']['kernel_s']
        else:
            units=sum(c['global_ops']+c['omitted_tree_mults']+c['recovery_ops'] for c in w['components'])
            kernel=sum(c['phase_s']['execution_s'] for c in w['components'])
        io=sum(t[k] for k in ('query_transport_s','query_problem_s','checkpoint_s','normalization_s'))+p['publication_s']
        add('api_shell',[1],read(f/'probe.json')['api_call_s']-d['wall_s'])
        add('startup_plan_cleanup',[1],d['wall_s']-m['calibration_paid_s']-adapter-t['source_parse_s']-io)
        add('worker_parse',[1,E],t['source_parse_s'])
        add('transport_check_output',[1,Q],io)
        add(route+'_host',[1,E,U],adapter-kernel)
        add(route+'_kernel',[units],kernel)
        records.append(dict(id=j['id'],result_sha256=sha(f/'result.json'),work_sha256=sha(f/'work.json'),probe_sha256=sha(f/'probe.json')))
    coef={}
    for k,rows in groups.items():
        x=np.array([r['x'] for r in rows],dtype=float);y=np.array([r['y_s'] for r in rows])
        assert np.linalg.matrix_rank(x)==x.shape[1]
        b,res=nnls(x,y); assert all(np.isfinite(b)) and sum(b)>0
        coef[k]=b.tolist()
        for r,p in zip(rows,x@b):r.update(fit_s=float(p),error_s=float(p-r['y_s']))
    fit=dict(schema='pgm.pairwise-cost/1',method='scipy.optimize.nnls per disjoint phase, no weights',coefficients=coef,diagnostic_sha256=sha(here/'diagnostic.py'),observations=groups,receipts=records)
    path=doc/'FIT.json';path.write_text(json.dumps(fit,indent=2,sort_keys=True)+'\n')
    out=repo/'src/pgm/planning/pairwise_rates.py'
    out.write_text('"""Seconds per feature. Generated once by research/methodchoice39/fit.py."""\n'
        +f'CALIBRATION = "{sha(path)}"\nRATES = {{\n'+''.join(f'    "{k}": {v!r},\n' for k,v in sorted(coef.items()))+'}\n')
    print(out.read_text())
if __name__=='__main__':main()
