import argparse,importlib.util,json,sys,time
from pathlib import Path
import pgm
p=argparse.ArgumentParser();p.add_argument('task');p.add_argument('out');a=p.parse_args()
t=json.loads(Path(a.task).read_text())
assert importlib.util.find_spec('research') is None
assert importlib.util.find_spec('benchmarks') is None
r=pgm.infer(t['model'],budget=120,memory_mib=3072,epsilon=t['epsilon'],delta=t['delta'],mode=t['mode'],seed=t['seed'],queries=t['queries']).to_dict()
r['installation']={'pgm':pgm.__file__,'research_unavailable':True,'benchmarks_unavailable':True}
Path(a.out).write_text(json.dumps(r,indent=2,sort_keys=True)+'\n')
