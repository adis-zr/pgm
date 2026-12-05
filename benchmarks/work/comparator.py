"""Contextual libDAI check; no unmeasured operation-equivalence claim."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path
import subprocess
import sys
from benchmarks.external.promedas28 import save,sha,clean_completed
from pgm.model.uai import read_uai


def run(a):
    inv=json.loads(a.inventory.read_text());a.out.mkdir(parents=True,exist_ok=False)
    q=json.loads(a.qualification.read_text())
    if not q['all_ok'] or q['binary_sha256']!=sha(a.binary):raise ValueError('unqualified libDAI')
    refs={t['model_name']: (j['id'],t) for j in json.loads((a.reference/'FREEZE.json').read_text())['jobs']
          for t in [j['task']] if t['x']==t['total_variables'] and j['arm']=='AUTO'}
    records=[]
    for item in inv['models']:
        name=item['name'];model,binding=read_uai(item['model']);cards=model['cards']
        job,t=refs[name];ref=json.loads((a.reference/job/'result.json').read_text())
        if ref['outcome']!='COMPLETE':raise ValueError('missing full reference: '+name)
        answers={(r['variable'],r['state']):(F(r['lo']),F(r['hi'])) for r in ref['answers']}
        for arm,alg in [('JTREE','JTREE[inference=SUMPROD,updates=HUGIN,maxmem=3221225472]'),
                        ('BP','BP[inference=SUMPROD,updates=SEQMAX,logdomain=0,tol=1e-9,maxiter=10000,damping=0.0,maxtime=7]')]:
            folder=a.out/(name+'-'+arm);folder.mkdir();mar=folder/'output.MAR';side=folder/'side.json'
            cmd=[str(a.binary),item['model'],item['model']+'.evid',str(mar),str(side),alg]
            sup=[sys.executable,str(Path(__file__).parents[1]/'external/strict_supervisor.py'),
                '--ledger',str(folder/'RECEIPTS.jsonl'),'--scope','work28-libdai','--job',folder.name,
                '--timeout','8','--mem-gib','3','--interval','.02','--',*cmd]
            save(folder/'launch.json',dict(command=cmd,binding=binding,binary_sha256=q['binary_sha256']))
            with (folder/'stdout.log').open('w') as out,(folder/'stderr.log').open('w') as err:
                p=subprocess.run(sup,stdout=out,stderr=err)
            receipts=[json.loads(s) for s in (folder/'RECEIPTS.jsonl').read_text().splitlines()]
            receipt=[r for r in receipts if r.get('kind')=='RECEIPT'][-1]
            record=dict(model=name,arm=arm,returncode=p.returncode,complete=False,receipt=receipt)
            if mar.exists() and p.returncode==0 and clean_completed(receipt,8):
                ts=mar.read_text().split();cursor=2
                if ts[0]!='MAR' or int(ts[1])!=len(cards):raise ValueError('bad comparator inventory')
                lower=upper=F(0)
                for v,c in enumerate(cards):
                    if int(ts[cursor])!=c:raise ValueError('bad comparator cardinality')
                    cursor+=1
                    for state in range(c):
                        point=F(ts[cursor]);cursor+=1
                        if not 0<=point<=1:raise ValueError('invalid comparator probability')
                        if (v,state) in answers:
                            lo,hi=answers[v,state];lower=max(lower,lo-point,point-hi,F(0));upper=max(upper,abs(lo-point),abs(hi-point))
                if cursor!=len(ts):raise ValueError('trailing comparator output')
                record.update(complete=True,error_lower_bound=float(lower),error_upper_bound=float(upper),
                              demonstrably_outside_epsilon=lower>F(1,200),side=json.loads(side.read_text()))
            records.append(record);print(json.dumps({k:v for k,v in record.items() if k not in ('receipt','side')}),flush=True)
            save(a.out/'CELLS.json',records)
    summary={arm:dict(cells=sum(r['arm']==arm for r in records),complete=sum(r['arm']==arm and r['complete'] for r in records),
         outside_epsilon=sum(r['arm']==arm and r.get('demonstrably_outside_epsilon',False) for r in records),
         worst_error_lower_bound=max((r.get('error_lower_bound',0) for r in records if r['arm']==arm),default=0))for arm in ('JTREE','BP')}
    save(a.out/'SUMMARY.json',summary)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('inventory','reference','qualification','binary','out'):p.add_argument('--'+name,type=Path,required=True)
    run(p.parse_args())
