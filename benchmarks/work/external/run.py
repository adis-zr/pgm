"""Frozen paired libDAI work panel with independent source/answer auditing."""
import argparse
from collections import Counter
from fractions import Fraction as F
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from benchmarks.external.promedas28 import sha, save, validate
from .ir import read_ledger

ALGORITHMS = {
    'JTREE':'JTREE[inference=SUMPROD,updates=HUGIN,maxmem=3221225472]',
    'BP':'BP[inference=SUMPROD,updates=SEQMAX,logdomain=0,tol=1e-9,maxiter=10000,damping=0.0,maxtime=60]'}


def read_answers(path, queries):
    tok = path.read_text().split()
    if len(tok) < 2 or tok[0] != 'QUERY' or int(tok[1]) != len(queries) or len(tok) != 2 + 3 * len(queries):
        raise ValueError('query output cardinality mismatch')
    got = {}
    for i, q in enumerate(queries):
        v, s, p = tok[2+3*i:5+3*i]
        k = (int(v),int(s))
        if k != tuple(q) or k in got:
            raise ValueError('query output coordinate mismatch')
        x = F(p)
        if not 0 <= x <= 1:
            raise ValueError('invalid comparator probability')
        got[k] = x
    return got


def compare(got, reference, task):
    if reference['outcome'] != 'COMPLETE':
        raise ValueError('incomplete reference')
    truth = {(r['variable'],r['state']):(F(r['lo']),F(r['hi'])) for r in reference['answers']
             if r['guarantee'] in ('EXACT','DETERMINISTIC')}
    if not got.keys() <= truth.keys():
        raise ValueError('missing independently certified reference rows')
    lower = upper = F(0)
    outside = 0
    eps = F(0) if task['mode'] == 'exact' else F(task['epsilon'])
    for q, p in got.items():
        lo, hi = truth[q]
        lb = max(lo-p, p-hi, F(0)); ub = max(abs(p-lo),abs(p-hi))
        lower = max(lower,lb); upper = max(upper,ub); outside += lb > eps
    verdict = 'OUTSIDE' if lower > eps else 'WITHIN' if upper <= eps else 'UNRESOLVED'
    return dict(numerical_status=verdict, numerical_tolerance=str(eps),
                error_lower_bound=float(lower), error_upper_bound=float(upper), outside_coordinates=outside,
                guarantee='NONE: comparison against certified reference, not a libDAI certificate')


def refs(directory):
    cfg = json.loads((directory/'FREEZE.json').read_text())
    result = {}
    for j in cfg['jobs']:
        if j['arm'] != 'BLOCK': continue
        t = j['task']; p = directory/j['id']/'result.json'
        r = json.loads(p.read_text()); validate(r,t)
        result[t['name']] = (p,r)
        if t['panel'] == 'scope' and t['x'] == t['total_variables']:
            result[t['model_name']] = (p,r)
    return result


def ownership_closed(r):
    return (r.get('outcome') in ('COMPLETED','NONZERO_EXIT') and r.get('group_empty_at_receipt') is True
            and r.get('cleanup_unresolved') is False and r.get('nested_groups_live_at_receipt') == 0)


def audit_meter(folder, catalog, receipt):
    files = list((folder/'work').glob('*.irbin'))
    if len(files) != 1:
        return dict(accounting_complete=False, error='expected one solver ledger', files=[str(p) for p in files])
    try:
        d = read_ledger(files[0],catalog,allow_partial=not ownership_closed(receipt))
    except ValueError as error:
        if ownership_closed(receipt):raise
        return dict(accounting_complete=False,error='interrupted counter initialization: '+str(error),file_sha256=sha(files[0]))
    d['accounting_complete'] = bool(d['terminal'] and not d['overflow'] and ownership_closed(receipt)
                                    and not d['inconsistent_subtotals'] and d['pid'] == receipt['pid'])
    return d


