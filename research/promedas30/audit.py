"""Replay raw candidate receipts without trusting campaign summaries."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path

from .campaign import check_result, observer, sha, save
from .paths import Paths, arguments


def audit(directory, out, paths=None):
    paths=paths or Paths()
    freeze=json.loads((directory/'FREEZE.json').read_text())
    rows={r['id']:r for r in json.loads((directory/'WORK.json').read_text())}
    if len(rows)!=len(freeze['tasks']):raise ValueError('missing/extra schedule rows')
    for i,t in enumerate(freeze['tasks']):
        ident=f'{i:04d}';base=directory/ident;row=rows[ident]
        if row['task']!=t['name']:raise ValueError('task identity differs')
        if sha(paths(t['model']))!=t['model_sha256'] or sha(paths(t['model']+'.evid'))!=t['evidence_sha256']:raise ValueError('source changed')
        rp=freeze['references'][t['model_name']]
        if sha(paths(rp['path']))!=rp['sha256']:raise ValueError('reference changed')
        ref=json.loads(paths(rp['path']).read_text());results=[]
        if ref.get('outcome')!='COMPLETE':raise ValueError('reference incomplete')
        if not {tuple(q) for q in t['queries']} <= {(r['variable'],r['state']) for r in ref['answers']}:
            raise ValueError('reference omits requested coordinates')
        for variant in ('plain','counted'):
            folder=base/variant;d=json.loads((folder/'result.json').read_text());results.append(d)
            if F(d['epsilon'])!=F(t['epsilon']) or F(d['delta'])!=0 or d['queries']!=t['queries']:
                raise ValueError('contract/query differs')
            if d['answers'] and not d['positive_mass_witness']:raise ValueError('missing positive mass')
            groups={}
            for r in d['answers']:
                if r['guarantee'] not in ('EXACT','DETERMINISTIC'):raise ValueError('unexpected guarantee')
                if r['guarantee']=='EXACT' and r['lo']!=r['hi']:raise ValueError('false exact row')
                groups.setdefault(r['variable'],[]).append(r)
            for group in groups.values():
                if len(group)==2 and (sum(F(r['point']) for r in group)!=1
                    or not sum(F(r['lo']) for r in group)<=1<=sum(F(r['hi']) for r in group)):
                    raise ValueError('binary normalization differs')
            checked=check_result(d,t,ref)
            if d['answers'] and checked['independent_point_check']!='WITHIN':
                raise ValueError('independent point error remains unresolved')
            w=d['work'];R=w['random_roots'];M=w['findings'];E=w['incidences'];L=w['requested_prefix_steps']
            visits=w['visits']
            if (w['endpoint_operations']>4096+256*w['size']+256*w['size']**2
                or w['endpoint_operation_bound']!=4096+256*w['size']+256*w['size']**2
                or visits['retained_states']!=1+R+R*(R-1)//2
                or visits.get('likelihood_incidence_visits',0)>R*E
                or visits.get('tail_incidence_visits',0)>M*E
                or visits.get('recovery_state_visits',0)>R*E
                or visits.get('prefix_state_visits',0)>R*L):
                raise ValueError('work schedule bound differs')
            receipts=[json.loads(x) for x in (folder/'RECEIPTS.jsonl').read_text().splitlines()]
            receipt=[r for r in receipts if r.get('kind')=='RECEIPT'][-1]
            if (receipt['returncode']!=0 or not receipt['group_empty_at_receipt'] or receipt['cleanup_unresolved']
                    or receipt['nested_groups_live_at_receipt']!=0):raise ValueError('ownership not closed')
            if variant=='counted' and not observer(folder,receipt)['complete']:raise ValueError('incomplete VM accounting')
        if any(results[0].get(k)!=results[1].get(k) for k in ('outcome','answers','work','tail_bound','retained_Z','fingerprint')):
            raise ValueError('observer changed the research computation')
    summary=dict(verdict='PASS',scheduled=len(rows),raw_runs=2*len(rows),
                 contracts=True,source_identities=True,independent_references=True,
                 observation_parity=True,ownership_closed=True,vm_accounting_complete=True)
    save(out,summary);print(json.dumps(summary))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('directory',type=Path);p.add_argument('out',type=Path)
    arguments(p);a=p.parse_args();audit(a.directory,a.out,Paths(a.relocate_from,a.relocate_to))
