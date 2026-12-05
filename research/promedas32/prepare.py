"""Verify immutable inputs; relocate only the new launch inventories."""
from pathlib import Path
import argparse,json,shutil
from research.promedas30.campaign import sha,save
from .controls import prepare

def run(evidence,out):
    out.mkdir(parents=True,exist_ok=False)
    old=evidence/'flow31/candidate-counted/FREEZE.json';x=json.loads(old.read_text())
    def relocate(s):return s.replace('/workspace/scratch/662f3b608041',str(evidence.resolve()))
    for t in x['tasks']:
        t['model']=relocate(t['model'])
        assert sha(t['model'])==t['model_sha256'] and sha(t['model']+'.evid')==t['evidence_sha256']
    for r in x['references'].values():
        r['path']=relocate(r['path']);assert sha(r['path'])==r['sha256']
    x['relocation']=dict(original=str(old),sha256=sha(old),from_prefix='/workspace/scratch/662f3b608041',to_prefix=str(evidence.resolve()))
    save(out/'PANEL.json',x)
    targets=dict(x,tasks=[t for t in x['tasks'] if t['model_name'] in ('dense-causes32-prior16','dense-causes64-prior16')]);save(out/'TARGETS.json',targets)
    controls=prepare(out/'PANEL.json',out/'controls');c=json.loads(controls.read_text())
    save(out/'FORCED.json',dict(tasks=targets['tasks']+c['tasks'][:8],references={**x['references'],**c['references']}))
    meter=out/'meter';shutil.copytree(evidence/'flow31/meter',meter)
    p=meter/'sitecustomize.py';s=p.read_text();assert s.count('"research.promedas31.run"')==1
    p.write_text(s.replace('"research.promedas31.run"','"research.promedas31.run", "research.promedas32.run"'))
    meta=json.loads((meter/'BUILD.json').read_text());meta.update(previous_sitecustomize_sha256=meta['sitecustomize_sha256'],sitecustomize_sha256=sha(p),entry_policy_note='FM32 entry added; counter and observer bytes unchanged')
    save(meter/'BUILD.json',meta)
    save(out/'IDENTITIES.json',{str(p.relative_to(out)):dict(bytes=p.stat().st_size,sha256=sha(p)) for p in out.rglob('*') if p.is_file()})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('evidence',type=Path);p.add_argument('out',type=Path);a=p.parse_args();run(a.evidence,a.out)
