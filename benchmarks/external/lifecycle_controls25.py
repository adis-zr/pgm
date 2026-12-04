"""Known delays in real worker/supervisor phases; diagnostic controls only."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

PHASES = ('baseline','startup','compute','serialization','write','exit','observation')


def child(a):
    from pgm.runtime import observations as o
    def delay(label):
        o.emit('injected.'+label+'.begin'); time.sleep(.12); o.emit('injected.'+label+'.end')
    if a.phase == 'startup': delay('startup')
    if a.phase == 'exit':
        import atexit
        atexit.register(delay,'exit')
    from pgm.backends import worker
    from pgm.validation import publication
    def adapter(bound, context):
        if a.phase == 'compute': delay('compute')
        return dict(outcome='COMPLETE',binding=bound.binding,positive_mass_witness=True,
            answers=[dict(var=0,state=s,lo=v,hi=v,point=v,guarantee='EXACT') for s,v in [(0,'1/3'),(1,'2/3')]])
    worker.BACKENDS['block']=adapter
    if a.phase == 'serialization':
        original=publication.suppressed
        def suppressed(*args,**kw):
            delay('serialization'); return original(*args,**kw)
        publication.suppressed=suppressed
    if a.phase == 'write':
        original=Path.open
        def opening(self,*args,**kw):
            if self == a.out/'result.json' and args and args[0]=='w':delay('write')
            return original(self,*args,**kw)
        Path.open=opening
    worker.main(['--backend','block','--input',str(a.source),'--output',str(a.out/'result.json'),
        '--deadline',str(a.deadline),'--policy','accepted','--attempt-nonce','a'*32])


def supervisor(a):
    from pgm.runtime import supervise as s, observations as o
    if a.phase == 'observation':
        original=s.tree_rss;first=True
        def tree_rss(p):
            nonlocal first
            if first:
                first=False;o.emit('injected.observation.begin');time.sleep(.18);o.emit('injected.observation.end')
            return original(p)
        s.tree_rss=tree_rss
    sys.argv=[__file__,'--ledger',str(a.out/'RECEIPTS.jsonl'),'--scope','lifecycle-control',
        '--job',a.phase,'--timeout','3','--interval','.005','--deadline-monotonic',str(a.deadline),'--',
        sys.executable,__file__,'--child','--phase',a.phase,'--source',str(a.source),
        '--out',str(a.out),'--deadline',str(a.deadline)]
    s.main()


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True)
    p.add_argument('--phase',choices=PHASES);p.add_argument('--source',type=Path)
    p.add_argument('--deadline',type=float);p.add_argument('--child',action='store_true')
    p.add_argument('--supervisor',action='store_true');a=p.parse_args()
    if a.child:return child(a)
    if a.supervisor:return supervisor(a)
    a.out.mkdir(parents=True,exist_ok=False);source=a.out/'source.uai'
    source.write_text('MARKOV\n1\n2\n1\n1 0\n2\n1 2\n')
    (a.out/'FREEZE.json').write_text(json.dumps(dict(repetitions=3,phases=PHASES,delay_s=.12,observation_delay_s=.18)))
    records=[]
    for rep in range(3):
        for phase in PHASES:
            folder=a.out/f'{rep}-{phase}';folder.mkdir()
            env=dict(os.environ,PGM_RUNTIME_TRACE_DIR=str(folder/'trace'))
            env.pop('GBIDI_OWNER_DIR',None);env.pop('GBIDI_PARENT_JID',None)
            cmd=[sys.executable,__file__,'--supervisor','--phase',phase,'--out',str(folder),
                '--source',str(source),'--deadline',repr(time.monotonic()+3)]
            with (folder/'stderr.log').open('w') as err:
                run=subprocess.run(cmd,env=env,stdout=subprocess.PIPE,stderr=err,text=True,timeout=5)
            assert run.returncode==0,(folder,run.returncode)
            result=json.loads((folder/'result.json').read_text())
            assert result['outcome']=='COMPLETE' and result['published']==2
            assert [x['point'] for x in result['answers']]==['1/3','2/3']
            events=[json.loads(l) for f in (folder/'trace').glob('*.jsonl') for l in f.read_text().splitlines()]
            worker=next(x['pid'] for x in events if x['event']=='worker.run')
            def event(name,pid=None):
                return next(x for x in events if x['event']==name and (pid is None or x['pid']==pid))
            spans={}
            for name,start,end in [('startup','supervisor.spawn.end','worker.run'),
                ('compute','worker.adapter_s.begin','worker.adapter_s.end'),
                ('serialization','worker.serialize.begin','worker.serialize.end'),
                ('write','worker.write.begin','worker.write.end'),
                ('exit','worker.return','process.atexit'),
                ('observation','process.atexit','supervisor.exit_observed')]:
                b=event(start,worker if start=='process.atexit' else None)
                e=event(end,worker if end=='process.atexit' else None)
                spans[name]=e['perf_counter_s']-b['perf_counter_s']
            if phase!='baseline':assert spans[phase]>=.08,(folder,spans)
            records.append(dict(rep=rep,phase=phase,spans_s=spans,answers_equal=True))
    (a.out/'RECORDS.json').write_text(json.dumps(records,indent=2)+'\n')
    print(json.dumps(dict(cases=len(records),all_ok=True)))


if __name__=='__main__':main()
