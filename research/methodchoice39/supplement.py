"""Owned build of the H4 test-only kernels before a prospective test supplement."""
import os, json, sys, subprocess, hashlib
from pathlib import Path
from pgm.algorithms.h4 import kernels
from pgm import switchboard

folder=Path(sys.argv[1]);repo=Path.cwd();top=repo.parent
assert Path(switchboard.__file__).resolve().is_relative_to(repo/'src')
inputs=top/'evidence/setup/supplement/qualification_inputs'
provenance=json.loads((inputs.parent/'inputs.json').read_text())
for k,v in provenance['members'].items():
    assert hashlib.sha256((inputs.parent/Path(k).relative_to('FM35/restored')).read_bytes()).hexdigest()==v['sha256']
for arm,commit in json.loads((inputs/'CORE_CROSSOVER_PLAN.json').read_text())['package_commits'].items():
    path=top/('hist-'+arm)
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=path,text=True).strip()==commit
    assert not subprocess.check_output(['git','status','--porcelain'],cwd=path)
    os.environ['PGM_CROSSOVER_ROOT_'+arm]=str(path)
os.environ.update(PGM_TEST_H4_NATIVE='1',CBI_COUNTEREXAMPLES=str(inputs/'cbi/counterexamples.json'),H4A_PACKET=str(inputs/'h4_arithmetic_contract'),
                  CPATH=str(top/'toolchain/mpfr/usr/include'),LIBRARY_PATH=str(top/'toolchain/mpfr/usr/lib/x86_64-linux-gnu'))
(folder/'overrides.json').write_text(json.dumps({k:v for k,v in os.environ.items() if k.startswith('PGM_CROSSOVER_ROOT') or k in ('PGM_TEST_H4_NATIVE','CBI_COUNTEREXAMPLES','H4A_PACKET','CPATH','LIBRARY_PATH')},indent=2))
record=kernels.build_all()
assert record['all_ok']
(folder/'build-h4.json').write_text(json.dumps(record,indent=2))
os.execv(sys.executable,[sys.executable,'-B',*sys.argv[2:]])
