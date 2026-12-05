"""Reconstruct the external campaign from raw files, independently of summaries."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
from benchmarks.external.promedas28 import save,sha
from .run import read_answers,compare,refs,audit_meter,ownership_closed,ALGORITHMS


def path_mapper(specs):
    mappings=[]
    for spec in specs:
        old,new=spec.split('=',1)
        if not Path(old).is_absolute() or not Path(new).is_absolute():
            raise ValueError('relocation roots must be absolute')
        mappings.append((Path(old),Path(new)))
    mappings.sort(key=lambda p:len(p[0].parts),reverse=True)
    def resolve(value):
        p=Path(value)
        for old,new in mappings:
            if p.is_relative_to(old):return new/p.relative_to(old)
        return p
    return resolve


def audit(a):
    a.directory=a.directory.resolve();a.build=a.build.resolve()
    resolve=path_mapper(a.relocate)
    cfg=json.loads((a.directory/'FREEZE.json').read_text())
    cat=json.loads((a.build/'CATALOG.json').read_text())
    build=json.loads((a.build/'BUILD.json').read_text())
    if sha(a.build/'BUILD.json')!=cfg['build_sha256'] or sha(a.build/'CATALOG.json')!=cfg['catalog_sha256']:
        raise ValueError('build identity mismatch')
    for name,h in cfg['binary_hashes'].items():
        if sha(a.build/name)!=h:raise ValueError('binary changed')
    tasks=[]
    for inv in cfg['inventory']:
        if sha(resolve(inv['path']))!=inv['sha256']:raise ValueError('inventory changed')
        tasks.extend(json.loads(resolve(inv['path']).read_text())['tasks'])
    expected=[dict(id=f'{i:04d}-{arm}',task=t,arm=arm,algorithm=alg) for i,t in enumerate(tasks) for arm,alg in ALGORITHMS.items()]
    if expected!=cfg['jobs']:raise ValueError('frozen schedule differs from source inventories')
    rows=[json.loads(s) for s in (a.directory/'CELLS.jsonl').read_text().splitlines()]
    if [r['id'] for r in rows]!=[j['id'] for j in expected]:raise ValueError('missing, duplicate or reordered task')
    stored=json.loads((a.directory/'WORK.json').read_text())
    if rows!=stored:raise ValueError('summary differs from append-only row log')
    reference={}
    for p in a.reference:reference.update(refs(p))
    checked=[]
    for row,j in zip(rows,expected):
        t=j['task'];folder=a.directory/j['id'];pair={}
        if sha(resolve(t['model']))!=t['model_sha256'] or sha(resolve(t['model']+'.evid'))!=t['evidence_sha256']:
            raise ValueError('source changed')
        query=folder/'query.txt'
        if query.read_text()!=str(len(t['queries']))+'\n'+'\n'.join(f'{v} {s}' for v,s in t['queries'])+'\n':
            raise ValueError('launched query differs from inventory')
        rp,ref=reference[t['model_name'] if t['panel']=='scope' else t['name']]
        if ref['binding']!={k:t[k] for k in ('model_sha256','evidence_sha256')}:
            raise ValueError('reference source binding mismatch')
        for variant in ('plain','counted'):
            dest=folder/variant;launch=json.loads((dest/'launch.json').read_text())
            if launch['reference_sha256']!=sha(rp) or launch['query_sha256']!=sha(query):
                raise ValueError('launch binding mismatch')
            if launch['binary_sha256']!=cfg['binary_hashes']['libdai_'+variant]:
                raise ValueError('launch binary binding mismatch')
            command=launch['command']
            expected_command=[a.build/('libdai_'+variant),resolve(t['model']),resolve(t['model']+'.evid'),dest/'answers.txt',dest/'side.json',j['algorithm'],query]
            actual=[resolve(v) if i!=5 else v for i,v in enumerate(command)]
            if actual!=expected_command:
                raise ValueError('command differs from frozen arm')
            receipts=[json.loads(s) for s in (dest/'RECEIPTS.jsonl').read_text().splitlines()]
            r=[r for r in receipts if r.get('kind')=='RECEIPT'][-1]
            if r!=row[variant]['receipt']:raise ValueError('receipt changed')
            side=json.loads((dest/'side.json').read_text()) if (dest/'side.json').exists() else {}
            if side!=row[variant]['side']:raise ValueError('side record changed')
            complete=r['returncode']==0 and ownership_closed(r) and side.get('status')=='COMPLETE'
            if complete!=row[variant]['complete']:raise ValueError('completion disagrees with ownership receipt')
            if complete:
                got=read_answers(dest/'answers.txt',t['queries']);numeric=compare(got,ref,t)
                if any(row[variant][k]!=v for k,v in numeric.items()):raise ValueError('numeric verdict changed')
                if row[variant]['answers_sha256']!=sha(dest/'answers.txt'):raise ValueError('answer bytes changed')
            if variant=='counted':
                meter=audit_meter(dest,cat,r)
                original=row[variant]['ledger']
                if any(meter[k]!=v for k,v in original.items()):raise ValueError('ledger summary differs from mapped counts')
            pair[variant]=(r['returncode'],complete,side,sha(dest/'answers.txt') if complete else None)
        if (pair['plain']==pair['counted'])!=row['parity']:raise ValueError('false observation-parity claim')
        checked.append(dict(id=j['id'],parity=row['parity'],accounting=meter['accounting_complete'],
            complete=row['counted']['complete'],numerical=row['counted'].get('numerical_status','NO_ANSWER')))
    result=dict(schema='pgm.promedas29-audit/1',source=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        auditor_sha256=sha(__file__),rows=len(rows),expected=len(expected),
        parity=sum(r['parity'] for r in checked),complete_accounting=sum(r['accounting'] for r in checked),
        numeric=dict(Counter(r['numerical'] for r in checked)),
        all_ok=all(r['parity'] and r['accounting'] for r in checked),
        exceptions=[r for r in checked if not r['parity'] or not r['accounting']],
        freeze_sha256=sha(a.directory/'FREEZE.json'),rows_sha256=sha(a.directory/'WORK.json'),relocation=a.relocate)
    save(a.out,result);print(json.dumps(result,indent=2))
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for n in ('directory','build','out'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--reference',type=Path,action='append',required=True)
    p.add_argument('--relocate',action='append',default=[],metavar='OLD_ROOT=RESTORED_ROOT',
                   help='Resolve archived paths without rewriting any hashed evidence file')
    if not audit(p.parse_args())['all_ok']:raise SystemExit(1)
