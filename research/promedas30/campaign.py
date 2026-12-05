"""Owned plain/counted candidate runs; raw receipts remain independently auditable."""
import argparse
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys


def sha(path): return sha256(Path(path).read_bytes()).hexdigest()
def save(path, obj): Path(path).write_text(json.dumps(obj,indent=2)+'\n')


def check_result(d, task, reference):
    coords = {tuple(q) for q in task['queries']}; rows = d.get('answers', [])
    got = {(r['variable'],r['state']): r for r in rows}
    if len(got) != len(rows) or not got.keys() <= coords: raise ValueError('foreign/duplicate publication')
    if d.get('outcome') == 'COMPLETE' and (got.keys() != coords or not d['positive_mass_witness']):
        raise ValueError('incomplete completion')
    if d['binding'] != {k: task[k] for k in ('model_sha256','evidence_sha256')}:
        raise ValueError('source binding differs')
    truth = {(r['variable'],r['state']):(F(r['lo']),F(r['hi'])) for r in reference['answers']} if reference else {}
    error_upper, conflicts = F(0), []
    for q, r in got.items():
        lo, hi, point = map(F, (r['lo'],r['hi'],r['point']))
        if not 0 <= lo <= point <= hi <= 1 or max(point-lo,hi-point) > F(task['epsilon']):
            raise ValueError('invalid deterministic interval')
        if q in truth:
            x,y=truth[q]
            if max(lo,x)>min(hi,y): conflicts.append(q)
            error_upper=max(error_upper,abs(point-x),abs(point-y))
    if conflicts: raise ValueError('independent interval conflict: '+str(conflicts[:3]))
    work=d.get('work',{})
    if work and work.get('endpoint_operations') != sum(work.get('arithmetic',{}).values()):
        raise ValueError('arithmetic ledger total differs')
    return dict(published=len(got), complete=d.get('outcome')=='COMPLETE',
                independent_point_error_upper=float(error_upper) if truth and got else None,
                independent_point_check=('WITHIN' if error_upper<=F(task['epsilon']) else 'UNRESOLVED') if truth and got else 'NO_PUBLISHED_ROWS')


def observer(folder, receipt):
    starts=list((folder/'work').glob('*.start.json'))
    ends=[p for p in (folder/'work').glob('*.json') if not p.name.endswith('.start.json')]
    if len(starts)!=1 or len(ends)!=1: return dict(complete=False,starts=len(starts),ends=len(ends))
    d=json.loads(ends[0].read_text());vm=0
    for ph in d['phases'].values():
        if ph['vm_instructions'] != sum(ph['opcodes'].values()): raise ValueError('VM partition differs')
        vm += ph['vm_instructions']
    return dict(complete=d.get('terminal') is True and d['pid']==receipt['pid'],vm_instructions=vm,
                c_call_boundaries=d['c_calls'],meter_binary_sha256=d['meter_binary_sha256'],
                phase_vm={k:v['vm_instructions'] for k,v in d['phases'].items()},pid=d['pid'])


