"""Audit operation coverage and emit machine-readable scaling rows."""
from collections import Counter,defaultdict
from fractions import Fraction as F
import argparse
import csv
import json
from pathlib import Path
from benchmarks.external.promedas28 import save,sha,validate,clean_completed

ARITH=('add','subtract','multiply','divide','power')


def ledger(folder,result):
    trace=folder/'work';starts={p.stem.removesuffix('.start'):p for p in trace.glob('*.start.json')}
    ends={p.stem:p for p in trace.glob('*.json') if not p.name.endswith('.start.json')}
    phases=Counter();rational=Counter();maxbits=0;copies=0;c_calls=0;gaps=[];roles=Counter()
    terminal=all(pid in ends for pid in starts) and bool(starts) and set(starts)==set(ends)
    terminal &= all(json.loads(p.read_text()).get('terminal') is True for p in ends.values())
    binary_hashes=set();source_roots=set()
    for pid,path in ends.items():
        d=json.loads(path.read_text());roles[d['argv'][2]]+=1
        binary_hashes.add(d['meter_binary_sha256']);source_roots.add(d['source'])
        for name,p in d['phases'].items():
            if sum(p['opcodes'].values())!=p['vm_instructions']:raise ValueError('opcode total differs')
            phases[name]+=p['vm_instructions']
            for op,q in p['rational'].items():
                if sum(q['log2_max_operand_bits_histogram'].values())!=q['calls']:raise ValueError('operand histogram differs')
                rational[op]+=q['calls'];maxbits=max(maxbits,q['max_operand_bits'],q.get('max_result_bits',0))
        c_calls+=d['c_calls']
        copies+=d['c_call_boundaries'].get('numerical:builtins.list',{}).get('first_arg_items',0)
        for where,n in d.get('unmatched_frames',{}).items():
            if '/pgm/' in where or '/fractions.py:' in where:gaps.append([pid,where,n])
    # A published worker commit supplies its actual PID independently of the observer.
    missing_workers=[];expected_owned=set()
    for a in result.get('attempts',[]):
        pid=(a.get('worker_commit') or {}).get('worker_pid')
        if pid is not None and str(pid) not in ends:missing_workers.append(pid)
        receipt=a.get('supervisor_receipt') or {}
        for key in ('pid','supervisor_pid'):
            if receipt.get(key) is not None:expected_owned.add(str(receipt[key]))
    outer=folder/'RECEIPTS.jsonl'
    if outer.exists():
        receipts=[json.loads(line) for line in outer.read_text().splitlines()]
        terminal_receipts=[r for r in receipts if r.get('kind')=='RECEIPT']
        if terminal_receipts and terminal_receipts[-1].get('pid') is not None:
            expected_owned.add(str(terminal_receipts[-1]['pid']))
    missing_owned=sorted(expected_owned-set(ends))
    controller=roles['pgm']+roles['benchmarks.external.force_complete24']
    complete=terminal and controller==1 and not missing_workers and not missing_owned and not gaps and len(binary_hashes)==1 and len(source_roots)==1
    return dict(accounting_complete=complete,processes=len(starts),terminal_processes=len(ends),
        missing_terminals=sorted(set(starts)-set(ends)),missing_workers=missing_workers,missing_owned_pids=missing_owned,
        unexpected_frame_gaps=gaps,meter_binary_hashes=sorted(binary_hashes),source_roots=sorted(source_roots),
        roles=dict(roles),phase_vm=dict(phases),vm_total=sum(phases.values()),vm_numerical=phases['numerical'],
        rational_calls=dict(rational),rational_arithmetic=sum(rational[x] for x in ARITH),
        max_rational_bits=maxbits,numerical_list_input_items=copies,c_call_boundaries=c_calls)


