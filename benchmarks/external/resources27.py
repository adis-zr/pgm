"""Prespecified resource attribution using ordinary receipts, with no sampler."""
import argparse,json,os,statistics,subprocess,sys,time
from pathlib import Path
from benchmarks.external import closeout22 as B
from benchmarks.external import promedas26 as H
from benchmarks.external import run_query_performance9 as R
from pgm.runtime.cost_receipts import Sequence


def main(a):
    a.out.mkdir(parents=True,exist_ok=False);source=B.source(a.source)
    if a.action=='overhead':
        runs=[]
        for batch in range(6):
            begin=time.perf_counter();cpu=time.process_time()
            for _ in range(1000):
                meter=Sequence('source')
                for phase in ('structure','signed_candidate','alternative_search','finalize',None):meter.advance(phase)
            runs.append(dict(batch=batch+1,iterations=1000,wall_per_sequence_s=(time.perf_counter()-begin)/1000,
                             cpu_per_sequence_s=(time.process_time()-cpu)/1000))
        B.save(a.out/'RESULT.json',dict(source=source,runs=runs,median_wall_s=statistics.median(x['wall_per_sequence_s'] for x in runs),
                                     scope='six snapshots and five adjacent spans, empty work; all receipt allocations included'))
        print(json.dumps(runs),flush=True);return
    cfg=json.loads((a.prior/'FREEZE.json').read_text());byname={t['name']:t for t in cfg['tasks']}
    cases=('Promedus_36--eight','Promedus_25--eight','Promedus_32--single')
    jobs=[]
    for rep in range(96):
        for ci,name in enumerate(cases if rep%6==0 else cases[:1]):
            task_i=next(i for i,t in enumerate(cfg['tasks']) if t['name']==name)
            old=next(j for j in cfg['jobs'] if j['task']==task_i and j['replicate']==1 and j['arm']=='CANDIDATE')
            for arm in (('CANDIDATE','FORCED_BLOCK') if (rep+ci)%2 else ('FORCED_BLOCK','CANDIDATE')):
                jobs.append(dict(id=f'{len(jobs):03d}-{arm}-r{rep+1}',task=task_i,task_name=name,
                                 arm=arm,seed=old['seed'],replicate=rep+1))
    assert len(jobs)==256
    native=B.natives(a.cache)
    B.save(a.out/'FREEZE.json',dict(source=source,natives=native,jobs=jobs,script_sha256=B.sha(__file__),
                                  prior_freeze_sha256=B.sha(a.prior/'FREEZE.json'),diagnostic_only=True,
                                  observation='ordinary resource receipts, no sampling, trace files or profiling'))
    B.PGM=H.PGM;cfg['runtime_python']=sys.executable
    env=dict(os.environ,PYTHONPATH=str(a.source/'src')+':'+str(a.source),PGM_NATIVE_CACHE=str(a.cache),
             OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
    for key in ('PGM_COST_PROFILE','PGM_COST_TRACE_DIR','PGM_RUNTIME_TRACE_DIR'):env.pop(key,None)
    for i,j in enumerate(jobs):
        f=a.out/'cells'/j['id'];f.mkdir(parents=True);task=byname[j['task_name']]
        for key in ('model','evidence'):assert B.sha(task[key])==task[key+'_sha256']
        command=R.command(cfg,task,'MAIN_AUTOMATIC',j['replicate'],f,seed=j['seed'])
        if j['arm']=='FORCED_BLOCK':command=[command[0],'-m','benchmarks.external.force_complete24','--force-backend','block',*command[3:]]
        ledger=f/'RECEIPTS.jsonl'
        sup=[sys.executable,str(a.source/'benchmarks/external/strict_supervisor.py'),'--ledger',str(ledger),
             '--scope','resources27','--job',j['id'],'--timeout','8','--mem-gib','3','--interval','.01',
             '--cwd',str(a.source),'--stdout',str(f/'stdout.log'),'--stderr',str(f/'stderr.log'),'--',*command]
        B.save(f/'LAUNCH.json',dict(command=command,supervisor=sup,source=source))
        with (f/'supervisor.log').open('w') as log:subprocess.run(sup,cwd=a.source,env=env,stdout=log,stderr=log,timeout=15)
        receipt=next(x for x in reversed([json.loads(l) for l in ledger.read_text().splitlines()]) if x['kind']=='RECEIPT')
        row=B.validate(cfg,task,j,f,receipt);row['folder']=str(f)
        with (a.out/'CELLS.jsonl').open('a') as stream:stream.write(json.dumps(row,allow_nan=False)+'\n')
        print(json.dumps(dict(done=i+1,total=len(jobs),task=task['name'],arm=j['arm'],complete=row['complete'],wall_s=row['wall_s'])),flush=True)
    assert B.source(a.source)==source and B.natives(a.cache)==native
    B.save(a.out/'COMPLETE.json',dict(cells=len(jobs),identity_verified=True))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=('overhead','probe'))
    for name in ('out','source','prior','cache'):p.add_argument('--'+name,type=Path,required=True)
    main(p.parse_args())