def run(a):
    a.out.mkdir(parents=True,exist_ok=False)
    original=json.loads(a.original.read_text());synthetic=json.loads(a.synthetic.read_text())
    tasks=[dict(t,scope='single' if t['x']==1 else 'all') for t in original['tasks'] if t['x'] in (1,t['total_variables'])]
    tasks += synthetic['tasks']
    references={}
    old=json.loads((a.old_reference/'FREEZE.json').read_text())
    for j in old['jobs']:
        t=j['task']
        if j['arm']=='BLOCK' and t['x']==t['total_variables']:
            references[t['model_name']]=a.old_reference/j['id']/'result.json'
    references.update({k:Path(v) for k,v in json.loads((a.new_reference/'INDEX.json').read_text()).items()})
    commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    save(a.out/'FREEZE.json',dict(source=commit,tasks=tasks,timeout=122,memory_gib=3,
          entry='research.promedas30.run',original_sha256=sha(a.original),synthetic_sha256=sha(a.synthetic),
          observer_sitecustomize_sha256=sha(a.meter/'sitecustomize.py'),references={k:dict(path=str(v),sha256=sha(v)) for k,v in references.items()}))
    results=[]
    for i,t in enumerate(tasks):
        name=f'{i:04d}';base=a.out/name;base.mkdir();query=base/'queries.json';save(query,t['queries'])
        pair={};ref=json.loads(references[t['model_name']].read_text())
        if sha(t['model'])!=t['model_sha256'] or sha(t['model']+'.evid')!=t['evidence_sha256']:
            raise ValueError('source changed')
        for variant in (('plain','counted') if i%2==0 else ('counted','plain')):
            folder=base/variant;folder.mkdir();(folder/'work').mkdir()
            env=dict(os.environ,PYTHONPATH=os.pathsep.join((str(a.meter),str(a.root/'src'),str(a.root))),
                     PGM_WORK_SOURCE=str(a.root))
            if variant=='counted':env['PGM_WORK_LEDGER_DIR']=str((folder/'work').resolve())
            else:env.pop('PGM_WORK_LEDGER_DIR',None)
            command=[sys.executable,'-m','research.promedas30.run',t['model'],'--queries',str(query),
                     '--out',str(folder/'result.json'),'--epsilon',t['epsilon']]
            supervisor=[sys.executable,str(a.root/'benchmarks/external/strict_supervisor.py'),
                        '--ledger',str(folder/'RECEIPTS.jsonl'),'--scope','promedas30','--job',name+'-'+variant,
                        '--timeout','122','--mem-gib','3','--interval','.02','--',*command]
            save(folder/'launch.json',dict(command=command,supervisor=supervisor,source=commit))
            with (folder/'stdout.log').open('w') as out,(folder/'stderr.log').open('w') as err:
                proc=subprocess.run(supervisor,cwd=a.root,env=env,stdout=out,stderr=err)
            receipts=[json.loads(x) for x in (folder/'RECEIPTS.jsonl').read_text().splitlines()]
            receipt=[r for r in receipts if r.get('kind')=='RECEIPT'][-1]
            d=json.loads((folder/'result.json').read_text()) if (folder/'result.json').exists() else {}
            if proc.returncode or not d: raise ValueError(f'candidate execution failed: {folder}')
            audit=check_result(d,t,ref)
            audit.update(outcome=d['outcome'],work=d['work'],receipt=receipt,elapsed_s=d['elapsed_s'])
            if variant=='counted':audit['observer']=observer(folder,receipt)
            save(folder/'AUDIT.json',audit);pair[variant]=(audit,d)
        x,y=pair['plain'],pair['counted']
        same=all(x[1].get(k)==y[1].get(k) for k in ('outcome','answers','work','tail_bound','retained_Z','fingerprint'))
        if not same or not y[0]['observer']['complete']:raise ValueError('candidate observer parity/accounting failed')
        r=dict(id=name,task=t['name'],model=t['model_name'],panel=t['panel'],scope=t['scope'],x=t['x'],
               roots=t.get('roots'),strength=t.get('strength'),expected=len(t['queries']),parity=same,**y[0])
        results.append(r)
        with (a.out/'CELLS.jsonl').open('a') as f:f.write(json.dumps(r)+'\n')
        print(json.dumps({k:r[k] for k in ('id','task','outcome','published','parity')}),flush=True)
    save(a.out/'WORK.json',results)
    summary=dict(cells=len(results),complete=sum(r['complete'] for r in results),
        outcomes=dict(Counter(r['outcome'] for r in results)),parity=sum(r['parity'] for r in results),
        accounting=sum(r['observer']['complete'] for r in results))
    save(a.out/'SUMMARY.json',summary);print(json.dumps(summary),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('original','synthetic','old-reference','new-reference','meter','root','out'):
        p.add_argument('--'+name,type=Path,required=True)
    run(p.parse_args())
