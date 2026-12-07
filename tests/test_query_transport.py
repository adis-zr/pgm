"""Query selection crosses the worker boundary without changing its full simplex inventory."""
from fractions import Fraction as F
import json
from types import SimpleNamespace
import time

import pytest

from pgm.backends import worker
from pgm.contracts import InferenceRequest
from pgm.model.uai import BoundModel, original_inventory
from pgm.runtime import attempts


def _bound(tmp_path):
    model = dict(cards=[2, 3, 2], evidence={0: 1}, factors=[])
    return BoundModel(tmp_path / 'unused.uai', model,
                      dict(model_sha256='a' * 64, evidence_sha256='b' * 64),
                      original_inventory(model), original_inventory(model, observed=True))


def _run_worker(tmp_path, monkeypatch, raw_queries, backend):
    bound = _bound(tmp_path)
    monkeypatch.setattr(worker, 'load_bound', lambda *a, **k: bound)
    monkeypatch.setitem(worker.BACKENDS, 'block', backend)
    args = SimpleNamespace(input=bound.path, output=tmp_path / 'out.json', backend='block',
                           deadline=time.monotonic() + 10, epsilon=F(1, 200), delta=F(1, 10**6),
                           seed=1, memory_bytes=1 << 28, memory_mib=256, mode='auto',
                           structural_route='auto', configuration=None, policy='accepted',
                           expected_binding=bound.binding, queries=raw_queries)
    worker.run(args)
    return json.loads(args.output.read_text()), bound


@pytest.mark.parametrize('queries', [None, (), ((2, 1), (1, 0))])
def test_attempt_transports_none_empty_and_ordered_subset_distinctly(tmp_path, monkeypatch, queries):
    seen = []

    class FinishedProcess:
        returncode = 1
        pid = 123456789

        def __init__(self, command, **kwargs):
            seen.append(command)

        def poll(self):
            return self.returncode

    monkeypatch.setattr(attempts.subprocess, 'Popen', FinishedProcess)
    monkeypatch.setattr(attempts, 'kill_owned', lambda *a, **k: dict(unresolved=[]))
    choice = dict(backend='block', structural_route='auto', allowance_fraction=1)
    request = InferenceRequest(tmp_path / 'unused', queries=queries)
    result, record = attempts.run_attempt(choice, request, time.monotonic() + 10, tmp_path, 0)
    command = seen[0][seen[0].index('--') + 1:]
    if queries is None:
        assert '--queries' not in command and '--queries-file' not in command
    else:
        from pathlib import Path
        assert '--queries' not in command
        assert json.loads(Path(command[command.index('--queries-file') + 1]).read_text()) == [list(q) for q in queries]
    assert result is None and record['accepted'] is False


def test_single_coordinate_keeps_other_states_unknown_in_worker_simplex(tmp_path, monkeypatch):
    seen = []

    def backend(bound, context):
        seen.append(context.queries)
        return dict(outcome='COMPLETE', binding=bound.binding, positive_mass_witness=True,
                    answers=[dict(variable=1, state=0, guarantee='EXACT', lo='1/3', hi='1/3', point='1/3')])

    result, bound = _run_worker(tmp_path, monkeypatch, '[[1,0]]', backend)
    assert seen == [((1, 0),)]
    assert result['outcome'] == 'COMPLETE' and result['published'] == 1
    assert result['K'] == 1
    assert result['publication_projection']['validated_inventory_count'] == len(bound.inventory) == 5
    assert [(r['variable'], r['state']) for r in result['answers']] == [(1, 0)]
    assert result['answers'][0]['point'] == '1/3'
    assert result['publication_projection']['omitted_states'] == 'unknown, not zero'


@pytest.mark.parametrize(('raw', 'expected'), [(None, None), ('[]', ()), ('[[0,0],[0,1]]', ((0, 0), (0, 1)))])
def test_default_empty_and_observed_queries_reach_backend_without_shortcut(tmp_path, monkeypatch, raw, expected):
    seen = []

    def backend(bound, context):
        seen.append(context.queries)
        return dict(outcome='ZERO_EVIDENCE', binding=bound.binding,
                    positive_mass_witness=False, answers=[])

    result, bound = _run_worker(tmp_path, monkeypatch, raw, backend)
    assert seen == [expected]
    assert result['outcome'] == 'ZERO_EVIDENCE'
    assert result['positive_mass_witness'] is False and result['published'] == 0
    assert len(result['answers']) == (len(bound.inventory) if raw is None else 0)


@pytest.mark.parametrize('raw', [
    '{', 'null', '{}', '"query"', '[[1]]', '[[1,0,1]]', '[[true,0]]',
    '[[1,0.0]]', '[[-1,0]]', '[[3,0]]', '[[1,3]]', '[[1,0],[1,0]]',
])
def test_worker_refuses_malformed_or_out_of_domain_query_before_backend(tmp_path, monkeypatch, raw):
    def must_not_run(*args):
        raise AssertionError('Invalid query reached an inference backend')

    result, bound = _run_worker(tmp_path, monkeypatch, raw, must_not_run)
    assert result['outcome'] == 'INVALID_TASK' and result['published'] == 0
    assert result['mechanism']['adapter_refusal']['kind'] == 'INVALID_TASK'
    assert [(r['variable'], r['state']) for r in result['answers']] == bound.inventory


def test_query_transport_does_not_make_a_missing_mass_witness_publishable(tmp_path, monkeypatch):
    def backend(bound, context):
        return dict(outcome='COMPLETE', binding=bound.binding, positive_mass_witness=None,
                    answers=[dict(variable=1, state=0, guarantee='EXACT', lo='1/3', hi='1/3', point='1/3')])

    result, _ = _run_worker(tmp_path, monkeypatch, '[[1,0]]', backend)
    assert result['outcome'] == 'CERTIFICATE_DEFECT' and result['published'] == 0
    assert 'positive-mass witness' in result['mechanism']['adapter_refusal']['reason']


def test_query_worker_expiry_keeps_requested_inventory_without_published_rows(tmp_path, monkeypatch):
    def backend(bound, context):
        raise worker.AdapterRefused('DEADLINE', 'query-aware work deadline reached')

    result, bound = _run_worker(tmp_path, monkeypatch, '[[1,0]]', backend)
    assert result['outcome'] == 'DEADLINE' and result['published'] == 0
    assert result['K'] == 1
    assert [(r['variable'], r['state']) for r in result['answers']] == [(1, 0)]
    assert all(r['guarantee'] == 'NOT_PUBLISHED' for r in result['answers'])