def analyze(directory):
    cfg=json.loads((directory/'FREEZE.json').read_text())
    rows=[json.loads(x) for x in (directory/'CELLS.jsonl').read_text().splitlines()]
    jobs={j['id']:j for j in cfg['jobs']}
    if len({r['id'] for r in rows})!=len(rows):raise ValueError('duplicate row')
    if set(jobs)!={r['id'] for r in rows}:raise ValueError('missing or foreign scheduled rows')
    audited=[]
    for r in rows:
        task=jobs[r['id']]['task'];folder=directory/r['id']
        result=json.loads((folder/'result.json').read_text()) if (folder/'result.json').exists() else {}
        if result:validate(result,task)
        receipt=[json.loads(s) for s in (folder/'RECEIPTS.jsonl').read_text().splitlines() if json.loads(s).get('kind')=='RECEIPT'][-1]
        outer_ok=clean_completed(receipt,cfg.get('outer_s',cfg['budget_s']+2))
        if r['complete'] and not outer_ok:raise ValueError('success recorded after outer refusal: '+r['id'])
        item=dict(r,total_variables=task['total_variables'],mode=task['mode'],epsilon=task['epsilon'],delta=task['delta'],
            scope=task.get('scope'),parent=task.get('parent',task['model_name']),findings=task.get('findings'),
            count_ledger=ledger(folder,result) if cfg.get('meter') else None,
            answers_sha256=sha(folder/'result.json') if result else None,
            route_sequence=[a['backend'] for a in result.get('attempts',[])],
            native_operations=sum(x['multiplications']+x['additions'] for x in r['work']['native']))
        # The completed schedule's visits are exact. No forecast is substituted
        # for unfinished evaluation, and no partial trace is called a total.
        s=r['work']['signed']
        item['signed_recovery_visits']=sum(sum(x['executed_recovery'].values()) for x in s)
        item['signed_root_reference_copies']=sum(x['roots']*x['query_plan']['prefix_chains']*(x['subsets']//2) for x in s)
        item['signed_max_denominator_bits']=max((x['common_denominator_bits'] for x in s),default=0)
        item['executed_plan_ids']=[x['query_plan']['fingerprint'] for x in s]
        for x in s:
            actual=x['executed_recovery'];q=x['query_plan']
            for a,b in [('root_updates','root_recovery_updates'),('prefix_steps','prefix_steps'),
                        ('gate_updates','gate_recovery_updates'),('correction_updates','terminal_correction_updates')]:
                if actual[a]!=q[b]:raise ValueError('executed query count differs: '+r['id'])
        audited.append(item)
    save(directory/'WORK.json',audited)
    fields=['id','task','model','panel','x','arm','complete','outcome','published','expected','backend','wall_s',
            'native_operations','signed_recovery_visits','signed_root_reference_copies','signed_max_denominator_bits',
            'accounting_complete','vm_total','vm_numerical','rational_arithmetic','max_rational_bits','processes']
    with (directory/'WORK.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for r in audited:
            merged=dict(r,**(r['count_ledger'] or {}));w.writerow({k:merged.get(k) for k in fields})
    summary=dict(cells=len(rows),completed=sum(r['complete'] for r in rows),
        valid_count_ledgers=sum(bool(r['count_ledger'] and r['count_ledger']['accounting_complete']) for r in audited),
        backends=dict(Counter(r['backend'] for r in rows)),outcomes=dict(Counter(r['outcome'] for r in rows)),
        validation_errors=[r['id'] for r in rows if r['validation_error']],
        uncompleted=[dict(id=r['id'],task=r['task'],outcome=r['outcome']) for r in rows if not r['complete']],
        source=cfg['source'],meter=cfg.get('meter'))
    save(directory/'SUMMARY.json',summary);print(json.dumps(summary))
    return audited


def compare(reference,candidate,out):
    acfg=json.loads((reference/'FREEZE.json').read_text());bcfg=json.loads((candidate/'FREEZE.json').read_text())
    if acfg['python']!=bcfg['python']:raise ValueError('VM counts require the same Python runtime')
    a={(r['task'],r['arm']):r for r in json.loads((reference/'WORK.json').read_text())}
    b={(r['task'],r['arm']):r for r in json.loads((candidate/'WORK.json').read_text())}
    report=dict(common=len(a.keys()&b.keys()),completion_losses=[],answer_losses=[],interval_conflicts=[],
                route_matches=0,signed_schedule_matches=0,common_signed=0,vm_ratios=[],numerical_vm_ratios=[])
    def answers(directory,r):
        p=directory/r['id']/'result.json'
        if not p.exists():return {}
        return {(x.get('variable',x.get('var')),x['state']):x for x in json.loads(p.read_text()).get('answers',[])
                if x['guarantee']!='NOT_PUBLISHED'}
    for key in sorted(a.keys()&b.keys()):
        x,y=a[key],b[key]
        if x['complete'] and not y['complete']:report['completion_losses'].append(key)
        ax,ay=answers(reference,x),answers(candidate,y)
        if ax.keys()-ay.keys():report['answer_losses'].append(dict(key=key,missing=len(ax.keys()-ay.keys())))
        for q in ax.keys()&ay.keys():
            if max(F(ax[q]['lo']),F(ay[q]['lo']))>min(F(ax[q]['hi']),F(ay[q]['hi'])):
                report['interval_conflicts'].append([*key,*q])
        report['route_matches']+=x['route_sequence']==y['route_sequence']
        if x['executed_plan_ids'] and y['executed_plan_ids']:
            report['common_signed']+=1;report['signed_schedule_matches']+=x['executed_plan_ids']==y['executed_plan_ids']
        lx,ly=x['count_ledger'],y['count_ledger']
        if lx and ly and lx['accounting_complete'] and ly['accounting_complete'] and x['complete'] and y['complete']:
            if lx['meter_binary_hashes']!=ly['meter_binary_hashes']:raise ValueError('work-unit observer changed; regenerate reference')
            report['vm_ratios'].append(ly['vm_total']/lx['vm_total'])
            if lx['vm_numerical'] and x['executed_plan_ids']==y['executed_plan_ids']:
                report['numerical_vm_ratios'].append(ly['vm_numerical']/lx['vm_numerical'])
    save(out,report);return report


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('directory',type=Path);p.add_argument('--compare',type=Path);p.add_argument('--out',type=Path)
    a=p.parse_args();analyze(a.directory)
    if a.compare:compare(a.compare,a.directory,a.out)
