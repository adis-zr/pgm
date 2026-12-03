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
def test_input_validation_remains_explicit(tmp_path, model, evidence):
    path=tmp_path/'bad.uai'; path.write_text(model)
    Path(str(path)+'.evid').write_text(evidence)
    with pytest.raises(SourceRefused, match='invalid UAI source') as exc:
        load_bound(path)
    assert exc.value.kind=='INVALID_TASK'


@pytest.mark.parametrize('flag', ['-O', '-OO'])
@pytest.mark.parametrize('entry', ['import pgm', 'from pgm import infer', 'from pgm.model.uai import read_uai'])
def test_optimized_python_refuses_before_loading_engines(flag, entry):
    result = subprocess.run([sys.executable, flag, '-c', entry], text=True, capture_output=True)
    assert result.returncode != 0
    assert 'PGM requires Python assertions' in result.stderr


def test_valid_exact_input_in_ordinary_python(tmp_path):
    path=tmp_path/'valid.uai';path.write_text(VALID)
    assert load_bound(path).cards == [2]


def test_d98_exercises_promotion_and_detects_both_mutations():
    from research.campaigns.hp.check_dgp10 import residual_postcommit_observation
    good=residual_postcommit_observation()
    assert good['status']=='PROMOTED' and good['committed'] and good['passed']
    for kind in ('record','live'):
        bad=residual_postcommit_observation(kind)
        assert bad['status']=='PROMOTED' and bad['committed']
        assert bad[kind+'_after']>0 and not bad['passed']
