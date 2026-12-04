"""Ordinary assembly preserves the same checked prefix as killed-worker recovery."""
from copy import deepcopy
from fractions import Fraction as F
from types import SimpleNamespace
import time
import pytest

from test_query_properties13_fallback import fixture, local_refusal
from pgm.backends import conditional
from pgm.algorithms.structural import conditional_bounds
from pgm.runtime import progress
from pgm.validation.publication import normalize_result


@pytest.mark.parametrize('assembly_expired', [False, True])
def test_checked_conditional_prefix_survives_final_assembly(monkeypatch, assembly_expired):
    bound, context = fixture()
    first = dict(var=0, state=0, guarantee='PAC', lo='499/1000', hi='501/1000', point='1/2')
    primary = dict(local_refusal(), published=1, answers=[first], positive_mass_witness=True,
                   delta=str(context.delta))
    deadline = context.deadline-1
    clock = [time.monotonic()]
    monkeypatch.setattr(conditional, 'time', SimpleNamespace(monotonic=lambda: clock[0]))
    checkpoints = []
    def checkpoint(raw):
        checkpoints.append(normalize_result(raw, bound.inventory, bound.binding, context.epsilon))
    monkeypatch.setattr(progress, 'checkpoint', checkpoint)
    def solve(model, **kwargs):
        early = [(F(499,1000), F(501,1000))]*2
        for v in range(2): kwargs['on_bounds'](v, early)
        if assembly_expired:
            clock[0] = deadline+.001  # compute ends; the outer publication window remains
        return dict(status='DEADLINE' if assembly_expired else 'COMPLETE',
                    positive_mass_witness=True,
                    bounds={v: [(F(1,2), F(1,2))]*2 for v in range(2)})
    monkeypatch.setattr(conditional_bounds, 'solve', solve)
    frozen = deepcopy(primary)
    result = conditional.after_block_refusal(primary, bound, context, deadline)
    checked = normalize_result(result, bound.inventory, bound.binding, context.epsilon)
    ready = next(x for x in checkpoints if x['published'] == 4)
    assert checked['published'] == 4
    assert checked['answers'] == ready['answers']
    assert all(checked['answers'][0][k] == value for k,value in first.items())
    assert primary == frozen
    record = result['mechanism']['conditional_bounds']
    assert record['confidence_spent'] == '0' and record['produced_coordinates'] == 3
