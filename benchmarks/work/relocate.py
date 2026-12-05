"""Relocate a preserved inventory without changing inputs, questions or contracts."""
import argparse
import json
from pathlib import Path
from benchmarks.external.promedas28 import save,sha


def relocate(inventory,inputs,out):
    if out.exists():raise ValueError('output inventory already exists')
    data=json.loads(inventory.read_text());by={}
    for path in sorted(inputs.rglob('*.uai')):
        ep=Path(str(path)+'.evid')
        if ep.exists():by.setdefault((sha(path),sha(ep)),path.resolve())
    for row in [*data.get('models',[]),*data['tasks']]:
        key=(row['model_sha256'],row['evidence_sha256'])
        if key not in by:raise ValueError('missing bound source: '+str(key))
        row['model']=str(by[key])
    data['relocated_from_inventory_sha256']=sha(inventory)
    save(out,data)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('inventory',type=Path);p.add_argument('inputs',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args();relocate(a.inventory,a.inputs,a.out)
