"""Additional tabulation of retained work. No model fitting, inference or rescoring."""
from fractions import Fraction as F
from math import ceil
from design import read,require
from fieldcost import CLOCK,GRID

def unpack(root,r,d):
    n,k=int(r['n']),int(r['K'])//4
    a=read(root/'primary'/r['slot']/'answer.json')
    e=n*(n-1)//2
    phases=d['common']['phases']; source=d['common']['source']; totals=d['common']['totals']
    attempts=d['common']['attempts']
    work=dict(slot=r['slot'],arm=r['arm'],n=n,key=r['key'],strength=r['strength'],scope=r['scope'],
              K=4*k,field_completion=r['field'],status=r['classification'],
              model_bytes=source['model_bytes'],entries=source['entries'],answer_bytes=source['answer_bytes'],
              sampled_RSS=r['tree_bytes'],process_peak=r['process_bytes'],
              attempts=len(attempts),cold_wall=r['cold_s'],**totals,
              **{z['name']:z['wall_s'] for z in phases})
    if source.get('support_observe_calls'):
        work.update(mask_initial_shifts=n*n,mask_initial_stride_mul=n*n,mask_initial_sub=n*n,
                    mask_observation_shifts=source['mask_shift_ops'])
    z=d['offline']
    work.update(audit_mpfr160_logs=z.get('mpfr160_log'),audit_mpfr160_log2=z.get('mpfr160_log2'),
                audit_gram_lanes=(z.get('field_proof') or {}).get('gram_product_lanes'))
    for t in attempts:
        work[t['backend']+'_s']=t['wall_s']
        if t.get('legacy'):
            a0=t['legacy']
            work.update(legacy_exact_preflight=a0['preflight']['expected'],legacy_observed=a0['preflight']['observed'],
                        legacy_witness_reason=a0['refusal'],legacy_distinct_logs=a0['distinct_logs_completed'],
                        legacy_centered_entries=a0['centered_entries'],legacy_eigvalsh=a0['eigvalsh_calls'],
                        legacy_proposal_width=a0['proposed_width'])
        if t.get('block'):
            a0=t['block']
            work.update(block_draws=a0.get('total_draws'))
            stages=a0.get('stages') or []
            if stages and all(b['completed_prefix'] for b in stages):
                draws=sum(b['completed_prefix']['draws'] for b in stages)
                work.update(block_stage_prefix_draws=draws,block_prefix_uniform64=n*draws,
                            block_prefix_index_mul=n*n*draws,block_prefix_moment_abs=4*k*draws,
                            block_prefix_center_sub=draws,block_prefix_weight_lookups=(e+n)*draws)
    if not d['field']['attempts']:return work
    wf,=d['field']['attempts']
    j=a['attempts'][wf['index']]['mechanism']['joint_field']
    M=wf['M']; m=wf['margin']
    work.update(field_s=r['field_s'],solves=wf['solves'],reported_status=j['status'],
        core_prefix=wf['core'],mpfr100_logs_if_constructed=16*e,
        gram_int64_lanes_if_constructed=(4*n)**3,coef_log64_if_constructed=k*(16*n+4),
        coef_exp64_if_constructed=4*k,coef_bytes_if_constructed=64*k*n)
    byphase={v['phase']:v.get('full_path',{}) for v in wf['phases']}
    mesh=byphase['signed_interaction_and_debits'];proposal=byphase['proposal']
    work.update(**{'mesh_'+z:mesh[z] for z in ('eligible','orientations','vertices','neighbors','tiles','integer_dot_products_lanes')},
                **{'fit_'+z:proposal[z] for z in ('matrix_dimension','projection_steps','solve_dimension_cubes','softmax_exp64')})
    if not m or not M:return work
    m=F(m);eta=8*m/(1+8*m);U=ceil((F(347,1000)*j['B']+18)*n/m)
    require(j['burn']==j['burn_completed']==U and F(j['eta'])==eta and j['stride']==8*n,'burn relation')
    require(M%128==0 and M<=CLOCK[-1] and j['random_uint64_consumed']==U+8*n*M,
            'whole native batches')
    require(j['spectral_work']['dimension']==4*n and
            j['spectral_work']['eigensolves'] in ((1,) if n==128 else (1,24)),'reported fitting branch')
    q=j['proof'];scores=q['score_ticks']
    require(len(scores)==len(q['cost_ticks'])==n and 1-F(max(scores),4*GRID)==m==F(q['m']),'margin components')
    require(len(j['padding_ticks'])==k and all(len(t)==4 and min(t)>=0 and max(t)<=32*2**22 for t in j['padding_ticks']),'support range')
    hist=j['history']
    require([v[0] for v in hist]==[x for x in CLOCK if x<=M] and
            all(0<=v[1]<=GRID and (v[1]*200>GRID or (j['status']=='CERTIFIED' and v[0]==M)) for v in hist),'look prefix')
    work.update(reconciled_prefix=True,proof_embedded='gram_b64' in j,retained_sums='reciprocal_sum_ticks' in j,
                reached_looks=len(hist),chain_words=j['random_uint64_consumed'],refill_bytes=wf['refill_bytes'],
                **{x+'_s':j['spectral_work'][x+'_s'] for x in ['row_build','fit','check']})
    phase=next(z['work'] for z in wf['phases'] if z['phase']=='trajectory')
    require(sum(phase[x] for x in ('burn_products','stride_products','snapshot_products','correction_products'))==wf['core'],'lane identity')
    work.update(**{p:v for p,v in phase.items() if not isinstance(v,list)})
    return work
