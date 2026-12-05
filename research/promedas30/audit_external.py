"""Replay every external attempt, including censored work, from raw files."""
import argparse
from collections import Counter
import json
from pathlib import Path

from benchmarks.work.external.run import read_answers, compare, audit_meter, ownership_closed
from .campaign import sha, save
from .paths import Paths, arguments


def run(a):
    paths=Paths(a.relocate_from,a.relocate_to)
    frozen=json.loads((a.directory/'FREEZE.json').read_text())
    rows={r['id']:r for r in json.loads((a.directory/'WORK.json').read_text())}
    if len(rows)!=len(frozen['jobs']) or set(rows)!={j['id'] for j in frozen['jobs']}:
        raise ValueError('schedule differs')
    build=json.loads((a.build/'BUILD.json').read_text())
    catalog=json.loads((a.build/'CATALOG.json').read_text())
    if sha(a.build/'BUILD.json')!=frozen['build_sha256'] or sha(a.build/'CATALOG.json')!=build['catalog_sha256']:
        raise ValueError('build/catalog identity differs')
    index=a.reference/'INDEX.json'
    if sha(index)!=frozen['reference_index_sha256']:raise ValueError('reference index differs')
    refs=json.loads(index.read_text());counts=Counter();parity_mismatches=[];censored=[]
    for j in frozen['jobs']:
        t=j['task'];base=a.directory/j['id'];row=rows[j['id']]
        if row['task']!=t['name'] or row['arm']!=j['arm']:raise ValueError('row identity differs')
        if sha(paths(t['model']))!=t['model_sha256'] or sha(paths(t['model']+'.evid'))!=t['evidence_sha256']:
            raise ValueError('source identity differs')
        query=base/'queries.txt';expected=str(len(t['queries']))+'\n'+'\n'.join(f'{v} {s}' for v,s in t['queries'])+'\n'
        if query.read_text()!=expected:raise ValueError('query differs')
        rp=paths(refs[t['model_name']]);ref=json.loads(rp.read_text())
        for variant in ('plain','counted'):
            folder=base/variant;launch=json.loads((folder/'launch.json').read_text());d=row[variant]
            binary=a.build/('libdai_'+variant)
            if launch['binary_sha256']!=sha(binary) or sha(binary)!=build['binaries'][binary.name]:
                raise ValueError('binary identity differs')
            if launch['reference_sha256']!=sha(rp) or launch['query_sha256']!=sha(query):
                raise ValueError('launch source differs')
            if launch['command'][1:3]!=[t['model'],t['model']+'.evid'] or launch['command'][5]!=j['algorithm']:
                raise ValueError('launch contract differs')
            receipt=[json.loads(x) for x in (folder/'RECEIPTS.jsonl').read_text().splitlines() if json.loads(x).get('kind')=='RECEIPT'][-1]
            if receipt!=d['receipt']:raise ValueError('receipt summary differs')
            if not receipt['group_empty_at_receipt'] or receipt['cleanup_unresolved'] or receipt['nested_groups_live_at_receipt']:
                raise ValueError('ownership unresolved')
            side=json.loads((folder/'side.json').read_text()) if (folder/'side.json').exists() else {}
            complete=d['returncode']==0 and ownership_closed(receipt) and side.get('status')=='COMPLETE'
            if side!=d['side'] or complete!=d['complete']:raise ValueError('completion summary differs')
            if complete:
                got=read_answers(folder/'answers.txt',t['queries']);checked=compare(got,ref,t)
                if sha(folder/'answers.txt')!=d['answers_sha256'] or any(d[k]!=v for k,v in checked.items()):
                    raise ValueError('answer summary differs')
            if variant=='counted':
                ledger=audit_meter(folder,catalog,receipt)
                if ledger!=d['ledger']:raise ValueError('IR summary differs')
                counts[j['arm']+'/'+('complete' if complete else 'no_answer')]+=1
                counts[j['arm']+'/'+d.get('numerical_status','NO_ANSWER')]+=1
                counts[j['arm']+'/complete_ledgers']+=bool(ledger['accounting_complete'])
                if not ledger['accounting_complete']:censored.append(j['id'])
        parity=all(row['plain'].get(k)==row['counted'].get(k) for k in ('returncode','complete','side','answers_sha256'))
        if parity!=row['parity']:raise ValueError('parity summary differs')
        if not parity:parity_mismatches.append(j['id'])
    result=dict(verdict='PASS',meaning='Raw records and summaries agree; failures and censored counters remain failures/censored.',
                scheduled=len(rows),raw_runs=2*len(rows),counts=dict(counts),
                parity_mismatches=parity_mismatches,censored_ir=censored,ownership_closed=True)
    save(a.out,result);print(json.dumps(result))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('directory','build','reference','out'):p.add_argument('--'+name,type=Path,required=True)
    arguments(p);run(p.parse_args())
