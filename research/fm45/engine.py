"""FM45. Experimental controller for strictly positive pairwise UAI models."""
import argparse,sys,time,math,resource,json
from fractions import Fraction as F
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'fm44'))
import numpy as np
import geometry as geom
from geometry import read,require,ONE
import gap45,stream45
now=time.perf_counter

def patterns(k,free,logs,policy):
    # Constrained Kruskal on the span of pairwise log odds.
    single=[(i,) for i in free]
    if policy=='single':return [single]
    edges=sorted([(int(np.ptp(L[:,None,:]-L[None,:,:],axis=2).max())/ONE,i,j)
                  for (i,j),L in logs.items() if np.max(abs(L))>=ONE//8],reverse=True)
    def forest(threshold,cap):
        parent={i:(i,) for i in free}
        for value,i,j in edges:
            if value<threshold:break
            x,y=parent[i],parent[j]
            if x==y or len(x)+len(y)>cap:continue
            if math.prod(k[v]for v in x+y)>16:continue
            both=tuple(sorted(x+y))
            for v in both:parent[v]=both
        return sorted(set(parent.values()))
    if policy=='pair':return [geom.groups(free,k,logs,'adaptive')]
    pool=[single,forest(1.,4),forest(1.,2)]
    if edges and edges[0][0]>.55:pool.append(forest(.55,4))
    return [g for i,g in enumerate(pool)if g not in pool[:i]]

def finish_public(a,out,start,deadline):
    require(a.route=='auto' and not a.no_public,'no admissible plan')
    from public45 import public
    q='all' if a.variables=='all' else list(map(int,a.variables.split(',')))
    t=now();remaining=deadline-t-.09
    require(remaining>.1,'no fallback allowance')
    out.update(continuation_budget=remaining,construction_s=t-start)
    z=public(a.model,q,a.epsilon,a.delta,a.seed,remaining)
    require(all(z['binding'][x]==out['binding'][x] for x in ('model_sha256','evidence_sha256')),'public binding')
    out['public_result']=z
    out.update(route='public',complete=z['complete'],published=z['published'] if z['complete'] else 0,outcome=z['outcome'],
               worst_radius=z['worst_radius'],positive_mass_witness=z['positive_mass_witness'])
    if z['complete']:out['answers']=z['answers']


def solve(a,out,start):
    eps=F(a.epsilon);delta=F(a.delta)
    require(0<eps<1 and 0<=delta<1 and 0<=a.seed<2**64 and a.budget>0,'contract')
    deadline=start+a.budget
    cutoff=start+a.budget*.28
    k,free,tabs,binding=read(a.model)
    q=set(free if a.variables=='all' else map(int,a.variables.split(',')))
    require(q and q.issubset(free) and (a.variables=='all' or len(q)==len(a.variables.split(','))),'query')
    out.update(binding=binding,variables=sorted(q),K=sum(k[i]for i in q),parse_s=now()-start,
               positive_mass_witness=True,plans=[])
    choices=[];cut=None
    if a.route!='pac' and all(k[i]==2 for i in free):
        import split
        cut=split.partition(free,tabs,q)
        if cut:
            A,B,R=cut
            cells=(1<<(len(A)+len(B)))*len(R)
            rec=(1<<(len(A)+len(B)))*len(q.intersection(R))
            estimate=.012+cells*3.5e-10+rec*1.8e-10
            desc=dict(kind='split',cover=len(A)+len(B),sum_cells=cells,response_cells=rec,pred_s=estimate)
            out['plans'].append(desc)
            choices.append((estimate,desc,None))
    if a.route=='split':require(cut,'ineligible split')
    try_pac=(a.route!='split' and delta and (not cut or estimate>.2))
    if try_pac:
        from reduce45 import reduce
        nodes,target,dec,trace=free,tabs,{},None
        if not a.no_elim:
            rt=now()
            nodes,target,dec,trace=reduce(k,free,tabs,q)
            out.update(reduce_s=now()-rt,preflight_eliminated=len(free)-len(nodes))
        logs=geom.centered(target)
        regions=patterns(k,nodes,logs,a.regions)
        for gr in regions:
            if now()>cutoff:break
            t=now();item=dict(kind='pac',groups=gr,proofs=[])
            out['plans'].append(item)
            try:
                best=None
                for mode in (['sharp','color'] if a.method=='auto' else [a.method]):
                    if mode=='color' and (len(gr)!=len(nodes) or len(gr)<2):continue
                    if mode=='color' and best and float(best[0])>.16 and max(k)>2:continue
                    if now()>cutoff:break
                    stamp=now()
                    try:
                        if mode=='color':
                            import color45
                            obj=color45.construct(k,gr,target)
                        else:obj=gap45.construct(k,gr,logs,mode,not a.no_fit)
                        m,proof,witness,stats=obj
                        item['proofs'].append(dict(method=mode,margin=float(m),stats=stats,wall=now()-stamp))
                        if m>0 and (not best or m>best[0]):best=obj
                    except (ValueError,OverflowError,np.linalg.LinAlgError) as err:
                        item['proofs'].append(dict(method=mode,reason=str(err),wall=now()-stamp))

                require(best is not None,'no positive margin')
                m,proof,witness,_=best
                require(now()<cutoff,'planning allowance')
                package=stream45.tables(k,gr,target,q,dec)
                forecast=stream45.pilot(package,m,eps,delta,cutoff)
                item.update(**forecast,method=proof['mode'],margin=float(m))
                choices.append((item['pred_s'],item,(package,m,gr,witness,proof,trace)))
            except (ValueError,OverflowError) as err:item['reason']=str(err)
            item['wall']=now()-t
    out['plan_s']=now()-start
    for forecast,item,plan in sorted(choices,key=lambda x:x[0]):
        if plan is None:
            try:
                split.integrate(cut,tabs,q,out,start,deadline,eps)
                out['selected']=out['plans'].index(item)
                return
            except ValueError as err:
                item['failure']=str(err)
                if now()>cutoff:raise
                continue
        out['selected']=out['plans'].index(item)
        # First and only use of the request's sampling seed.
        stream45.run(*plan,a,out,start,deadline)
        return
    finish_public(a,out,start,deadline)

def main():
    start=now()
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('model');p.add_argument('--variables',default='all')
    p.add_argument('--budget',type=float,default=19.5);p.add_argument('--seed',type=int,default=4001)
    p.add_argument('--epsilon',default='1/200');p.add_argument('--delta',default='1/1000000')
    p.add_argument('--route',choices=['auto','split','pac'],default='auto')
    p.add_argument("--regions",choices=["auto","single","pair"],default="auto");p.add_argument("--method",choices=["auto","color","sharp","plain"],default="auto")
    p.add_argument("--no-elim",action="store_true");p.add_argument("--no-public",action="store_true")
    p.add_argument('--witness');p.add_argument('--no-fit',action='store_true');p.add_argument('--output')
    a=p.parse_args()
    out=dict(request=vars(a),complete=False,published=0,points={},positive_mass_witness=False)
    try: solve(a,out,start)
    except (ValueError,StopIteration,ZeroDivisionError,OverflowError,np.linalg.LinAlgError) as exc:
        out.update(outcome='REFUSED',reason=str(exc) or type(exc).__name__,complete=False,points={},published=0)
    out.update(api_s=now()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    if out['api_s']>a.budget:out.update(outcome='LATE',complete=False,points={},published=0)
    payload=json.dumps(out,separators=(',',':'),allow_nan=False)
    if a.output:Path(a.output).write_text(payload+'\n')
    else: print(payload)
if __name__=='__main__':main()
