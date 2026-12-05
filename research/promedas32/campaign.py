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


from research.promedas30.campaign import sha, save, check_result, observer


def run(a):
    a.out.mkdir(parents=True,exist_ok=False)
    original=json.loads(a.previous.read_text())
    tasks=original['tasks']
    references={k:Path(v['path']) for k,v in original['references'].items()}
    for k,v in references.items():
        if sha(v)!=original['references'][k]['sha256']:raise ValueError('reference changed')
    commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    save(a.out/'FREEZE.json',dict(source=commit,tasks=tasks,timeout=122,memory_gib=3,
          entry='research.promedas32.run',previous_freeze_sha256=sha(a.previous),forced=a.force,variant=a.variant,
          observer_sitecustomize_sha256=sha(a.meter/'sitecustomize.py'),references={k:dict(path=str(v),sha256=sha(v)) for k,v in references.items()}))
    results=[]
    for i,t in enumerate(tasks):
        name=f'{i:04d}';base=a.out/name;base.mkdir();query=base/'queries.json';save(query,t['queries'])
        pair={};ref=json.loads(references[t['model_name']].read_text())
        if sha(t['model'])!=t['model_sha256'] or sha(t['model']+'.evid')!=t['evidence_sha256']:
            raise ValueError('source changed')
        variants=(a.variant,) if a.variant else ('plain',) if a.force else ('plain','counted') if i%2==0 else ('counted','plain')
        for variant in variants:
            folder=base/variant;folder.mkdir();(folder/'work').mkdir()
            env=dict(os.environ,PYTHONPATH=os.pathsep.join((str(a.meter),str(a.root/'src'),str(a.root))),
                     PGM_WORK_SOURCE=str(a.root))
            if variant=='counted':env['PGM_WORK_LEDGER_DIR']=str((folder/'work').resolve())
            else:env.pop('PGM_WORK_LEDGER_DIR',None)
            command=[sys.executable,'-m','research.promedas32.run',t['model'],'--queries',str(query),
                     '--out',str(folder/'result.json'),'--epsilon',t['epsilon']]
            if a.force: command += ['--force',a.force]
            supervisor=[sys.executable,str(a.root/'benchmarks/external/strict_supervisor.py'),
                        '--ledger',str(folder/'RECEIPTS.jsonl'),'--scope','promedas32','--job',name+'-'+variant,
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
        x=pair.get('plain',pair.get('counted'));y=pair.get('counted',x)
        paired=not a.force and not a.variant
        same=None if not paired else all(x[1].get(k)==y[1].get(k) for k in ('outcome','answers','work','attempts','plan','fingerprint'))
        if (paired and not same) or ('counted' in pair and not y[0]['observer']['complete']):raise ValueError('candidate observer parity/accounting failed')
        r=dict(id=name,task=t['name'],model=t['model_name'],panel=t['panel'],scope=t['scope'],x=t['x'],
               roots=t.get('roots'),strength=t.get('strength'),expected=len(t['queries']),parity=same,**y[0])
        results.append(r)
        with (a.out/'CELLS.jsonl').open('a') as f:f.write(json.dumps(r)+'\n')
        print(json.dumps({k:r[k] for k in ('id','task','outcome','published','parity')}),flush=True)
    save(a.out/'WORK.json',results)
    summary=dict(cells=len(results),complete=sum(r['complete'] for r in results),
        outcomes=dict(Counter(r['outcome'] for r in results)),parity=sum(r['parity'] is True for r in results),
        accounting=sum(r.get('observer',{}).get('complete',False) for r in results))
    save(a.out/'SUMMARY.json',summary);print(json.dumps(summary),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('previous','meter','root','out'):
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--force',choices=['three']);p.add_argument('--variant',choices=['plain','counted']);run(p.parse_args())