def run(a):
    a.out.mkdir(parents=True,exist_ok=False)
    build = json.loads((a.build/'BUILD.json').read_text()); catalog = json.loads((a.build/'CATALOG.json').read_text())
    for name, h in build['binaries'].items():
        if sha(a.build/name) != h: raise ValueError('binary identity changed')
    if sha(a.build/'CATALOG.json') != build['catalog_sha256']: raise ValueError('counter catalog changed')
    for name in ('plain','counted'):
        q = json.loads((a.qualification/name/'LIBDAI_QUALIFICATION.json').read_text())
        if not q['all_ok'] or q['binary_sha256'] != build['binaries']['libdai_'+name]:
            raise ValueError('unqualified comparator')
    tasks = [t for p in a.inventory for t in json.loads(p.read_text())['tasks']]
    if a.limit: tasks = tasks[:a.limit]
    references = {}; [references.update(refs(p)) for p in a.reference]
    jobs = [dict(id=f'{i:04d}-{arm}',task=t,arm=arm,algorithm=alg)
            for i,t in enumerate(tasks) for arm,alg in ALGORITHMS.items()]
    freeze = dict(schema='pgm.promedas29-external/1', source=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        inventory=[dict(path=str(p),sha256=sha(p)) for p in a.inventory], jobs=jobs,
        build_sha256=sha(a.build/'BUILD.json'), catalog_sha256=build['catalog_sha256'], binary_hashes=build['binaries'],
        harness_sha256=sha(__file__), python=sys.version, outer_seconds=62, memory_gib=3, created_at=time.time())
    save(a.out/'FREEZE.json',freeze)
    rows = []
    supervisor = Path(__file__).parents[2]/'external/strict_supervisor.py'
    for ji,j in enumerate(jobs):
        t = j['task']; folder = a.out/j['id']; folder.mkdir()
        if sha(t['model']) != t['model_sha256'] or sha(t['model']+'.evid') != t['evidence_sha256']:
            raise ValueError('input binding changed')
        query = folder/'query.txt'
        query.write_text(str(len(t['queries']))+'\n'+'\n'.join(f'{v} {s}' for v,s in t['queries'])+'\n')
        rp, ref = references[t['model_name'] if t['panel']=='scope' else t['name']]
        if ref['binding'] != {k:t[k] for k in ('model_sha256','evidence_sha256')}:
            raise ValueError('reference source binding differs')
        pair = {}
        # Alternating order avoids systematically giving one arm the warm cache.
        for variant in (('plain','counted') if ji%2==0 else ('counted','plain')):
            dest = folder/variant; dest.mkdir(); work = dest/'work'; work.mkdir()
            output, side = dest/'answers.txt', dest/'side.json'
            cmd = [str(a.build/('libdai_'+variant)),t['model'],t['model']+'.evid',str(output),str(side),j['algorithm'],str(query)]
            sup = [sys.executable,str(supervisor),'--ledger',str(dest/'RECEIPTS.jsonl'),'--scope','work29-libdai',
                   '--job',j['id']+'-'+variant,'--timeout','62','--mem-gib','3','--interval','.02','--',*cmd]
            env = dict(os.environ)
            if variant == 'counted': env['PGM_IR_LEDGER_DIR'] = str(work.resolve())
            else: env.pop('PGM_IR_LEDGER_DIR',None)
            save(dest/'launch.json',dict(command=cmd,query_sha256=sha(query),reference=str(rp),reference_sha256=sha(rp),
                 binary_sha256=build['binaries']['libdai_'+variant],model_sha256=t['model_sha256'],evidence_sha256=t['evidence_sha256']))
            with (dest/'stdout.log').open('w') as out,(dest/'stderr.log').open('w') as err:
                p = subprocess.run(sup,env=env,stdout=out,stderr=err)
            receipts = [json.loads(s) for s in (dest/'RECEIPTS.jsonl').read_text().splitlines()]
            receipt = [r for r in receipts if r.get('kind')=='RECEIPT'][-1]
            d = dict(returncode=p.returncode,receipt=receipt,complete=False,
                     side=json.loads(side.read_text()) if side.exists() else {})
            if variant == 'counted': d['ledger'] = audit_meter(dest,catalog,receipt)
            if p.returncode == 0 and ownership_closed(receipt) and d['side'].get('status') == 'COMPLETE':
                got = read_answers(output,t['queries'])
                d.update(complete=True, answers_sha256=sha(output), **compare(got,ref,t))
            pair[variant] = d
            save(dest/'AUDIT.json',d)
        plain,counted = pair['plain'],pair['counted']
        parity = (plain['returncode']==counted['returncode'] and plain['complete']==counted['complete']
                  and plain['side']==counted['side'] and plain.get('answers_sha256')==counted.get('answers_sha256'))
        row = dict(id=j['id'], task=t['name'], model=t['model_name'],panel=t['panel'],x=t['x'],
                   total_variables=t['total_variables'],scope=t.get('scope'),parent=t.get('parent',t['model_name']),
                   findings=t.get('findings'),epsilon=t['epsilon'],delta=t['delta'],mode=t['mode'],
                   arm=j['arm'],parity=parity,plain=plain,counted=counted)
        rows.append(row)
        with (a.out/'CELLS.jsonl').open('a') as f: f.write(json.dumps(row,allow_nan=False)+'\n')
        print(json.dumps(dict(id=j['id'],task=t['name'],complete=counted['complete'],numerical=counted.get('numerical_status'),
                             accounting=counted['ledger']['accounting_complete'],parity=parity)),flush=True)
    save(a.out/'WORK.json',rows)
    summary = {arm:dict(cells=sum(r['arm']==arm for r in rows),
                       complete=sum(r['arm']==arm and r['counted']['complete'] for r in rows),
                       numerical=dict(Counter(r['counted'].get('numerical_status','NO_ANSWER') for r in rows if r['arm']==arm)),
                       accounting_complete=sum(r['arm']==arm and r['counted']['ledger']['accounting_complete'] for r in rows),
                       parity=sum(r['arm']==arm and r['parity'] for r in rows)) for arm in ALGORITHMS}
    save(a.out/'SUMMARY.json',summary)
    print(json.dumps(summary),flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for name in ('build','qualification','out'): p.add_argument('--'+name,type=Path,required=True)
    for name in ('inventory','reference'): p.add_argument('--'+name,type=Path,action='append',required=True)
    p.add_argument('--limit',type=int)
    run(p.parse_args())
