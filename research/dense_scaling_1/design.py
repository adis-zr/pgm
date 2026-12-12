"""Outcome-independent DS1 inventory, seal rules, score and comparison."""
import sys, os, hashlib, json, time, itertools, datetime
from pathlib import Path
from fractions import Fraction as F
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
BENCH=REPO/'benchmarks/certified_fields'
sys.path[:0]=[str(BENCH),str(HERE)]
import dense, dense_models, models
from dense import sha, read, utc, success, require
PINS={
'current':'e9824cb98207698694afc7f18f6d258f325c35d7 ecfdef877dfcf4e90a87743c8077f7763f299177 100f5d0f6ad6c63d38629567de6b84d77d6217ea 15e46c603e1cb923e65db76ff15d6508d3e45461'.split(),
'previous':'65fb22985d6adbca9393b437beb84330742b20db 34103c7fa61f7dc3c319b22f6ff30138e928f1fd 3fcca0a90d151b2f0d6d058199a40aa63c817007 8e217320b5cfd9ab85fdcc9f75d1af1f0ddba281'.split()}
PARENT='2ab41dbffd545fa1c8710d39ac1a45a0a31f8e26'
CPU=8
OLD='8c885f8c51e196ae94e59e30d568637a'
LIMITS=dict(epsilon='1/200',delta='1/1000000',seed=1,mode='auto',policy='automatic',memory_mib=3072,
            internal_s=19.5,cold_s=19.5,watchdog_s=20,audit_s=180,probe_s=20,cpu=CPU)
TESTS=['test_fields_accounting.py::test_keep_easy_and_short_requests',
       'test_round22_checkpoints.py::test_killed_phase_names_itself_and_retains_every_previously_checked_row[publication]']
def save(p,x):
    with p.open('xb') as f:
        f.write(x if isinstance(x,bytes) else (json.dumps(x,allow_nan=False,indent=2,sort_keys=True)+'\n').encode())
        f.flush();os.fsync(f.fileno())
    p.chmod(0o444)
def tree(p):
    return {str(x.relative_to(p)):sha(x) for x in sorted(p.rglob('*')) if x.is_file() and '__pycache__' not in x.parts}
def digest(b):
    return hashlib.sha256(b).hexdigest()
def query(n,scope):
    return models.REQUESTS['all'] if scope=='ALL' else models.REQUESTS['site'].replace(b'[57]',('[%d]'%(57*n//64)).encode())
def historical():
    known={}
    for salt in (None,OLD):
        ref=dense_models.inputs(salt)
        copy=models.inputs(salt)
        require(ref==copy,'historical generator')
        for f,b in ref.items():
            if f.endswith('.uai'):
                require(digest(b)==(dense_models.EXPOSED[f[:-4]] if salt is None else digest(copy[f])),'prior hash')
                require(ref[f+'.evid']==b'0 \n','evidence')
            known[f]=digest(b)
    require(query(64,'SINGLE')==dense_models.REQUESTS['site'] and query(64,'ALL')==dense_models.REQUESTS['all'],'original queries')
    require(len({v for f,v in known.items() if f.endswith('.uai')})==10,'old models')
    return known
def paths(row):
    return row['stem']+'.uai',str(row['n'])+'-'+row['scope']+'.json'
def schedule():
    slots=[]
    for i,j,s,t in itertools.product(range(3),range(2),range(2),range(2)):
        n,letter,strength,scope=(32,64,128)[i],'AB'[j],(75,80)[s],('SINGLE','ALL')[t]
        for arm in list(PINS)[::(-1)**(i+j+s+t)]:
            slots.append(dict(slot=f'{len(slots):02}',arm=arm,n=n,key=letter,strength=strength,scope=scope,
                stem=f'{n}-{letter}-{strength}',K=4 if t==0 else 4*n))
    for arm in PINS:
        require(sum(r['K'] for r in slots if r['arm']==arm)==3632,'inventory')
    return slots
def controls():
    rows=[]
    for arm,kind in [('current','public'),('previous','public'),('current','private'),('current','test')]:
        for i,n in enumerate((4,8)):
            rows.append(dict(slot=f'c{len(rows)}',arm=arm,n=n,scope=('SINGLE','ALL')[i],
                         stem='DS1-CONTROL-'+str(n),kind=kind,test=TESTS[i] if kind=='test' else None))
    return rows
def fixtures():
    out={}
    for r in controls()[:2]:
        f,q=paths(r)
        out[f]=models.ladder(r['stem'],10,r['n']);out[f+'.evid']=b'0 \n'
        out[q]=query(r['n'],r['scope'])
    return out
def keys(salt):
    require(len(salt)==32 and set(salt)<=set('0123456789abcdef') and salt not in (OLD,models.SALT),'salt')
    return {a:f'PGM-DENSE-SCALING-1/{salt}/{a}/' for a in 'AB'}
def generate(salt,old):
    out={}; key=keys(salt); seen=set(old.values())
    for r in schedule():
        f,q=paths(r)
        if f not in out:
            b=models.ladder(key[r['key']],r['strength'],r['n'])
            require(digest(b) not in seen,'model collision')
            seen.add(digest(b));out[f]=b;out[f+'.evid']=b'0 \n'
        out[q]=query(r['n'],r['scope'])
    require(len(out)==30,'model count')
    return out

def score(row,run,answer,audit_run,audit):
    """Never convert a local field refusal into a field success."""
    clean=success(run,19.5)
    hard=bool(answer and answer['hard_deadline_respected'] and answer['wall_s']<=19.5)
    checked=bool(audit_run and success(audit_run,180) and audit and audit.get('valid'))
    verified=bool(clean and hard and checked and audit.get('verified'))
    complete=bool(verified and audit['complete'] and answer['outcome']=='COMPLETE' and
                  answer['published']==row['K'] and answer['positive_mass_witness'] is True)
    field=bool(complete and audit['field'] and row['arm']=='current')
    if run['killed']=='memory' or max(run['peak_tree_rss_bytes'],run['single_process_peak_bytes'])>dense.CAP: label='memory'
    elif run['killed']=='deadline' or run['wall_s']>19.5: label='cold deadline'
    elif not clean or not answer: label='process failure'
    elif not checked: label='invalid or incomplete audit'
    elif not hard: label='owned deadline'
    elif field: label='verified field'
    elif complete: label='verified other'
    elif answer['published']: label='verified partial' if verified else 'reported unverified'
    elif 'DEADLINE' in answer['outcome']: label='deadline'
    elif 'MEMORY' in answer['outcome']: label='memory'
    else: label='refusal'
    return dict(classification=label,within_cold=clean,within_owned=hard,checked=checked,
                automatic=complete,field=field,coordinates=audit['verified_rows'] if verified else 0)
def order(lo1,hi1,lo2,hi2):
    # -1 means strength 80 costs more. Only order disjoint intervals or identical points.
    if hi1 is not None and lo2 is not None and hi1<lo2:return -1
    if hi2 is not None and lo1 is not None and hi2<lo1:return 1
    if lo1 is not None and lo1==hi1==lo2==hi2:return 0
    return None
def concord(pred,obs):
    if None in (pred,obs):return 'inconclusive'
    if pred==obs==0:return 'both tie'
    if not obs:return 'observed tie'
    if not pred:return 'predicted tie'
    return 'concordant' if pred==obs else 'reversal'
