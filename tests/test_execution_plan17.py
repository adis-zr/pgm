"""The worker consumes the selected instruction, not a mutable policy copy."""
from fractions import Fraction as F
import json
from types import SimpleNamespace
import time

import pytest

from pgm import InferenceRequest, switchboard
from pgm.backends import worker
from pgm.model.uai import load_bound
from pgm.planning.problem import QueryProblem
from pgm.planning.execution import ExecutionPlan, PlannedAttempt


def fixture(tmp_path, queries=((0, 0),)):
    path = tmp_path / 'model.uai'
    path.write_text('MARKOV\n2\n2 2\n2\n1 0\n1 1\n2\n1 3\n2\n5 7\n')
    bound = load_bound(path, memory_bytes=512 << 20)
    problem = QueryProblem.from_bound(bound, queries=queries, epsilon=F(1, 200),
        request_delta=F(1, 10**6), mode='exact', seed=1, memory_bytes=512 << 20,
        deadline=time.monotonic() + 30)
    return path, bound, problem


def instruction():
    return dict(backend='structural', structural_route='auto', allowance_fraction=1,
                configuration=dict(probe=[1, 2]), reason='frozen instruction')


def test_plan_is_independent_of_later_policy_dictionary_mutation(tmp_path):
    _, _, problem = fixture(tmp_path)
    choice = instruction()
    plan = ExecutionPlan.create(problem, 'automatic', [choice])
    choice['backend'] = 'block'
    choice['configuration']['probe'].append(99)
    saved = next(plan.choices())
    assert saved['backend'] == 'structural'
    assert saved['configuration'] == {'probe': [1, 2]}
    packet = PlannedAttempt.from_packet(saved['_execution_plan'])
    assert packet.consume(problem, backend='structural', route='auto', policy='automatic') == {'probe': [1, 2]}


@pytest.mark.parametrize('changed', ['backend', 'route', 'policy', 'query', 'configuration', 'packet'])
def test_changed_execution_contract_refuses(tmp_path, changed):
    _, _, problem = fixture(tmp_path)
    attempt = PlannedAttempt.create(problem, 'automatic', instruction())
    args = dict(backend='structural', route='auto', policy='automatic')
    if changed == 'backend': args['backend'] = 'block'
    elif changed == 'route': args['route'] = 'stream'
    elif changed == 'policy': args['policy'] = 'accepted'
    elif changed == 'query': _, _, problem = fixture(tmp_path, ((0, 1),))
    elif changed == 'configuration': args['configuration'] = {'probe': [9]}
    else:
        packet = json.loads(attempt.packet())
        packet['body'] += ' '
        with pytest.raises(ValueError): PlannedAttempt.from_packet(json.dumps(packet))
        return
    with pytest.raises(ValueError): attempt.consume(problem, **args)


def test_worker_consumes_plan_configuration_without_selecting_again(tmp_path, monkeypatch):
    path, bound, problem = fixture(tmp_path)
    attempt = PlannedAttempt.create(problem, 'automatic', instruction())
    seen = []

    def backend(actual, context):
        seen.append(context.configuration)
        return dict(outcome='COMPLETE', binding=bound.binding, positive_mass_witness=True,
            answers=[dict(variable=0, state=0, lo='1/4', hi='1/4', point='1/4', guarantee='EXACT')])

    monkeypatch.setitem(worker.BACKENDS, 'structural', backend)
    monkeypatch.setattr(switchboard, 'candidate_plan', lambda *a, **k: pytest.fail('worker selected again'))
    args = SimpleNamespace(input=path, output=tmp_path / 'answer.json', backend='structural',
        deadline=time.monotonic() + 30, epsilon=problem.epsilon, delta=F(0),
        seed=1, memory_bytes=problem.memory_bytes, memory_mib=512, mode='exact',
        structural_route='auto', configuration=None, policy='automatic',
        expected_binding=bound.binding, expected_problem=problem.fingerprint,
        request_delta=problem.request_delta, queries='[[0,0]]', execution_plan=attempt.packet())
    worker.run(args)
    result = json.loads(args.output.read_text())
    assert seen == [{'probe': [1, 2]}]
    assert result['published'] == 1
    assert result['execution_plan_fingerprint'] == attempt.fingerprint


def test_public_flow_uses_one_bound_plan_and_preserves_global_mass(tmp_path):
    path, _, _ = fixture(tmp_path)
    result = switchboard.solve(InferenceRequest(path, queries=((0, 0),), mode='exact',
                                               budget=15, memory_mib=512)).data
    assert result['outcome'] == 'COMPLETE', result
    assert result['answers'][0]['point'] == '1/4'
    assert result['execution_plan']['flow'] == ['filter', 'plan', 'execute']
    assert result['execution_plan']['problem'] == result['query_problem']['fingerprint']
    assert result['attempts'][0]['execution_plan_fingerprint']
    # The second component is outside the requested output, but has global mass.
    path.write_text(path.read_text().replace('5 7', '0 0'))
    zero = switchboard.solve(InferenceRequest(path, queries=((0, 0),), mode='exact',
                                             budget=15, memory_mib=512)).data
    assert zero['outcome'] == 'ZERO_EVIDENCE', zero
    assert zero['published'] == 0
