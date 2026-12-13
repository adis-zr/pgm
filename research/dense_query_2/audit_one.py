"""Cold offline audit. No inference package installed."""
import sys, json, importlib.util
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meter import read, write, require
import verify, cost

def run(slot, arm, native, out):
    require(importlib.util.find_spec("pgm") is None, "inference package reachable")
    model,evidence,query=[(slot/name).read_bytes() for name in ('model.uai','model.uai.evid','query.json')]
    sup=read(slot/'supervision.json')
    path=slot/'answer.json'
    if path.exists():
        rec=verify.decode(path.read_bytes())
        checked=verify.check(model,evidence,query,arm,rec,native,sup['budget_s'])
        if not (slot/'publication.json').exists() and sup['violation']:
            checked['complete']=False
        else:
            pub=read(slot/'publication.json')
            b=rec['budget']
            require(b['cutoff']==sup['start']+sup['budget_s'] and b['start']==sup['start'] and b['cutoff']==pub['cutoff'] and
                    pub['bytes']==path.stat().st_size and b['start']<=pub['visible']<=sup['end'] and
                    pub['timely']==(pub['visible']<=b['cutoff']) and read(slot/'isolation.json')['isolated'],
                    'publication or clock binding')
            if not pub['timely']: checked['complete']=False
        for part,c in rec['calls'].items():
            if 'binding' in c:
                require(verify.digest((slot/(part+'.uai')).read_bytes())==c['binding']['model_sha256'],
                        'stored submodel')
    else:
        rec=read(slot/'prefix.json') if (slot/'prefix.json').exists() else {}
        if rec:
            checked=verify.check_prefix(model,evidence,query,arm,rec,native,sup['budget_s'])
        else:
            checked=dict(complete=False,verified=False,reason='no terminal publication',gates=[],first=None,fields=[])
    write(out/'audit.json', checked)
    work=cost.account(model,evidence,json.loads(query)['sites'],rec,arm,
                      supervision=sup,audit=read(out/'audit.json'),directory=slot)
    write(out/'cost.json',work)
    require(not work['discrepancies'], str(work['discrepancies']))
    require(not any(n.split('.')[0] in ('pgm','producer') for n in sys.modules),'producer import')
    print('AUDITED',arm,checked['verified'],checked['complete'],work.get('core_products'))

if __name__=='__main__':
    run(Path(sys.argv[1]),sys.argv[2],read(Path(sys.argv[3])),Path.cwd())
