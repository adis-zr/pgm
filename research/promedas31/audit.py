"""Replay raw contracts, plans, work bounds, ownership and independent answers."""
import argparse
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path

from pgm.model.uai import read_uai
from research.promedas30 import rare_causes as C
from research.promedas30.campaign import check_result, observer, sha, save
from research.promedas30.paths import Paths, arguments
from .plan import Plan


def audit(directory, out, paths=None):
    paths=paths or Paths()
    freeze=json.loads((directory/'FREEZE.json').read_text())
    rows=json.loads((directory/'WORK.json').read_text())
    if len(rows)!=len(freeze['tasks']):raise ValueError('missing/extra schedule rows')
    forced=freeze.get('forced');variants=('plain',) if forced else ('plain','counted')
    verdicts=Counter();methods=Counter();ratios=[]
    for i,(t,row) in enumerate(zip(freeze['tasks'],rows)):
        ident=f'{i:04d}';base=directory/ident
        if row['id']!=ident or row['task']!=t['name']:raise ValueError('task identity differs')
        if sha(paths(t['model']))!=t['model_sha256'] or sha(paths(t['model']+'.evid'))!=t['evidence_sha256']:
            raise ValueError('source changed')
        if json.loads((base/'queries.json').read_text())!=t['queries']:raise ValueError('question changed')
        rp=freeze['references'][t['model_name']]
        if sha(paths(rp['path']))!=rp['sha256']:raise ValueError('reference changed')
        ref=json.loads(paths(rp['path']).read_text())
        if ref.get('outcome')!='COMPLETE':raise ValueError('reference incomplete')
        if not {tuple(q) for q in t['queries']} <= {(r['variable'],r['state']) for r in ref['answers']}:
            raise ValueError('reference omits requested coordinates')
        family=C.recognize(read_uai(paths(t['model']))[0]);results=[]
        for variant in variants:
            folder=base/variant;d=json.loads((folder/'result.json').read_text());results.append(d)
            if F(d['epsilon'])!=F(t['epsilon']) or F(d['delta'])!=0 or d['queries']!=t['queries']:
                raise ValueError('contract/query differs')
            if d['phase']!='finished':raise ValueError('only a checkpoint survived')
            plan=Plan.from_record(d['plan']);plan.validate(family)
            if plan.forced!=forced or plan.question.coordinates!=tuple(map(tuple,t['queries'])):
                raise ValueError('different query or forced contract')
            if d['fingerprint']!=plan.fingerprint or d['question_fingerprint']!=plan.question.fingerprint:
                raise ValueError('plan binding differs')
            if d['answers'] and not d['positive_mass_witness']:raise ValueError('missing positive mass')
            groups={}
            for r in d['answers']:
                if r['guarantee'] not in ('EXACT','DETERMINISTIC'):raise ValueError('unexpected guarantee')
                if r['guarantee']=='EXACT' and r['lo']!=r['hi']:raise ValueError('false exact row')
                if r['method'] not in plan.actions:raise ValueError('unplanned publisher')
                groups.setdefault(r['variable'],[]).append(r)
            for group in groups.values():
                if len(group)==2 and (sum(F(r['point']) for r in group)!=1
                    or not sum(F(r['lo']) for r in group)<=1<=sum(F(r['hi']) for r in group)):
                    raise ValueError('binary normalization differs')
            checked=check_result(d,t,ref)
            if d['answers'] and checked['independent_point_check']!='WITHIN':raise ValueError('independent point error')
            w=d['work'];q=plan.question;B=4096+256*q.size+256*q.size*q.size
            prices={x.method:x.endpoints for x in plan.quotes}
            if (w['endpoint_operation_bound']!=B or w['precision_bits']!=q.precision or w['size']!=q.size
                or w['reserved_endpoints']!=sum(prices[x] for x in plan.actions) or w['reserved_endpoints']>B):
                raise ValueError('complete reservation differs')
            spent=Counter();actual_path=[]
            for attempt in d['attempts']:
                m=attempt['method'];actual_path.append(m);n=attempt['endpoint_operations']
                if attempt['declared_endpoints']!=prices[m] or not 0<=n<=prices[m]:raise ValueError('attempt price violated')
                if n!=sum(attempt['arithmetic'].values()):raise ValueError('attempt arithmetic differs')
                if any(type(v) is not int or v<0 for v in attempt['arithmetic'].values()):raise ValueError('invalid arithmetic')
                spent.update(attempt['arithmetic'])
            if tuple(actual_path)!=plan.actions[:len(actual_path)]:raise ValueError('executor deviated from plan')
            if dict(spent)!=w['arithmetic'] or sum(spent.values())!=w['endpoint_operations'] or sum(spent.values())>B:
                raise ValueError('failed/successful path ledger differs')
            receipts=[json.loads(x) for x in (folder/'RECEIPTS.jsonl').read_text().splitlines()]
            receipt=[r for r in receipts if r.get('kind')=='RECEIPT'][-1]
            if (receipt['returncode']!=0 or not receipt['group_empty_at_receipt'] or receipt['cleanup_unresolved']
                or receipt['nested_groups_live_at_receipt']!=0):raise ValueError('ownership not closed')
            if variant=='counted' and not observer(folder,receipt)['complete']:raise ValueError('incomplete VM accounting')
        if not forced and any(results[0].get(k)!=results[1].get(k) for k in ('outcome','answers','work','attempts','plan','fingerprint')):
            raise ValueError('observer changed computation')
        d=results[0];verdicts[d['outcome']]+=1
        methods.update(a['method'] for a in d['attempts'])
        ratios.extend(a['endpoint_operations']/a['declared_endpoints'] for a in d['attempts'])
    summary=dict(verdict='PASS',scheduled=len(rows),raw_runs=len(variants)*len(rows),outcomes=dict(verdicts),
        contracts=True,source_identities=True,independent_references=True,planned_actions_only=True,
        all_attempts_charged=True,whole_path_quadratic_bound=True,ownership_closed=True,
        observation_parity=None if forced else True,vm_accounting_complete=None if forced else True,
        method_attempts=dict(methods),max_actual_over_declared=max(ratios,default=0))
    save(out,summary);print(json.dumps(summary))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('directory',type=Path);p.add_argument('out',type=Path)
    arguments(p);a=p.parse_args();audit(a.directory,a.out,Paths(a.relocate_from,a.relocate_to))
