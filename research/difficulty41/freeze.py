"""Record a prospective boundary. No experiment import or execution."""
from generate import doc, repo, root, sha, load, save
import subprocess,sys,time,datetime
def git(*args): return subprocess.check_output(['git',*args],cwd=repo,text=True).strip()
def commit(ref):
    return dict(zip(['commit','root','src','tests'],git('rev-parse',ref,ref+'^{tree}',ref+':src',ref+':tests').split()))
if __name__=='__main__':
    stage=sys.argv[1]
    base=commit('b18d74d7f3ceea9bf87557e87b4a7a9196b2cf17')
    inv=load(doc/'INVENTORY.json')
    assert base['root']=='ff9f083b68c99278287259370b1c1fac9cb75738'
    assert base['src']=='3fcca0a90d151b2f0d6d058199a40aa63c817007' and base['tests']=='8e217320b5cfd9ab85fdcc9f75d1af1f0ddba281'
    assert sha(doc/'CONTRACT.txt')=='58993fb44bd5233f26e9731677928f4098f946ce67767749e718d9075d371eb9'
    d=dict(base=base,stage=stage,at_monotonic=time.monotonic(),utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        inventory=sha(doc/'INVENTORY.json'),order=[x['id'] for x in inv['evaluation']],
        installation=sha(root/'setup/identity.json'),contract=sha(doc/'CONTRACT.txt'),
        setups={str(x.relative_to(root)):sha(x) for x in (root/'setup').rglob('*') if x.is_file()})
    assert all(sha(root/k)==h for k,h in inv['external'].items())
    assert inv['fixtures']=={p.name:sha(p) for p in (doc/'fixtures').iterdir()}
    d.update(fixtures=inv['fixtures'],confirmation_slots=inv['confirmation_slots'],selection_rule=inv['selection'],
             harness={f.name:sha(f) for f in (repo/'research/difficulty41').iterdir() if f.is_file()})
    if stage=='A':
        assert not (root/'ledger.jsonl').exists()
        d['live_main']=(root/'provenance/git.log').read_text().splitlines()[1]
        print(d['live_main'])
    else:
        assert stage=='B' and not git('status','--porcelain')
        d['checked_head']=commit('HEAD')
        d['freeze_a']=commit(sys.argv[2])
        d['prefix']=[load(root/'runs'/x['id']/'terminal.json')['id'] for x in inv['tests']+[load(a)['job'] for a in sorted(doc.glob('AMENDMENT*.json'))]]
        assert all(load(root/'runs'/n/'terminal.json')['status']=='COMPLETED' for n in d['prefix'])
        d['prefix_ledger']=sha(root/'ledger.jsonl')
        for k in ['inventory','order','base','installation','contract','setups']:assert d[k]==load(doc/'FREEZE_A.json')[k]
    save(doc/('FREEZE_'+stage+'.json'),d)
