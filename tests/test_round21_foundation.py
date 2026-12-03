import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from pgm.model.uai import SourceRefused, load_bound


VALID = 'MARKOV\n1\n2\n1\n1 0\n2\n1 2\n'


@pytest.mark.parametrize('model,evidence', [
    ('OTHER\n0\n0', '0'), ('MARKOV\n-1\n0', '0'),
    ('MARKOV\n1\n0\n0', '0'), ('MARKOV\n1\n2\n-1', '0'),
    ('MARKOV\n1\n2\n1\n-1', '0'),
    ('MARKOV\n1\n2\n1\n2 0 0\n4\n1 1 1 1', '0'),
    ('MARKOV\n1\n2\n1\n1 1\n2\n1 1', '0'),
    ('MARKOV\n1\n2\n1\n1 0\n1\n1', '0'),
    (VALID.replace('1 2\n', '1 -2\n'), '0'),
    (VALID+'junk', '0'), (VALID[:-3], '0'),
    (VALID, '-1'), (VALID, '1 0 2'), (VALID, '2 0 0 0 1'),
    (VALID, '1 2 0'), (VALID, '1 0'), (VALID, '0 9'),
])
def test_input_refusal_survives_optimized_python(tmp_path, model, evidence):
    path=tmp_path/'bad.uai'; path.write_text(model)
    Path(str(path)+'.evid').write_text(evidence)
    with pytest.raises(SourceRefused, match='invalid UAI source') as exc:
        load_bound(path)
    assert exc.value.kind=='INVALID_TASK'
    code='''from pgm.model.uai import load_bound, SourceRefused
import sys
try: load_bound(sys.argv[1])
except SourceRefused as e:
 print(e.kind)
 sys.exit(0 if e.kind == 'INVALID_TASK' else 2)
sys.exit(3)
'''
    result=subprocess.run([sys.executable,'-O','-c',code,str(path)],text=True,capture_output=True)
    assert result.returncode==0, result.stderr
    assert result.stdout.strip()=='INVALID_TASK'


def test_valid_exact_input_unchanged_under_optimization(tmp_path):
    path=tmp_path/'valid.uai';path.write_text(VALID)
    code='from pgm.model.uai import read_uai;import sys;print(read_uai(sys.argv[1]))'
    ordinary=subprocess.check_output([sys.executable,'-c',code,str(path)])
    optimized=subprocess.check_output([sys.executable,'-O','-c',code,str(path)])
    assert ordinary==optimized


def test_d98_exercises_promotion_and_detects_both_mutations():
    from research.campaigns.hp.check_dgp10 import residual_postcommit_observation
    good=residual_postcommit_observation()
    assert good['status']=='PROMOTED' and good['committed'] and good['passed']
    for kind in ('record','live'):
        bad=residual_postcommit_observation(kind)
        assert bad['status']=='PROMOTED' and bad['committed']
        assert bad[kind+'_after']>0 and not bad['passed']
