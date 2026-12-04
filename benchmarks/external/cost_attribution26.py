"""Frozen, finite diagnostics; none of their elapsed times replace scored timing."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from benchmarks.external import closeout22 as B
from benchmarks.external import promedas25 as H
from benchmarks.external import run_query_performance9 as R

CASES=('Promedus_14--all','Promedus_19--all','Promedus_11--all',
       'Promedus_18--single','Promedus_26--single','Promedus_32--single')
save=B.save


def controls(a,env):
    code='''import gc,time
from pgm.runtime.observations import emit
emit('control.cpu.begin');until=time.process_time()+.1
while time.process_time()<until:
 x=sum(i*i for i in range(256))
emit('control.cpu.end')
emit('control.wait.begin');time.sleep(.1);emit('control.wait.end')
emit('control.gc.begin')
cycles=[]
for i in range(20000):
 x=[];x.append(x);cycles.append(x)
del x,cycles
gc.collect()
emit('control.gc.end')
'''
    folder=a.out/'trace';folder.mkdir();env=dict(env,PGM_COST_TRACE_DIR=str(folder))
    subprocess.run([sys.executable,'-c',code],env=env,check=True,timeout=5)
    traces=[json.loads(p.read_text()) for p in folder.glob('*.json')];assert len(traces)==1
    trace=traces[0];events={x['event']:x for x in trace['events']};spans={}
    for phase in ('cpu','wait','gc'):
        start,end=(events['control.'+phase+'.'+x] for x in ('begin','end'))
        spans[phase]={k:end[k]-start[k] for k in ('wall_s','cpu_s','allocated_blocks')}
    assert spans['cpu']['cpu_s']>=.09 and spans['wait']['wall_s']>=.09
    assert spans['wait']['cpu_s']<.04 and trace['collections'] and trace['samples'] and not trace['truncated']
    save(a.out/'CONTROL.json',dict(spans=spans,samples=len(trace['samples']),collections=len(trace['collections']),passed=True))
    print('CPU, waiting, collection and stack-sample controls passed',flush=True)


def replay(a,task,result,folder,env):
    attempt=result['attempts'][0]
    choice={k:attempt[k] for k in ('allowance_fraction','backend','configuration','planning_evidence','reason','structural_route')}
    body=json.dumps(dict(schema='pgm.execution-plan/1',problem=attempt['expected_problem'],
        policy='automatic',instruction=choice),sort_keys=True,separators=(',',':'),allow_nan=False)
    fp=hashlib.sha256(body.encode()).hexdigest();assert fp==attempt['execution_plan_fingerprint']
    plan=json.dumps(dict(body=body,fingerprint=fp),sort_keys=True,separators=(',',':'))
    deadline=time.monotonic()+30
    command=[sys.executable,'-m','pgm.backends.worker','--backend',attempt['backend'],
        '--structural-route',attempt['structural_route'],'--policy','automatic','--input',task['model'],
        '--output',str(folder/'result.json'),'--deadline',repr(deadline),'--epsilon',task['epsilon'],
        '--delta',attempt['delta'],'--request-delta',task['delta'],'--seed',str(result['seed']),
        '--memory-mib','3072','--mode',task['mode'],'--configuration',json.dumps(attempt['configuration']),
        '--execution-plan',plan,'--expected-binding',json.dumps(result['binding']),
        '--expected-problem',attempt['expected_problem'],'--attempt-nonce','a'*32]
    if task['queries'] is not None:command+=['--queries',json.dumps(task['queries'])]
    sup=[sys.executable,'-m','pgm.supervision','--ledger',str(folder/'RECEIPTS.jsonl'),
        '--scope','fixed-profile26','--job',folder.name,'--timeout','30','--interval','.01',
        '--deadline-monotonic',repr(deadline),'--',*command]
    save(folder/'PLAN.json',dict(body=json.loads(body),fingerprint=fp))
    save(folder/'LAUNCH.json',dict(command=command,supervisor=sup))
    with (folder/'stderr.log').open('w') as err:
        p=subprocess.run(sup,env=dict(env,PGM_COST_PROFILE='1'),stdout=subprocess.PIPE,stderr=err,timeout=35)
    assert p.returncode==0,folder
    checked=json.loads((folder/'result.json').read_text());fields=('var','state','lo','hi','point','guarantee')
    rows=lambda x:sorted(tuple(y[k] for k in fields) for y in x['answers'] if y['guarantee']!='NOT_PUBLISHED')
    assert checked['outcome']=='COMPLETE' and rows(checked)==rows(result)
    assert checked['execution_plan_fingerprint']==fp
    return dict(complete=True,answers_identical=True,instruction_fingerprint=fp)


def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=('controls','observer','paired','aa','fixed'))
    for name in ('out','prior','inventory','source','cache'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    cfg=json.loads((a.prior/'FREEZE.json').read_text());inventory=json.loads(a.inventory.read_text())
    tasks={t['name']:t for t in inventory['tasks']};source=B.source(a.source)
    probe=a.source/'benchmarks/external/probe26'
    env=dict(os.environ,PYTHONPATH=str(probe)+':'+str(a.source/'src')+':'+str(a.source),
        PGM_NATIVE_CACHE=str(a.cache),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
    env.pop('PGM_RUNTIME_TRACE_DIR',None);env.pop('PGM_COST_PROFILE',None);env.pop('PGM_COST_TRACE_DIR',None)
    jobs=[]
    if a.mode=='observer':cases=(CASES[0],CASES[-1]);reps=4;variants=('PLAIN','OBSERVED')
    elif a.mode=='paired':cases=CASES;reps=8;variants=('AUTO','FORCED')
    elif a.mode=='aa':cases=CASES[:3];reps=4;variants=('FORCED_A','FORCED_B')
    elif a.mode=='fixed':cases=CASES[:3];reps=2;variants=('PROFILE',)
    else:cases=();reps=0;variants=()
    for rep in range(reps):
        for i,name in enumerate(cases):
            order=variants if (rep+i)%2 else tuple(reversed(variants))
            task_i=next(i for i,t in enumerate(cfg['tasks']) if t['name']==name)
            old=next(j for j in cfg['jobs'] if j['task']==task_i and j['replicate']==1 and j['arm']=='CANDIDATE')
            for variant in order:
                jobs.append(dict(id=f'{len(jobs):03d}-{variant}-r{rep}',task=task_i,task_name=name,
                    arm='CANDIDATE' if variant in ('AUTO','PROFILE') else 'FORCED_BLOCK',variant=variant,
                    seed=old['seed'],replicate=rep+1,prior_job=old['id']))
    save(a.out/'FREEZE.json',dict(mode=a.mode,source=source,natives=B.natives(a.cache),jobs=jobs,
        script_sha256=B.sha(__file__),probe={p.name:B.sha(p) for p in probe.glob('*.py')},
        prior_freeze_sha256=B.sha(a.prior/'FREEZE.json'),diagnostic_only=True))
    if a.mode=='controls':return controls(a,env)
    B.PGM=H.PGM;cfg['runtime_python']=sys.executable;records=[]
    for i,job in enumerate(jobs):
        folder=a.out/'cells'/job['id'];folder.mkdir(parents=True);task=tasks[job['task_name']]
        current=dict(env)
        if job['variant']!='PLAIN':
            (folder/'trace').mkdir();current['PGM_COST_TRACE_DIR']=str(folder/'trace')
        for key in ('model','evidence'):assert B.sha(task[key])==task[key+'_sha256']
        if a.mode=='fixed':
            result=json.loads((a.prior/'cells'/job['prior_job']/'result.json').read_text())
            row=replay(a,task,result,folder,current)
        else:
            command=R.command(cfg,task,'MAIN_AUTOMATIC',job['replicate'],folder,seed=job['seed'])
            if job['arm']=='FORCED_BLOCK':
                command=[command[0],'-m','benchmarks.external.force_complete24','--force-backend','block',*command[3:]]
            receipts=folder/'RECEIPTS.jsonl'
            sup=[sys.executable,str(a.source/'benchmarks/external/strict_supervisor.py'),
                '--ledger',str(receipts),'--scope','cost-attribution26','--job',job['id'],
                '--timeout',str(task['outer_seconds']),'--mem-gib','3','--interval','.01',
                '--cwd',str(a.source),'--stdout',str(folder/'stdout.log'),'--stderr',str(folder/'stderr.log'),'--',*command]
            save(folder/'LAUNCH.json',dict(command=command,supervisor=sup,source=source))
            with (folder/'supervisor.log').open('w') as log:
                subprocess.run(sup,cwd=a.source,env=current,stdout=log,stderr=log,timeout=15)
            receipt=next(x for x in reversed([json.loads(x) for x in receipts.read_text().splitlines()]) if x['kind']=='RECEIPT')
            row=B.validate(cfg,task,job,folder,receipt)
        row.update(variant=job['variant'],case=job['task_name'],repetition=job['replicate'],folder=str(folder))
        records.append(row)
        with (a.out/'CELLS.jsonl').open('a') as stream:stream.write(json.dumps(row,allow_nan=False)+'\n')
        print(i+1,len(jobs),job['variant'],job['task_name'],row['complete'],round(row.get('wall_s',0),4),flush=True)
    assert B.source(a.source)==source
    save(a.out/'COMPLETE.json',dict(cells=len(records),complete=sum(x['complete'] for x in records),identity_verified=True))


if __name__=='__main__':main()
