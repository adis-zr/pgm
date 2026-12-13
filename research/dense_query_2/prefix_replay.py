"""Post-seal only. Reproduce the frozen stop, never run inference or award new credit.
Usage: python -I -B prefix_replay.py path/to/research/dense_query_2 evidence
"""
import importlib.util
import json
import os
from fractions import Fraction
from pathlib import Path
import sys
import tempfile
import time

S=Path(sys.argv[1]).resolve()
E=Path(sys.argv[2]).resolve()
sys.path.insert(0,str(S))
import replay as r
import verify
from meter import read, require, sha, tree

def failure(last):
    d=E/'slots/36'
    row=r.design.schedule()[36]
    require(row['arm']=='G' and row['i']==6 and row['target']=='X' and row['slot']=='36','stop row')
    started=read(d/'start.json')
    require(started['row']==row,'assignment')
    inventory=read(d/'acquired.json')
    for p,h in inventory.items():
        require(sha(d/p)==h,'acquisition digest')
    m,q=r.design.paths(row)
    for a,b in zip([m,m+'.evid',q],['model.uai','model.uai.evid','query.json']):
        require(sha(d/b)==sha(E/'inputs'/a)==started['input_sha'][a],'inputs')
    r.loaded(d,row)
    s=read(d/'supervision.json')
    a=read(d/'audit_supervision.json')
    r.envelope(s,19.5,20.)
    r.envelope(a,180.,180.)
    require(s['ok'] and s['start']>=last and s['end']<=a['start'] and a['exit']==1
            and not a['ok'] and a['violation'] is None and not a['residual_reaped'],'audit boundary')
    require('audit failure 36' in read(E/'sealed.json')['problem'] and
            not any((d/p).exists() for p in ['audit.json','cost.json','prefix.json']),'sealed failure')
    rec=verify.decode((d/'answer.json').read_bytes())
    pub=read(d/'publication.json')
    st=s['start']
    end=rec['budget']['cutoff']
    require(s['budget_s']==19.5 and s['command'][-3:]==['G',str(st),str(end)] and
            st==rec['budget']['start'] and end==st+19.5==pub['cutoff'] and
            rec['transitions'][-1]['at']<=pub['visible']<=s['end']<=end and pub['timely'] and
            pub['bytes']==(d/'answer.json').stat().st_size,'clock or bytes')
    excess=Fraction(end)-Fraction(st)-Fraction(39,2)
    require(st<1024<end and excess==Fraction(1,2**43) and end-st!=19.5
            and 0 < end-st <= 19.5000001,'binary64 bind')
    require(verify.trace(rec) and [p['name'] for p in rec['phases']]==['bind'] and
            rec['outcome']=='REFUSE' and rec['reason']=='UNSUPPORTED: contract' and
            not rec['answers'] and not rec['calls'] and not rec['operations'] and not rec['gates']
            and 'public' not in rec and rec['guarantee']=='NONE' and
            set(read(d/'isolation.json')['sources'])=={'pgm'},'dispatch or credit')
    src,ev,query=[(d/name).read_bytes() for name in ('model.uai','model.uai.evid','query.json')]
    n,tables,target=verify.parse(src,ev,query)
    require(n==128 and target==44 and sum(map(len,tables.values()))==81424,'original')
    # The frozen verifier checks raw source, label order, digests and the
    # contract before it falls through to the missing G record.
    try:
        verify.check(src,ev,query,'G',rec,read(E/'setup/native.json'),19.5)
    except KeyError as exc:
        require(exc.args==('public',),'different exception')
    else:
        raise ValueError('expected original audit failure')
    with tempfile.TemporaryDirectory() as tmp:
        probe=Path(tmp)
        b=r.meter.monitor([sys.executable,'-I','-B',S/'audit_one.py',d,'G',
                           E/'setup/native.json'],probe,audit=True)
        for base in (probe,d):
            err=(base/'audit.err').read_text()
            require(err.rstrip().endswith("KeyError: 'public'") and "raw = d['public']" in err,
                    'wrong failure')
        require(b['exit']==1 and not b['ok'] and b['violation'] is None and
                not any((probe/p).exists() for p in ['audit.json','cost.json']),'unexpected audit')
    return dict(slot='36',source_bytes=len(src),entries=sum(map(len,tables.values())),
                start_hex=st.hex(),cutoff_hex=end.hex(),subtracted_seconds=end-st,
                exact_excess=str(excess),dispatch=False,credit=False,
                derived_field_products=0,official_cost_record=False,
                reproduced="KeyError: 'public'",recheck_s=b['cold_s'],cpu_s=b['cpu_s'],
                rss=b['peak_rss'])

def main():
    require(sys.flags.isolated and not sys.flags.optimize and
            importlib.util.find_spec('pgm') is None,'review environment')
    r.meter.CPU=min(os.sched_getaffinity(0))
    start=time.monotonic()
    files=r.hashes(E)
    controls=r.seal(E)
    require(sha(E/'sealed.json')=='791a13df3d5fb12aabe6516b54be987161701cccc8771878c79f408aa8cb0098',
            'wrong run')
    require(set(p.name for p in (E/'slots').iterdir())=={f'{i:02d}' for i in range(37)},'prefix')
    last=0
    count=0
    for root,rows in [(controls,r.design.controls()),(E,r.design.schedule()[:36])]:
        for row in rows:
            last=r.one(E,root,row,last)
            count+=1
    require(count==48,'audit inventory')
    print(json.dumps(failure(last)),flush=True)
    require(r.hashes(E)==files,'evidence changed')
    print(json.dumps(dict(matching_audits=count,controls=12,matched_scheduled=36,
        failed_audit_reproduced=1,unlaunched=11,files=files,wall_s=time.monotonic()-start,
        two_key_verdict='unresolved')),flush=True)

if __name__=='__main__':
    main()
