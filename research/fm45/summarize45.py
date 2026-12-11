"""Matched completion, accuracy, timing and planning diagnostics. Writes JSON to stdout."""
import csv, json, statistics as st, sys
from pathlib import Path
from collections import Counter
from fractions import Fraction as F
root=Path(sys.argv[1])
R=list(csv.DictReader((root/'results.csv').open()))
arm=lambda x,a:[r for r in x if r['arm']==a]
hit=lambda x:[r for r in x if r['complete']=='1']
num=lambda x,k:[float(r[k]) for r in x if r[k]!='']
def metric(x):
    return None if not x else dict(n=len(x),min=min(x),median=st.median(x),max=max(x),total=sum(x))
def ident(r):return r['id'].rsplit('-',1)[0]
def paired(x,y):
    A={ident(r):r for r in x};B={ident(r):r for r in y}
    assert len(x)==len(A)==len(B)==len(y) and set(A)==set(B)
    for i in A:
        assert all(A[i][k]==B[i][k] for k in ('hash','evidence_hash','seed','eps','delta','K','outer','scope','rep'))
    ax=set(map(ident,hit(x)));ay=set(map(ident,hit(y)))
    speeds={i:float(B[i]['owned'])/float(A[i]['owned']) for i in sorted(ax&ay)}
    return dict(n=len(x),ours=len(ax),theirs=len(ay),gains=sorted(ax-ay),losses=sorted(ay-ax),
        joint_speed_ratio=metric(list(speeds.values())),slower=[k for k,v in speeds.items() if v<1],
        slower_threshold=[k for k,v in speeds.items() if v<.8 and float(A[k]['owned'])-float(B[k]['owned'])>.1])
def audit(x):
    f=arm(x,'fm45')
    y=hit(f);z=[r for r in y if r['route']=='pac']
    t=[r for r in y if r['truth']=='1']
    ratio=[(float(r['burn_s'])+float(r['stream_s']))/float(r['pred']) for r in z]
    return dict(calls=len(f),success=len(y),failures=[r['id'] for r in f if r['complete']=='0'],
        exact_calls=len(t),exact_coordinates=sum(int(r['K']) for r in t),
        reference_error=max(num(t,'worst_error'),default=None),routes=Counter(r['route'] for r in y),
        methods=Counter(r['method'] for r in z),peak_mib=max(num(f,'rss_mib')),successful_s=metric(num(y,'owned')),
        failed_s=metric(num([r for r in f if r['complete']=='0'],'owned')),
        pac_build_share=metric([float(r['construct'])/float(r['owned']) for r in z]),
        pac_discarded_s=metric(num(z,'discarded')),pilot_steps=sum(num(f,'pilot_steps')),
        actual_to_pilot=metric(ratio),within_factor_two=sum(.5<=q<=2 for q in ratio),
        controls={a:paired(f,arm(x,a)) for a in ('fm44','auto','response') if len(arm(x,a))==len(f)})
def compare_split():
    data=[]
    for name in ('W44','W48','W52','W56','W60','S48'):
        def raw(a):return json.loads((root/'raw'/f'{name}-A-0-{a}.json').read_text())
        z=raw('split')
        assert z['complete']
        for a in ('fm45','fm44','pac'):
            d=raw(a)
            if not d['complete'] or d['route']!='pac':continue
            assert d['scale']==z['scale'] and z['binding']==d['binding']
            gaps=[];dists=[]
            for i,X in z['boxes'].items():
                for j,(lo,hi) in enumerate(X):
                    l,u=d['boxes'][i][j]
                    gaps.append(min(lo-l,u-hi))
                    p=d['points'][i][j]
                    dists.append(max(p-lo,hi-p))
            assert min(gaps)>=0
            data.append(dict(model=name,arm=a,coordinates=len(gaps),max_distance=max(dists)/z['scale'],
                             min_slack=min(gaps)/z['scale']))
    return data
if (root/'inputs'/'ladder.json').exists():
    out=dict(overall=audit(R),scale={s:audit([r for r in R if r['model'][4:]==s])for s in ('50','60','70','75','80')})
else:
    fresh=[r for r in R if r['part']=='fresh45']
    broad=[r for r in fresh if r['scope']=='A' and r['rep']=='0']
    old=[r for r in R if r['part']!='fresh45']
    hist=list(csv.DictReader((root/'baseline.csv').open()))
    out=dict(all=audit(R),history=audit(old),fresh=audit(fresh),first=audit(broad),
             original={a:paired(arm(old,'fm45'),arm(hist,a)) for a in ('new','auto')},
             groups={k:audit([r for r in broad if r['family']==k]) for k in sorted(set(r['family'] for r in broad))},
             split_containment=compare_split())
    for a in ('BP_FAST','JTREE'):
        b=arm(broad,a);t=[r for r in b if r['truth']=='1' and r['outcome']=='POINT']
        out[a]=dict(outcomes=Counter(r['outcome'] for r in b),matched_points=len(t),
            point_hits=sum(r['point_test']=='True' for r in t),errors={r['model']:float(r['worst_error']) for r in t})
print(json.dumps(out,indent=1))

