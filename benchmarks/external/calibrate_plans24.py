"""Reproducible nonnegative phase fits from exposed, forced round-23 receipts.

No task identity is a regressor. Coefficients forecast seconds, never correctness.
"""
import hashlib, itertools, json, sys
from pathlib import Path
import numpy as np


def fit(rows):
    a = np.array([x for x, y in rows], dtype=float); b = np.array([y for x, y in rows])
    scale = np.maximum(a.max(axis=0), 1); a = a / scale
    best = (float('inf'), None)
    for mask in itertools.product((False, True), repeat=a.shape[1]):
        ix = np.flatnonzero(mask); c = np.zeros(a.shape[1])
        if len(ix): c[ix] = np.linalg.lstsq(a[:, ix], b, rcond=None)[0]
        if min(c) < 0: continue
        loss = float(np.sum((a @ c-b)**2))
        if loss < best[0]: best = loss, c / scale
    coeff = best[1].tolist(); predicted = np.array([x for x,y in rows]) @ best[1]
    return dict(coefficients=coeff, samples=len(rows), rmse_seconds=float(np.sqrt(best[0]/len(rows))),
                max_underprediction_seconds=float(max(b-predicted)), units='seconds')


def main():
    panels=[Path(p) for p in sys.argv[1:-1]]; out=Path(sys.argv[-1]); groups={k:[] for k in
      ('front_end','startup_return','source','validation_publication','signed_check','signed_global','signed_recovery','native')}
    hashes=[]
    for panel in panels:
        for line in (panel/'CELLS.jsonl').read_text().splitlines():
            r=json.loads(line)
            if r['arm'] not in ('FORCED_BLOCK','FORCED_STRUCTURAL') or not r['complete']: continue
            p=panel/'cells'/r['job']/'result.json'; raw=p.read_bytes(); hashes.append(hashlib.sha256(raw).hexdigest()); d=json.loads(raw)
            a=d['attempts'][0]; t=a['worker_timings']; meta=d['planning']; entries=meta['source_entries']; k=meta['query_contract']['requested_coordinates']
            groups['front_end'].append(([1],max(0,r['wall_s']-sum(d['phase_timings'].values()))))
            groups['startup_return'].append(([1],max(0,a['wall_s']-a['worker_wall_s'])))
            groups['source'].append(([1,entries],t['source_parse_s']))
            groups['validation_publication'].append(([1,k],max(0,a['worker_wall_s']-sum(t.values()))+t['normalization_s']+d['phase_timings']['publication_s']))
            s=a['mechanism'].get('evidence_expansion')
            if s and s.get('status')=='APPLIED':
                q=s['query_plan']; factor=max(1,s['max_root_denominator_bits']/64)
                groups['signed_check'].append(([1,entries],s['recognition_s']))
                groups['signed_global'].append(([1,s['subsets']*s['roots']*factor,q['root_recovery_updates']*factor],s['normalizer_and_root_queries_s']))
                groups['signed_recovery'].append(([1,q['prefix_steps']*factor,q['gate_recovery_updates']*factor],s['prefix_queries_s']))
            if r['arm']=='FORCED_STRUCTURAL':
                n=a['mechanism'].get('stats',{}).get('native_exact',{}); f=n.get('physical_forecast')
                if f:
                    groups['native'].append(([1,entries,k,f['sum_product']],t['adapter_s']))
    data=dict(schema='pgm.complete-plan-costs/1', source='exposed round-23 forced-arm phase receipts; nonnegative least squares; no identity features',
       receipt_count=len(hashes), receipt_hashes_sha256=hashlib.sha256('\n'.join(sorted(hashes)).encode()).hexdigest(),
       phases={k:fit(v) for k,v in groups.items()}, limitation='host-dependent forecasts, not bounds; all actual phases charged and deadlines enforced independently')
    out.write_text(json.dumps(data,indent=2)+'\n'); print(json.dumps(data,indent=2))

if __name__=='__main__': main()
