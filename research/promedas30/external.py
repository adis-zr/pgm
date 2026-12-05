"""The unchanged qualified libDAI arms on the new synthetic growth sequence."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys

from benchmarks.work.external.run import ALGORITHMS, read_answers, compare, audit_meter, ownership_closed
from .campaign import sha, save


def run(a):
    a.out.mkdir(parents=True,exist_ok=False)
    tasks=json.loads(a.inventory.read_text())['tasks']
    refs={k:Path(v) for k,v in json.loads((a.reference/'INDEX.json').read_text()).items()}
    build=json.loads((a.build/'BUILD.json').read_text());catalog=json.loads((a.build/'CATALOG.json').read_text())
    for variant in ('plain','counted'):
        binary=a.build/('libdai_'+variant);q=json.loads((a.qualification/variant/'LIBDAI_QUALIFICATION.json').read_text())
        if sha(binary)!=build['binaries']['libdai_'+variant] or not q['all_ok'] or q['binary_sha256']!=sha(binary):
            raise ValueError('unqualified external binary')
    jobs=[dict(id=f'{i:04d}-{arm}',task=t,arm=arm,algorithm=alg) for i,t in enumerate(tasks) for arm,alg in ALGORITHMS.items()]
    save(a.out/'FREEZE.json',dict(source=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
         jobs=jobs,inventory_sha256=sha(a.inventory),build_sha256=sha(a.build/'BUILD.json'),
         outer_seconds=62,memory_gib=3,reference_index_sha256=sha(a.reference/'INDEX.json')))
    rows=[]
    for i,j in enumerate(jobs):
        t=j['task'];base=a.out/j['id'];base.mkdir();query=base/'queries.txt'
        query.write_text(str(len(t['queries']))+'\n'+'\n'.join(f'{v} {s}' for v,s in t['queries'])+'\n')
        ref=json.loads(refs[t['model_name']].read_text());pair={}
        if sha(t['model'])!=t['model_sha256'] or sha(t['model']+'.evid')!=t['evidence_sha256']:raise ValueError('source changed')
        for variant in (('plain','counted') if i%2==0 else ('counted','plain')):
            folder=base/variant;folder.mkdir();(folder/'work').mkdir()
            output,side=folder/'answers.txt',folder/'side.json'
            command=[str(a.build/('libdai_'+variant)),t['model'],t['model']+'.evid',str(output),str(side),j['algorithm'],str(query)]
            supervisor=[sys.executable,'benchmarks/external/strict_supervisor.py','--ledger',str(folder/'RECEIPTS.jsonl'),
                        '--scope','promedas30-libdai','--job',j['id']+'-'+variant,'--timeout','62','--mem-gib','3','--interval','.02','--',*command]
            env=dict(os.environ)
            if variant=='counted':env['PGM_IR_LEDGER_DIR']=str(folder/'work')
            else:env.pop('PGM_IR_LEDGER_DIR',None)
            save(folder/'launch.json',dict(command=command,supervisor=supervisor,
                 binary_sha256=sha(command[0]),reference_sha256=sha(refs[t['model_name']]),query_sha256=sha(query)))
            with (folder/'stdout.log').open('w') as out,(folder/'stderr.log').open('w') as err:
                p=subprocess.run(supervisor,env=env,stdout=out,stderr=err)
            rs=[json.loads(x) for x in (folder/'RECEIPTS.jsonl').read_text().splitlines()]
            receipt=[r for r in rs if r.get('kind')=='RECEIPT'][-1]
            d=dict(returncode=p.returncode,receipt=receipt,complete=False,side=json.loads(side.read_text()) if side.exists() else {})
            if variant=='counted':d['ledger']=audit_meter(folder,catalog,receipt)
            if p.returncode==0 and ownership_closed(receipt) and d['side'].get('status')=='COMPLETE':
                got=read_answers(output,t['queries']);d.update(complete=True,answers_sha256=sha(output),**compare(got,ref,t))
            save(folder/'AUDIT.json',d);pair[variant]=d
        plain,counted=pair['plain'],pair['counted']
        parity=all(plain.get(k)==counted.get(k) for k in ('returncode','complete','side','answers_sha256'))
        row=dict(id=j['id'],task=t['name'],model=t['model_name'],panel=t['panel'],scope=t['scope'],x=t['x'],
                 strength=t['strength'],arm=j['arm'],parity=parity,**pair)
        rows.append(row)
        with (a.out/'CELLS.jsonl').open('a') as f:f.write(json.dumps(row)+'\n')
        print(json.dumps(dict(id=j['id'],task=t['name'],arm=j['arm'],complete=counted['complete'],
              numerical=counted.get('numerical_status'),accounting=counted['ledger']['accounting_complete'],parity=parity)),flush=True)
    save(a.out/'WORK.json',rows)
    summary={arm:dict(cells=sum(r['arm']==arm for r in rows),complete=sum(r['arm']==arm and r['counted']['complete'] for r in rows),
                numerical=dict(Counter(r['counted'].get('numerical_status','NO_ANSWER') for r in rows if r['arm']==arm)),
                parity=sum(r['arm']==arm and r['parity'] for r in rows),
                accounting=sum(r['arm']==arm and r['counted']['ledger']['accounting_complete'] for r in rows)) for arm in ALGORITHMS}
    save(a.out/'SUMMARY.json',summary);print(json.dumps(summary),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for x in ('inventory','reference','build','qualification','out'):p.add_argument('--'+x,type=Path,required=True)
    run(p.parse_args())
