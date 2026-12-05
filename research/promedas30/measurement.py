"""Extend only the qualified meter's entry allowlist; keep counter bytes fixed."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil


def prepare(source, destination):
    shutil.copytree(source,destination,ignore=shutil.ignore_patterns('__pycache__'))
    p=destination/'sitecustomize.py'
    text=p.read_text()
    old='sys.orig_argv[2]=="benchmarks.external.force_complete24"'
    new='sys.orig_argv[2] in ("benchmarks.external.force_complete24", "research.promedas30.run")'
    if text.count(old)!=1:raise ValueError('unrecognized observer entry policy')
    p.write_text(text.replace(old,new))
    meta=json.loads((destination/'BUILD.json').read_text())
    meta['prior_sitecustomize_sha256']=meta['sitecustomize_sha256']
    meta['sitecustomize_sha256']=sha256(p.read_bytes()).hexdigest()
    meta['entry_policy_note']='Allow research.promedas30.run; counter and observer bytes unchanged. Research code retains legacy phase attribution; only whole-request totals are interpreted.'
    (destination/'BUILD.json').write_text(json.dumps(meta,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('destination',type=Path)
    a=p.parse_args();prepare(a.source,a.destination)
