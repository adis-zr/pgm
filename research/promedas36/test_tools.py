from fractions import Fraction as F
from pathlib import Path
import importlib.util
import json
import os
import subprocess
import sys
import time
import pytest
from .generate import make,write_model,digest
from .reference import parse,exact_raw,bounded,geometric_lower
from .predict import prediction
from .common import read

@pytest.mark.parametrize('R',[6,8])
@pytest.mark.parametrize('profile',list('ABCD'))
def test_original_table_reference_and_generator(tmp_path,R,profile):
    fac,ev,s,qs=make(R,profile);p=tmp_path/'model.uai';write_model(p,fac,ev,s['n']);m=parse(p)
    assert sum(m['priors'][i] for i in s['ordinary'])==F(s['ordinary_mean'])
    assert len(qs['FOCUSED'])==8 and len(set(map(tuple,qs['FOCUSED'])))==8
    for c,expected in zip(m['chains'],s['chains']):
        assert c['order']==expected['order']
        assert {str(k):str(v) for k,v in c['theta'].items()}==expected['theta']
        assert c['leak']==F(expected['leak'])
    z,truth=exact_raw(m);r=bounded(m,s['drivers']);assert r['outcome']=='ENCLOSED'
    assert len(r['answers'])==len(qs['ALL'])
    for row in r['answers']:
        value=truth[row['variable']];value=value if row['state'] else 1-value
        assert F(row['lo'])<=value<=F(row['hi'])

@pytest.mark.parametrize('R',[32,64,96,128])
def test_shared_draws_and_support(R):
    models={p:make(R,p)[2] for p in 'ABCD'}
    for profile in 'BD':
        assert models[profile]['weights']==models['A']['weights']
        for a,b in zip(models['A']['chains'],models[profile]['chains']):
            assert a['order']==b['order'] and a['leak']==b['leak']
            assert {r:x for r,x in a['theta'].items() if r!='0'}=={r:x for r,x in b['theta'].items() if r!='0'}
    c=models['C']
    assert all(sum(i in x['order'] for x in c['chains'])==R//2 for i in c['ordinary'])
    assert [sum(i in x['order'] for x in c['chains']) for i in c['drivers']]==[R//2,R//2]

def test_quotes_match_frozen_source_without_inference():
    from pgm.model.uai import read_uai
    from pgm.algorithms.promedas.rare_causes import recognize,compile_query
    from pgm.algorithms.promedas.plan import quotes
    inv=read(Path(os.environ['FM36_OUT'])/'INVENTORY.json')
    for t in inv['tasks']:
        pred=prediction(t);m,_=read_uai(t['model']);f=recognize(m);q=compile_query(f,t['queries']);_,qs=quotes(f,q,2<<30)
        assert pred['precision_bits']==q.precision and pred['B']==q.endpoint_operation_bound
        for v in qs:
            assert pred['quotes'][v.method]['endpoints']==v.endpoints
            assert pred['quotes'][v.method]['workspace_bytes']==v.workspace_bytes

def test_geometric_bound_exact():
    for vals in ([F(1,2),F(3,4),F(7,8)],[F(1,2048)]*128):
        g=geometric_lower(vals);prod=F(1)
        for x in vals:prod*=x
        assert g**len(vals)<=prod<(g+F(1,2**64))**len(vals)

def test_installed_smoke_against_independent_exact():
    out=Path(os.environ['FM36_OUT']);raw=read(out/'setup/smoke2-result.json');ref=read(out/'preflight/A006.json')
    assert raw['outcome']=='COMPLETE' and raw['hard_deadline_respected']
    assert raw['installation']['research_unavailable'] and raw['installation']['benchmarks_unavailable']
    assert raw['binding']==ref['binding']
    for row in raw['answers']:
        true=F(ref['exact_answers'][str(row['variable'])]);true=true if row['state'] else 1-true
        assert F(row['lo'])<=true<=F(row['hi']) and abs(F(row['point'])-true)<=F(1,200)

def test_supervisor_closes_killed_descendant(tmp_path):
    out=Path(os.environ['FM36_OUT']);owned=tmp_path/'receipt.jsonl'
    command=[str(out/'candidate-wheel/bin/python'),str(out/'runner/strict_supervisor.py'),
             '--ledger',str(owned),'--scope','fm36-preflight','--job','kill-tree','--timeout','.25','--mem-gib','3','--interval','.02','--',
             sys.executable,'-c','import subprocess,sys,time;subprocess.Popen([sys.executable,"-c","import time;time.sleep(20)"]);time.sleep(20)']
    p=subprocess.run(command,timeout=3,capture_output=True,text=True)
    rows=[json.loads(l) for l in owned.read_text().splitlines()];r=[x for x in rows if x['kind']=='RECEIPT'][-1]
    assert not r['natural_completion'] and r['group_empty_at_receipt'] and not r['cleanup_unresolved']

