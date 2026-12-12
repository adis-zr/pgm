import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from design import *
from fieldaudit import source,verify_reconstruction
def check(root,stem):
    n=int(stem.split('-')[0])
    rec=read(root/'reconstruction'/('r'+stem)/'answer.json')
    b,t,B=source(root/'inputs'/(stem+'.uai'),n)
    require(b==rec['binding'],'construction source')
    a=rec['mechanism']['joint_field']
    verified=verify_reconstruction(a,t,B,n,b)
    matches={}
    for r in schedule():
        if r['arm']!='current' or r['stem']!=stem:continue
        p=root/'primary'/r['slot']/'answer.json'
        if not p.exists():continue
        for attempt in read(p)['attempts']:
            old=(attempt.get('mechanism') or {}).get('joint_field')
            if not old:continue
            other=dict(a)
            if r['scope']=='SINGLE' and 'single_sha256' in a:
                other.update(coefficient_sha256=a['single_sha256'],padding_ticks=[a['padding_ticks'][57*n//64]])
            keys=('B','binding','coefficient_sha256','padding_ticks','margin_m','proof','gram_b64')
            matches[r['slot']]={k:old[k]==other[k] for k in keys if k in old and k in other}
    return dict(verified=verified,matches=matches,public_credit=False)
if __name__=='__main__':print(json.dumps(check(Path(sys.argv[1]),sys.argv[2]),allow_nan=False))
