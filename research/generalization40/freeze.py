"""Record a prospective boundary. No experiment import or execution."""
from generate import doc, repo, root, sha, load, save
import subprocess,sys,time,datetime
def git(*args): return subprocess.check_output(['git',*args],cwd=repo,text=True).strip()
def commit(ref):
    return dict(zip(['commit','root','src','tests'],git('rev-parse',ref,ref+'^{tree}',ref+':src',ref+':tests').split()))
if __name__=='__main__':
    stage=sys.argv[1]
    base=commit('12cbf767d791dc3210237a2911dac32733bf4606')
    inv=load(doc/'INVENTORY.json')
    assert base['root']=='0a2a885faf6ec95d7746667ad4853fc632520f77'
    assert base['src']=='3fcca0a90d151b2f0d6d058199a40aa63c817007' and base['tests']=='8e217320b5cfd9ab85fdcc9f75d1af1f0ddba281'
    assert sha(doc/'CONTRACT.txt')=='13c79f5bcc02898d4aa9ca2305d267d8c28541bd78490f4251a38b7761ff63fa'
    d=dict(base=base,stage=stage,at_monotonic=time.monotonic(),utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        inventory=sha(doc/'INVENTORY.json'),order=[x['id'] for x in inv['evaluation']],
        installation=sha(root/'setup/identity.json'),contract=sha(doc/'CONTRACT.txt'),
        setups={str(x.relative_to(root)):sha(x) for x in (root/'setup').rglob('*') if x.is_file()})
    if stage=='A':
        assert not (root/'ledger.jsonl').exists()
        d['live_main']=git('ls-remote','origin','refs/heads/main')
        print(d['live_main'])
    else:
        assert stage=='B' and not git('status','--porcelain')
        d['checked_head']=commit('HEAD')
        d['freeze_a']=commit(sys.argv[2])
        d['prefix']=[load(root/'runs'/x['id']/'terminal.json')['id'] for x in inv['tests']+[load(a)['job'] for a in sorted(doc.glob('AMENDMENT*.json'))]]
        d['prefix_ledger']=sha(root/'ledger.jsonl')
        for k in ['inventory','order','base','installation','contract','setups']:assert d[k]==load(doc/'FREEZE_A.json')[k]
    save(doc/('FREEZE_'+stage+'.json'),d)
