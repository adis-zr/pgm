#!/usr/bin/env python3
"""Offline read-only assessment of the once-frozen BN_13 reserve diagnostic.

No inference, new certificate evaluations, parameter search or gate amendment.
Requires all four reserve cells and both earlier diagnostic phases to finish.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys


def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def state_hash(values,np):
    h=hashlib.sha256()
    for key,value in sorted(values.items()):
        value=np.asarray(value)
        h.update(key.encode()+b'\0')
        h.update(value.dtype.str.encode()+b'\0')
        h.update(json.dumps(value.shape).encode()+b'\0')
        h.update(value.tobytes(order='C'))
    return h.hexdigest()


def difference(a,b,path=''):
    if type(a) is not type(b):
        return [dict(path=path,a=a,b=b)]
    if isinstance(a,dict):
        result=[]
        for key in sorted(set(a)|set(b)):
            p=path+'/'+key
            if key not in a or key not in b:
                result.append(dict(path=p,a=a.get(key),b=b.get(key),missing=('a' if key not in a else 'b')))
            else:result.extend(difference(a[key],b[key],p))
        return result
    if isinstance(a,list):
        if len(a)!=len(b):return [dict(path=path,a=a,b=b)]
        return [row for i,(av,bv) in enumerate(zip(a,b)) for row in difference(av,bv,path+'/'+str(i))]
    return [] if a==b else [dict(path=path,a=a,b=b)]


def strip_known_time_fields(value,path='',removed=None):
    if removed is None:removed={}
    if isinstance(value,dict):
        result={}
        for key,item in value.items():
            p=path+'/'+key
            if key in {'recognition_s','seconds'}:removed[p]=item
            else:result[key]=strip_known_time_fields(item,p,removed)[0]
        return result,removed
    if isinstance(value,list):
        return [strip_known_time_fields(v,path+'/'+str(i),removed)[0] for i,v in enumerate(value)],removed
    return value,removed


def numeric_range(values):
    values=[float(v) for v in values if isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)]
    return dict(n=len(values),minimum=min(values) if values else None,
                median=statistics.median(values) if values else None,maximum=max(values) if values else None)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--code',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    root,code,out=args.root.resolve(),args.code.resolve(),args.output.resolve()
    runs=root/'runs'; analysis=root/'analysis'
    for name in ['UNOBSERVED.json','OBSERVED.json','RESERVE.json','FREEZE_RESERVE.json']:
        if not (runs/name).is_file():raise RuntimeError('Inference phases not finished: '+name)
    if out.exists():raise RuntimeError('New output directory required; prior analysis is never overwritten')
    out.mkdir(parents=True)
    sys.path.insert(0,str(code/'src'));sys.path.insert(0,str(code/'benchmarks/external'))
    import numpy as np
    import benchmark_validity
    f=json.loads((runs/'FREEZE_RESERVE.json').read_text())
    curves=json.loads((analysis/'CHECKPOINT_CURVES.json').read_text())
    observed=json.loads((runs/'OBSERVED.json').read_text())
    reserve=json.loads((runs/'RESERVE.json').read_text())
    assert len(reserve)==4 and len(observed)==8
    issues=[]; protected={}; cache={}
    def read_json(path):
        protected[str(path)]=sha(path)
        return json.loads(path.read_text())
    for p in [runs/'FREEZE_RESERVE.json',runs/'RESERVE.json',runs/'OBSERVED.json',
              runs/'UNOBSERVED.json',analysis/'CHECKPOINT_CURVES.json',analysis/'CHECKPOINT_ANALYSIS.json']:
        protected[str(p)]=sha(p)
    expected_validator=f['harness'].get(str(code/'benchmarks/external/benchmark_validity.py'))
    # Permit relocation while binding the exact source hash.
    if expected_validator is None:
        expected_validator=next(v for k,v in f['harness'].items() if k.endswith('/benchmarks/external/benchmark_validity.py'))
    assert sha(Path(benchmark_validity.__file__))==expected_validator
    task=dict(f['task'])
    for key in ('model','evidence'):
        task[key]=str(code/task[key+'_relative'])
        assert sha(task[key])==task[key+'_sha256'], 'Relocated input binding mismatch'
    def events(job):
        if job in cache:return cache[job]
        path=runs/job/'observer/events.jsonl';protected[str(path)]=sha(path)
        result=[json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        cache[job]=result
        return result
    def first_mechanism(job):
        natural=next((x for x in events(job) if x.get('event')=='natural_sets'),None)
        if natural is None:
            issues.append(dict(job=job,error='Missing first natural checkpoint'))
            return {},{},None
        original=(natural.get('context') or {}).get('mechanism',{})
        clean,removed=strip_known_time_fields(original)
        return clean,removed,natural
    def packet_states(job,expected_curve=None):
        folder=runs/job/'observer'
        checkpoints={x['file']:x for x in events(job) if x.get('event')=='state_checkpoint'}
        expected_by_file={x['file']:x for x in expected_curve or []}
        result={}
        for packet in sorted(folder.glob('certificate_*.npz')):
            protected[str(packet)]=sha(packet)
            with np.load(packet,allow_pickle=False) as saved:
                values={key:saved[key].copy() for key in saved.files}
            digest=state_hash(values,np);draws=int(values['t'].item())
            if packet.name not in checkpoints or checkpoints[packet.name]['state_sha256']!=digest:
                issues.append(dict(job=job,file=packet.name,error='NPZ state hash does not match event'))
            if expected_curve is not None:
                e=expected_by_file.get(packet.name)
                if e is None or e['file_sha256']!=protected[str(packet)] or e['state_sha256']!=digest:
                    issues.append(dict(job=job,file=packet.name,error='Actual NPZ differs from prior checkpoint analysis'))
            if draws in result:issues.append(dict(job=job,draws=draws,error='Duplicate draw checkpoint'))
            result[draws]=digest
        if not result:issues.append(dict(job=job,error='No checkpoint NPZ files'))
        return result
    observed_states={c['job']:packet_states(c['job'],curves[c['job']]) for c in observed}
    results=[];comparisons=[];mechanism_comparisons=[]
    for c in reserve:
        job=c['job'];folder=runs/job
        raw=read_json(folder/'result.json');local=read_json(folder/'cell.json')
        if local!=c:issues.append(dict(job=job,error='RESERVE summary differs from cell.json'))
        budget=read_json(folder/'observer/RESERVE.json')
        if budget['reserve_s']!=.25 or budget['original_engine_budget_s']-budget['reduced_engine_budget_s']!=.25 or budget['construction_cutoff_advance_s']!=.125:
            issues.append(dict(job=job,error='Reserve budget differs from once-frozen declaration',record=budget))
        if c['outer_s']!=20 or c['inner_s']!=19.5:
            issues.append(dict(job=job,error='Outer/public diagnostic contract changed'))
        arm=('BASE_' if c['arm']=='baseline' else 'PGM_')+c['policy'].upper()
        vf=dict(protocol=f['old_output_protocol'],budget_s=c['outer_s'],pgm_allowance_s=c['inner_s'])
        checked=benchmark_validity.check_public_output(vf,folder/'result.json',task,f['contracts'][arm],c['receipt'])
        if not checked.get('output_valid') or not checked.get('contract_valid'):
            issues.append(dict(job=job,error='Public output validation failed',validation=checked))
        if checked!=c['validation']:
            issues.append(dict(job=job,error='Replayed validation differs from recorded validation',differences=difference(checked,c['validation'])))
        rows=raw.get('answers') or []
        published=[x for x in rows if x.get('guarantee')!='NOT_PUBLISHED']
        if len(published)!=raw.get('published'):
            issues.append(dict(job=job,error='Published inventory mismatch',count=len(published),recorded=raw.get('published')))
        if published and (raw.get('hard_deadline_respected') is not True or raw.get('wall_s',math.inf)>19.5 or raw.get('api_hard_deadline_respected') is not True or raw.get('api_wall_s',math.inf)>raw.get('requested_budget_s',0)):
            issues.append(dict(job=job,error='Late or contradictory published output'))
        clean,removed,first=first_mechanism(job)
        natural=[x for x in events(job) if x.get('event')=='natural_sets']
        if first and (first.get('context') or {}).get('requested_budget_s')!=budget['reduced_engine_budget_s']:
            issues.append(dict(job=job,error='Observed engine budget differs from reserve wrapper record'))
        rs=packet_states(job)
        matches=[x for x in observed if x['arm']==c['arm'] and x['seed']==c['seed']]
        assert len(matches)==2
        own_comparisons=[];own_mechanisms=[]
        for other in matches:
            os=observed_states[other['job']];common=sorted(set(rs)&set(os))
            bad=[n for n in common if rs[n]!=os[n]]
            comp=dict(reserve_job=job,observed_job=other['job'],shared_checkpoint_count=len(common),
                      first_shared_draws=common[0] if common else None,last_shared_draws=common[-1] if common else None,
                      all_shared_states_bitwise_equal=bool(common) and not bad,mismatching_draws=bad,
                      actual_npz_verified=True)
            comparisons.append(comp);own_comparisons.append(comp)
            oc,oremoved,_=first_mechanism(other['job']);diff=difference(clean,oc)
            mc=dict(reserve_job=job,observed_job=other['job'],structural_mechanism_equal=not diff,
                    removed_time_keys_only=['recognition_s','seconds'],reserve_removed_times=removed,
                    observed_removed_times=oremoved,differences=diff)
            mechanism_comparisons.append(mc);own_mechanisms.append(mc)
        receipt=c['receipt']
        terminal_clean=bool(receipt['outcome']=='COMPLETED' and receipt['returncode']==0 and receipt['wall_s']<=20 and receipt.get('cleanup_unresolved') is False and receipt.get('group_empty_at_receipt') is True and receipt.get('nested_groups_live_at_receipt')==0)
        if not terminal_clean:issues.append(dict(job=job,error='Unclean terminal receipt'))
        results.append(dict(job=job,arm=c['arm'],seed=c['seed'],outcome=raw.get('outcome'),
            complete=c['complete'],published=len(published),K=raw.get('K'),
            partial_coordinates=len(published) if len(published)<raw.get('K',0) else 0,
            public_validation=checked,terminal_clean=terminal_clean,
            outer_receipt_wall_s=c['wall_s'],cli_wall_s=raw.get('wall_s'),api_wall_s=raw.get('api_wall_s'),
            api_requested_budget_s=raw.get('requested_budget_s'),reserve_budget=budget,
            block_attempts=[x for x in raw.get('attempts',[]) if x.get('backend')=='block'],
            natural_checks=len(natural),latest_natural=natural[-1] if natural else None,
            shared_states_equal=all(x['all_shared_states_bitwise_equal'] for x in own_comparisons),
            first_natural_mechanisms_equal=all(x['structural_mechanism_equal'] for x in own_mechanisms),
            late_published_rows=bool(published and (raw.get('hard_deadline_respected') is not True or raw.get('api_hard_deadline_respected') is not True))))
    # Summary of observed cells only: rates describe instrumentation, never a
    # replacement for current or historical unobserved performance results.
    observed_timing=[]
    for c in observed:
        natural=[x for x in events(c['job']) if x.get('event')=='natural_sets']
        first,last=natural[0],natural[-1]
        ctx=last.get('context') or {};firstctx=first.get('context') or {}
        phases=firstctx.get('phases_s') or {}
        phase_sum=sum(v for v in phases.values() if isinstance(v,(float,int)) and not isinstance(v,bool) and math.isfinite(v))
        stream_s=ctx.get('stream_s');draws=last['draws'];cpu=last['process_cpu_since_install_s'];wall=last['observer_elapsed_s']
        records=dict(job=c['job'],arm=c['arm'],seed=c['seed'],outer_s=c['outer_s'],complete=c['complete'],
            returned_rows=c.get('published'),outer_wall_s=c['wall_s'],last_observer_wall_s=wall,
            last_observer_cpu_s=cpu,cpu_to_wall_ratio=cpu/wall if wall>0 else None,
            last_natural_draws=draws,last_solve_elapsed_s=ctx.get('solve_elapsed_s'),
            stream_s=stream_s,draws_per_stream_s=draws/stream_s if stream_s and stream_s>0 else None,
            draws_per_solve_elapsed_s=draws/ctx['solve_elapsed_s'] if ctx.get('solve_elapsed_s',0)>0 else None,
            certificate_s_before_last=ctx.get('certificate_s_before_check'),natural_checks=len(natural),
            first_natural_source_prep_phases_s=phases,source_prep_phase_sum_s=phase_sum,
            source_prep_phase_sum_note='Sum of existing phase timers at first natural check; not asserted disjoint or complete end-to-end time.',
            observer_measured_s=last.get('observer_measured_s'))
        observed_timing.append(records)
    prior_path=code/'documentation/performance/round3/review/BN13_DIAGNOSIS.json'
    prior=read_json(prior_path)
    prior_cells=[x for x in prior['cells'] if x.get('draws_per_s') is not None]
    timing_summary=dict(observed_cells=observed_timing,
        observed_ranges={key:numeric_range([c[key] for c in observed_timing]) for key in ['cpu_to_wall_ratio','draws_per_stream_s','source_prep_phase_sum_s','observer_measured_s']},
        original_prior_completed_cell_rates=prior_cells,
        prior_completed_rates_by_round={str(r):numeric_range([c['draws_per_s'] for c in prior_cells if c['round']==r]) for r in [2,3]},
        scope='Descriptive ratios only: restored host and observation overhead differ; no retrospective attribution of an unobserved historical worker.')
    unchanged=all(sha(path)==h for path,h in protected.items());assert unchanged
    qualified_endpoint=all(x['public_validation'].get('output_valid') and x['public_validation'].get('contract_valid') and x['terminal_clean'] for x in results)
    result=dict(schema='BN13_RESERVE_ANALYSIS_V1',script_sha256=sha(__file__),freeze_sha256=sha(runs/'FREEZE_RESERVE.json'),
        scope='Once-frozen diagnostic of earlier engine stop; no production change, no historical-gate waiver and no claim that0.25s is a universal or optimal reserve.',
        cells=results,valid_partial_coordinates=sum(x['partial_coordinates'] for x in results if x['public_validation'].get('output_valid') and x['public_validation'].get('contract_valid') and x['terminal_clean']),
        all_four_outputs_valid=qualified_endpoint,new_completion_claim=False,historical_release='HOLD',
        state_comparisons=comparisons,first_natural_mechanism_comparisons=mechanism_comparisons,
        attribution_checks_pass=all(x['all_shared_states_bitwise_equal'] for x in comparisons) and all(x['structural_mechanism_equal'] for x in mechanism_comparisons),
        construction_cutoff_advance_s=.125,engine_reserve_s=.25,observed_timing_summary=timing_summary,
        input_hashes=protected,protected_inputs_unchanged=unchanged,issues=issues,integrity_ok=not issues,
        qualifications=['The0.25-second value was selected once for a causal diagnostic and was not retuned; it is not a production optimum.',
            'Advancing the half-budget construction cutoff by0.125seconds is an intervention too; construction metadata and fixed-draw hashes are checked explicitly.',
            'Valid partial coordinates are the endpoint; no new completion or historical-preservation pass is claimed.',
            'Observer cost remains in every observed/reserve request. The original732 scored cells remain unchanged.'])
    (out/'RESERVE_ANALYSIS.json').write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n')
    lines=['# BN_13 reserve diagnostic','',result['scope'],'',
           '| Cell | Outcome | Valid delivered coordinates | CLI wall s | Shared states match | Construction metadata match |',
           '|---|---|---:|---:|---|---|']
    for c in results:lines.append(f"| {c['job']} | {c['outcome']} | {c['published']}/{c['K']} | {c['cli_wall_s']:.4f} | {c['shared_states_equal']} | {c['first_natural_mechanisms_equal']} |")
    lines+=['',f"Valid partial coordinate instances: {result['valid_partial_coordinates']}. All four outputs valid: {qualified_endpoint}. Integrity issues: {len(issues)}.",'',
            'Observed timing (instrumented; different restored host):','',
            '| Cell | CPU/wall | Draws/stream s | Recorded prep phase sum s |',
            '|---|---:|---:|---:|']
    for c in observed_timing:lines.append(f"| {c['job']} | {c['cpu_to_wall_ratio']:.4f} | {c['draws_per_stream_s']:.1f} | {c['source_prep_phase_sum_s']:.4f} |")
    lines+=['','Prior completed-cell stream rates:']
    for r,v in timing_summary['prior_completed_rates_by_round'].items():lines.append(f"- Round{r}: {v['minimum']:.1f}–{v['maximum']:.1f} draws/s ({v['n']} completed cells).")
    lines+=['','Qualifications:','']+['- '+x for x in result['qualifications']]+['']
    (out/'RESERVE_ANALYSIS.md').write_text('\n'.join(lines))
    print(json.dumps(dict(integrity_ok=not issues,cells=len(results),issues=len(issues),valid_partial_coordinates=result['valid_partial_coordinates'],all_four_outputs_valid=qualified_endpoint,attribution_checks_pass=result['attribution_checks_pass'])))
    return 0 if not issues else 2


if __name__=='__main__':raise SystemExit(main())
