"""Independent numerical checks beside the accepted engine's work audit."""
import argparse
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path

from benchmarks.work.analyze import ledger
from benchmarks.external.promedas28 import validate, clean_completed
from benchmarks.work.external.run import compare
from .campaign import sha, save
from .paths import Paths, arguments


def run(a):
    paths=Paths(a.relocate_from,a.relocate_to)
    refs=json.loads((a.reference/'INDEX.json').read_text())
    summaries={}
    for variant in ('plain','counted'):
        directory=getattr(a,variant);rows=json.loads((directory/'WORK.json').read_text())
        freeze=json.loads((directory/'FREEZE.json').read_text())
        jobs={r['id']:r for r in freeze['jobs']};checks=[]
        if len(rows)!=len(jobs) or {r['id'] for r in rows}!=set(jobs):raise ValueError('baseline schedule differs')
        if freeze['source']!='46379545caa7bcb6cd6fbff7fbb8b220008ea538':
            raise ValueError('wrong accepted baseline')
        for r in rows:
            t=jobs[r['id']]['task']
            if sha(paths(t['model']))!=t['model_sha256'] or sha(paths(t['model']+'.evid'))!=t['evidence_sha256']:
                raise ValueError('baseline source changed')
            file=directory/r['id']/'result.json'
            d=json.loads(file.read_text()) if file.exists() else {}
            if d:validate(d,t)
            receipt=[json.loads(x) for x in (directory/r['id']/'RECEIPTS.jsonl').read_text().splitlines() if json.loads(x).get('kind')=='RECEIPT'][-1]
            if r['complete'] and not clean_completed(receipt,freeze['outer_s']):raise ValueError('success after outer refusal')
            if not receipt['group_empty_at_receipt'] or receipt['cleanup_unresolved'] or receipt['nested_groups_live_at_receipt']:
                raise ValueError('baseline ownership unresolved')
            if variant=='counted' and ledger(directory/r['id'],d)!=r['count_ledger']:
                raise ValueError('baseline accounting summary differs')
            got={(x['variable'],x['state']):F(x['point']) for x in d.get('answers',[]) if x['guarantee']!='NOT_PUBLISHED'}
            checked=compare(got,json.loads(paths(refs[t['model_name']]).read_text()),t) if got else dict(numerical_status='NO_PUBLISHED_ROWS')
            if got and checked['numerical_status']!='WITHIN':raise ValueError('baseline independent point check failed')
            checks.append(dict(id=r['id'],task=r['task'],published=len(got),complete=r['complete'],**checked))
        summaries[variant]=dict(cells=len(rows),complete=sum(r['complete'] for r in rows),
            numerical=dict(Counter(c['numerical_status'] for c in checks)),checks=checks,
            complete_ledgers=sum(bool((r.get('count_ledger') or {}).get('accounting_complete')) for r in rows))
    result=dict(verdict='PASS',meaning='Accepted source and all published points checked; noncompletions are retained.',arms=summaries)
    save(a.out,result);print(json.dumps({k:{n:v for n,v in s.items() if n!='checks'} for k,s in summaries.items()}))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('plain','counted','reference','out'):p.add_argument('--'+name,type=Path,required=True)
    arguments(p);run(p.parse_args())
