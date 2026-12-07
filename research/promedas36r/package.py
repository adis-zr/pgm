"""Package a closed local delivery and rehash each archive member."""
from pathlib import Path
import hashlib,json,subprocess,tarfile,sys

ROOT=Path(sys.argv[1]).resolve();REPO=Path(sys.argv[2]).resolve()
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def git(*args,cwd=REPO):return subprocess.check_output(['git',*args],cwd=cwd,stderr=subprocess.STDOUT,text=True).strip()
def save(p,x):Path(p).write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')

def main():
    cfg=read(ROOT/'FREEZE.json');summary=read(ROOT/'analysis/SUMMARY.json')
    assert summary['all_owned_closed'] and summary['ordinary_closed_launches']==26
    assert git('status','--porcelain')=='' and git('rev-parse','HEAD:src')==cfg['src']
    branch=git('branch','--show-current');commit=git('rev-parse','HEAD')
    bundle=ROOT/'pgm-fm36r.bundle'
    git('bundle','create',str(bundle),cfg['base']+'..'+branch)
    patch=subprocess.check_output(['git','diff','--binary',cfg['fm36_delivery'],commit],cwd=REPO)
    (ROOT/'PGM_FM36R_CODE.patch').write_bytes(patch)
    verify=ROOT/'verification-base';verify.mkdir()
    git('init',str(verify))
    git('fetch','--no-tags',str(REPO),cfg['base'],cwd=verify)
    git('checkout','-b','base',cfg['base'],cwd=verify)
    missing=subprocess.run(['git','cat-file','-e',commit],cwd=verify,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    assert missing.returncode!=0,'delivery already present before bundle import'
    before=git('bundle','verify',str(bundle),cwd=verify)
    git('fetch','--no-tags',str(bundle),branch+':refs/heads/review',cwd=verify)
    git('checkout','review',cwd=verify)
    assert git('rev-parse','review',cwd=verify)==commit
    assert git('rev-parse','review:src',cwd=verify)==cfg['src']
    assert git('status','--porcelain',cwd=verify)==''
    (ROOT/'BUNDLE_VERIFY.txt').write_text(before+'\nFresh repository held only the required FM35 base and its ancestors before bundle import. Imported delivery and src tree match.\n')
    identity=dict(schema='pgm.fm36r.identity/1',base=cfg['base'],fm36_delivery=cfg['fm36_delivery'],branch=branch,
        prospective_commit=cfg['commit'],delivery_commit=commit,src_tree=cfg['src'],tests_tree=git('rev-parse','HEAD:tests'),
        clean=True,production_matches_prospective=True,numerical_trees_unchanged=cfg['unchanged'],pushed=False,merged=False,
        bundle_sha256=sha(bundle),bundle_prerequisite=cfg['base'],fresh_base_bundle_verified=True,
        prospective_save=read(ROOT/'PROSPECTIVE_SAVE.json')['receipt']['library_file_id'])
    save(ROOT/'PGM_FM36R_IDENTITY.json',identity)
    archive=ROOT/'PGM_FM36R_COMPLETE_EVIDENCE.tar.xz'
    exclude={'candidate-wheel','base-wheel','__pycache__','verification-base'}
    excluded_names={'PGM_FM36R_COMPLETE_EVIDENCE.tar.xz','PGM_FM36R_MANIFEST.json','PGM_FM36R_DELIVERY.json','FINAL_LIBRARY_RECEIPTS.json'}
    files=[p for p in sorted(ROOT.rglob('*')) if p.is_file() and not set(p.relative_to(ROOT).parts)&exclude and p.name not in excluded_names]
    members=[dict(path='fm36r/'+str(p.relative_to(ROOT)),bytes=p.stat().st_size,sha256=sha(p)) for p in files]
    with tarfile.open(archive,'w:xz',preset=1) as tar:
        for p in files:tar.add(p,arcname='fm36r/'+str(p.relative_to(ROOT)),recursive=False)
    expected={x['path']:x for x in members};checked=0
    with tarfile.open(archive) as tar:
        for f in tar:
            if not f.isfile():continue
            data=tar.extractfile(f).read();e=expected[f.name]
            assert len(data)==e['bytes'] and hashlib.sha256(data).hexdigest()==e['sha256'];checked+=1
    assert checked==len(members)
    manifest=dict(schema='pgm.fm36r.delivery/1',date='2026-12-07',status='TRANSPORT_REPAIR_QUALIFIED_FOR_REVIEW',repository=identity,
        archive=dict(name=archive.name,bytes=archive.stat().st_size,sha256=sha(archive)),members=members,
        freeze_sha256=sha(ROOT/'FREEZE.json'),original_preservation=read(ROOT/'ORIGINAL_PRESERVATION.json'),summary=summary,
        verification=dict(every_archive_member_rehashed=True,fresh_base_bundle_verified=True,production_freeze_preserved=True),
        exclusions='Installed virtual environments, duplicate manifests and mutable upload receipts, verification object store and Python bytecode. Required wheels, original archive, code bundle, raw results and all referenced inputs are included.',
        task_page='https://chatgpt.com/space/page_56381e2a5c908191a751a62adfdee502')
    save(ROOT/'PGM_FM36R_MANIFEST.json',manifest)
    print(json.dumps(dict(commit=commit,members=checked,archive_bytes=archive.stat().st_size,archive_sha256=sha(archive),bundle_sha256=sha(bundle)),indent=2))

if __name__=='__main__':main()
