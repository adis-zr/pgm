"""Paired publication-only cost and exact-work comparison; no inference timing claims."""
import argparse
import importlib.util
import json
from pathlib import Path
import statistics
import time
from fractions import Fraction as F

from benchmarks.external.closeout22 import source,sha,save
from pgm.model.uai import read_uai


def module(root,name):
    spec=importlib.util.spec_from_file_location(name,root/'src/pgm/validation/publication.py')
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def old_radius(rows):
    return max((float(max(F(r['point'])-F(r['lo']),F(r['hi'])-F(r['point'])))
                for r in rows if r['guarantee']!='NOT_PUBLISHED'),default=None)


def main(a):
    a.out.mkdir(parents=True,exist_ok=False)
    before=source(a.before);after=source(a.after)
    mods={'BEFORE':module(a.before,'before_publication'),'AFTER':module(a.after,'after_publication')}
    led=[json.loads(l) for l in (a.prior/'CELLS.jsonl').read_text().splitlines()]
    cases=('Promedus_14--all','Promedus_19--all','Promedus_11--all','Promedus_32--single')
    records=[];counts=[];inputs=[]
    for case in cases:
        cell=next(r for r in led if r['arm']=='CANDIDATE' and r['task']==case and r['replicate']==1)
        p=a.prior/'cells'/cell['job']/'result.json';raw=json.loads(p.read_text())
        rows=raw['answers'];inventory=[(r['variable'],r['state']) for r in rows]
        model,binding=read_uai(Path(raw['input']))
        assert binding==raw['binding']
        full_inventory=[(v,s) for v,c in enumerate(model['cards']) if v not in model['evidence'] for s in range(c)]
        inputs.append(dict(case=case,path=str(p),sha256=sha(p),rows=len(rows)))
        def normalize(m):return m.normalize_result(raw,full_inventory,raw['binding'],F(raw['epsilon']), publication_inventory=inventory)
        def controller(m):
            chosen={}
            for r,key in zip(rows,inventory):
                x=m.accepted_row(r,raw['mode'],F(raw['epsilon']))
                if x is not None:m.merge_row(chosen,key,x)
            output=list(chosen.values())
            radius=m.max_published_radius(output) if hasattr(m,'max_published_radius') else old_radius(output)
            return chosen,radius
        for label,fn in [('normalize',normalize),('controller',controller)]:
            expected=fn(mods['BEFORE']);assert fn(mods['AFTER'])==expected
            for arm,m in mods.items():
                total=[0]
                def counted(v=0,*args):
                    if isinstance(v,str):total[0]+=1
                    return F(v,*args)
                m.F=counted
                # old radius is outside the loaded module; count its four fields explicitly.
                try:assert fn(m)==expected
                finally:m.F=F
                if label=='controller' and arm=='BEFORE':total[0]+=4*len(expected[0])
                counts.append(dict(case=case,phase=label,arm=arm,string_parses=total[0]))
            for rep in range(6):
                for arm in (('BEFORE','AFTER') if rep%2==0 else ('AFTER','BEFORE')):
                    wall=time.perf_counter();cpu=time.process_time()
                    for _ in range(20):actual=fn(mods[arm])
                    elapsed=time.perf_counter()-wall;used=time.process_time()-cpu
                    assert actual==expected
                    records.append(dict(case=case,phase=label,arm=arm,rep=rep+1,repetitions=20,
                                        wall_per_call_s=elapsed/20,cpu_per_call_s=used/20))
                    with (a.out/'CELLS.jsonl').open('a') as stream: stream.write(json.dumps(records[-1])+'\n')
    assert source(a.before)==before and source(a.after)==after
    summary=[]
    for case in cases:
        for phase in ('normalize','controller'):
            values={arm:statistics.median(r['wall_per_call_s'] for r in records if r['case']==case and r['phase']==phase and r['arm']==arm) for arm in mods}
            summary.append(dict(case=case,phase=phase,**values,ratio=values['AFTER']/values['BEFORE']))
    save(a.out/'RESULT.json',dict(before=before,after=after,inputs=inputs,records=records,counts=counts,
                                summary=summary,outputs_identical=True,harness_sha256=sha(__file__)))
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for arg in ('before','after','prior','out'):p.add_argument('--'+arg,type=Path,required=True)
    main(p.parse_args())
