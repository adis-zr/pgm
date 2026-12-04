"""Read frozen receipts; never launch or modify an inference result."""
import argparse
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import statistics
import sys

sys.set_int_max_str_digits(0)


def median(xs):
    return statistics.median(xs) if xs else None


def analyze(root):
    cfg = json.loads((root/'FREEZE.json').read_text())
    rows = [json.loads(s) for s in (root/'CELLS.jsonl').read_text().splitlines()]
    index = {(r['task'], r['replicate'], r['arm']): r for r in rows}
    tasks = {t['name']: t for t in cfg['tasks']}
    raw = {}
    for r in rows:
        p = root/'cells'/r['job']/'result.json'
        if p.exists(): raw[r['job']] = json.loads(p.read_text())

    def mechanism(r):
        d = raw.get(r['job'], {})
        for a in d.get('attempts', []):
            m = a.get('mechanism') or {}
            se = m.get('evidence_expansion') or {}
            if se.get('status') == 'APPLIED': return se
        return {}

    def answers(r):
        if not r['complete'] or r.get('output_valid') is not True: return {}
        return {(a['variable'], a['state']): (F(a['lo']), F(a['hi']))
                for a in raw.get(r['job'], {}).get('answers', []) if a.get('lo') is not None}

    routes = []
    for r in rows:
        if r['arm'] not in ('CANDIDATE', 'FORCED_BLOCK', 'REVIEW', 'MAIN'): continue
        d = raw.get(r['job'], {}); se = mechanism(r)
        routes.append(dict(task=r['task'], arm=r['arm'], rep=r['replicate'], complete=r['complete'],
            wall_s=r['wall_s'], backend=d.get('backend'), guarantee=d.get('guarantee'),
            phase_timings=d.get('phase_timings'), phase_cpu_timings=d.get('phase_cpu_timings'),
            signed=se, attempts=[dict(backend=a.get('backend'), outcome=a.get('outcome'),
                wall_s=a.get('wall_s'), worker_timings=a.get('worker_timings'),
                worker_cpu_timings=a.get('worker_cpu_timings'),
                worker_engine_phases_s=a.get('worker_engine_phases_s')) for a in d.get('attempts', [])]))

    query_pairs = []; inconsistencies = []
    for arm in ('MAIN', 'REVIEW', 'CANDIDATE', 'FORCED_BLOCK'):
        for model in sorted({t['model_name'] for t in cfg['tasks']}):
            for rep in (1, 2):
                all_row = index.get((model+'--all', rep, arm))
                if not all_row: continue
                for scope in ('single', 'eight'):
                    small = index.get((model+'--'+scope, rep, arm))
                    if not small: continue
                    sm, am = mechanism(small), mechanism(all_row)
                    ss, aa = sm.get('executed_recovery'), am.get('executed_recovery')
                    a, b = answers(small), answers(all_row)
                    bad = [k for k in a.keys() & b.keys() if a[k][1] < b[k][0] or b[k][1] < a[k][0]]
                    if bad: inconsistencies.append(dict(model=model, arm=arm, rep=rep, scope=scope, coordinates=bad))
                    query_pairs.append(dict(model=model, arm=arm, rep=rep, scope=scope,
                        small_complete=small['complete'], all_complete=all_row['complete'],
                        small_s=small['wall_s'], all_s=all_row['wall_s'],
                        saved_s=all_row['wall_s']-small['wall_s'],
                        ratio=small['wall_s']/all_row['wall_s'] if small['complete'] and all_row['complete'] else None,
                        small_recovery=ss, all_recovery=aa,
                        eliminated_visits=sum(aa.values())-sum(ss.values()) if ss and aa else None,
                        same_global_subsets=sm.get('subsets')==am.get('subsets') if sm and am else None,
                        same_source=(sm.get('query_plan') or {}).get('source')==(am.get('query_plan') or {}).get('source') if ss and aa else None))

    accuracy=[]
    for r in rows:
        if r['arm'] not in ('LIBDAI_JT', 'LIBDAI_BP') or not r['complete']: continue
        pgm=index.get((r['task'], 1, 'CANDIDATE'))
        ref=answers(pgm) if pgm else {}
        checked=[]
        for key, point in r.get('requested_points', {}).items():
            k=tuple(map(int, key.split(':')))
            if k not in ref: continue
            x=F(str(point)); lo, hi=ref[k]
            checked.append((key, max(lo-x, x-hi, F(0)), max(abs(x-lo), abs(x-hi))))
        eps=F(tasks[r['task']]['epsilon'])
        accuracy.append(dict(task=r['task'], arm=r['arm'], wall_s=r['wall_s'],
            converged=r.get('converged'), checked_coordinates=len(checked),
            demonstrably_outside_epsilon=sum(x[1]>eps for x in checked),
            all_checked_within_epsilon=bool(checked) and len(checked)==r['K'] and all(x[2]<=eps for x in checked),
            max_absolute_error_lower=float(max((x[1] for x in checked), default=F(0))),
            max_absolute_error_upper=float(max((x[2] for x in checked), default=F(0)))))

    comparisons=[]
    for arm in ('MAIN','REVIEW'):
        for (task, rep, a), base in index.items():
            if a!=arm: continue
            c=index.get((task, rep, 'CANDIDATE'))
            if not c or not c['complete'] or not base['complete']: continue
            ba, ca=answers(base),answers(c)
            bad=[k for k in ba.keys() & ca.keys() if ba[k][1]<ca[k][0] or ca[k][1]<ba[k][0]]
            if bad: inconsistencies.append(dict(task=task, rep=rep, arm=arm, comparison='candidate', coordinates=bad))
            if c['wall_s']>1.25*base['wall_s'] and c['wall_s']>base['wall_s']+.1:
                bd, cd=raw.get(base['job'],{}),raw.get(c['job'],{})
                comparisons.append(dict(task=task, rep=rep, arm=arm, baseline_s=base['wall_s'], candidate_s=c['wall_s'],
                    extra_s=c['wall_s']-base['wall_s'], baseline_backend=bd.get('backend'), candidate_backend=cd.get('backend'),
                    baseline_phases=bd.get('phase_timings'), candidate_phases=cd.get('phase_timings'),
                    baseline_cpu=bd.get('phase_cpu_timings'), candidate_cpu=cd.get('phase_cpu_timings')))

    def qp_summary(arm, scope):
        q=[x for x in query_pairs if x['arm']==arm and x['scope']==scope and x['ratio'] is not None]
        return dict(arm=arm, scope=scope, common_complete=len(q), faster=sum(x['ratio']<1 for x in q),
            slower_by_rule=sum(x['ratio']>1.25 and -x['saved_s']>.1 for x in q),
            median_small_over_all=median([x['ratio'] for x in q]),
            median_saved_s=median([x['saved_s'] for x in q]),
            same_global_work=sum(x['same_global_subsets'] is True for x in q),
            demonstrated_work_removal=sum((x['eliminated_visits'] or 0)>0 for x in q))

    output=dict(panel=cfg['panel'], cells=len(rows), expected_cells=len(cfg['jobs']),
        query_summary=[qp_summary(a,s) for a in ('MAIN','REVIEW','CANDIDATE','FORCED_BLOCK') for s in ('single','eight')],
        query_pairs=query_pairs, routes=routes, comparator_accuracy=accuracy,
        answer_interval_inconsistencies=inconsistencies, slow_pair_details=comparisons,
        comparator_summary={arm:dict(complete=sum(r['complete'] for r in rows if r['arm']==arm),
            failed=sum(not r['complete'] for r in rows if r['arm']==arm),
            evaluated_against_pgm=sum(a['checked_coordinates']>0 for a in accuracy if a['arm']==arm),
            tasks_outside_epsilon=sum(a['demonstrably_outside_epsilon']>0 for a in accuracy if a['arm']==arm),
            all_checked_within_epsilon=sum(a['all_checked_within_epsilon'] for a in accuracy if a['arm']==arm),
            worst_error_lower=max((a['max_absolute_error_lower'] for a in accuracy if a['arm']==arm),default=None),
            worst_error_upper=max((a['max_absolute_error_upper'] for a in accuracy if a['arm']==arm),default=None))
            for arm in ('LIBDAI_JT','LIBDAI_BP')})
    (root/'ANALYSIS.json').write_text(json.dumps(output,indent=2)+'\n')
    print(json.dumps({k:v for k,v in output.items() if k not in ('query_pairs','routes','comparator_accuracy','slow_pair_details')},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('campaign',type=Path)
    analyze(p.parse_args().campaign)
