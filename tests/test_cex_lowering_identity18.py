"""Removing unused assignment construction must preserve the semantic tape."""
from fractions import Fraction as F
import hashlib
from pathlib import Path
import subprocess
import types

import pytest

from pgm.algorithms.structural import cex_executor as E


def frozen_lowerer():
    root = Path(__file__).resolve().parents[1]
    old = subprocess.check_output(['git', 'show',
        'c7fdb1b:src/pgm/algorithms/structural/cex_executor.py'], cwd=root)
    assert hashlib.sha256(old).hexdigest() == '951a535e45096cf961fc1468d78a530391a2ea380fd7e1956cccb1bb805f6ac7'
    module = types.ModuleType('frozen_cex_lower18')
    module.__file__ = E.__file__
    exec(compile(old, '<frozen c7fdb1b lowerer>', 'exec'), module.__dict__)
    return module


@pytest.mark.parametrize('evidence', [{}, {2: 1}, {0: 1}, {0: 1, 2: 0}])
@pytest.mark.parametrize('queries', [None, (1,), ()])
def test_every_lowered_word_value_hash_and_charge_is_preserved(evidence, queries):
    model = dict(cards=[2, 3, 2], evidence=evidence, factors=[
        dict(scope=(1, 0), values=[F(0), F(1, 3), '0.2', F(1), 2, F(1, 2**900)]),
        dict(scope=(2,), values=[F(3), F(4)]),
        dict(scope=(), values=[F(5, 7)])])
    order = [v for v in (2, 0, 1) if v not in evidence]
    before = frozen_lowerer()
    charges = []
    tapes = []
    for module in (before, E):
        budget = module.HostBudget(1 << 30, {})
        tapes.append(module.lower(model, order, query_variables=queries, budget=budget))
        charges.append((budget.live, budget.peak))
    assert tapes[0] == tapes[1]
    assert charges[0] == charges[1]


@pytest.mark.parametrize('evidence', [{}, {0: 1}, {1: 0}])
def test_negative_values_are_checked_even_outside_evidence_support(evidence):
    model = dict(cards=[2, 2], evidence=evidence, factors=[
        dict(scope=(0,), values=[F(-1), F(1)])])
    for module in (frozen_lowerer(), E):
        with pytest.raises(ValueError, match='negative factor entry'):
            module.lower(model, [v for v in (0, 1) if v not in evidence])
