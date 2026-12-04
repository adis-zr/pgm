"""Build the optional meter into scratch, outside the supported wheel."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig


def build(out):
    if sys.version_info[:2]!=(3,12):raise RuntimeError('meter qualified for CPython 3.12')
    here=Path(__file__).parent;out.mkdir(parents=True,exist_ok=False)
    binary=out/('_pgm_work'+sysconfig.get_config_var('EXT_SUFFIX'))
    cmd=[os.environ.get('CXX','c++'),'-std=c++17','-O2','-shared','-fPIC',
         '-I'+sysconfig.get_path('include'),str(here/'meter.cpp'),'-o',str(binary)]
    if sys.platform=='darwin':cmd+=['-undefined','dynamic_lookup']
    subprocess.run(cmd,check=True)
    shutil.copyfile(here/'observer.py',out/'pgm_work_observer.py')
    (out/'sitecustomize.py').write_text('''import os, sys
if os.environ.get("PGM_WORK_LEDGER_DIR") and sys.orig_argv[1:2]==["-m"] and (sys.orig_argv[2].startswith("pgm") or sys.orig_argv[2]=="benchmarks.external.force_complete24"):
    from pgm_work_observer import start
    start(os.environ["PGM_WORK_LEDGER_DIR"],os.environ["PGM_WORK_SOURCE"])
''')
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    (out/'BUILD.json').write_text(json.dumps(dict(command=cmd,python=sys.version,
        source_sha256=sha(here/'meter.cpp'),binary_sha256=sha(binary),
        observer_sha256=sha(out/'pgm_work_observer.py'),sitecustomize_sha256=sha(out/'sitecustomize.py')),indent=2)+'\n')
    return binary


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);a=p.parse_args();print(build(a.out))
