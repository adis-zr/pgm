"""Joint-field instructions, original-coordinate truth and supervised publication."""
from fractions import Fraction as F
from itertools import combinations, product
import json
import math
import subprocess
import time
from types import SimpleNamespace

import pytest

from pgm import InferenceRequest, infer
from pgm.backends import worker
from pgm.planning import fields, inspect_model
from pgm.planning.decisions import validate_plan
from pgm.planning.execution import PlannedAttempt
from pgm.planning.problem import QueryProblem
from pgm.runtime import attempts
from pgm.validation import publication


@pytest.fixture(scope='module')
def kernel():
    from pgm.algorithms.fields import native
    native.build()


def write(tmp_path, n, factors):
    path = tmp_path / 'original.uai'
    rows = ['MARKOV', str(n), ' '.join(['4'] * n), str(len(factors))]
    rows.extend(' '.join(map(str, [len(s), *s])) for s, _ in factors)
    rows.extend(' '.join(map(str, [len(v), *v])) for _, v in factors)
    path.write_text('\n'.join(rows) + '\n')
    path.with_suffix('.uai.evid').write_text('1 1 2\n')
    return path


def small(tmp_path, labels=(0, 1, 2, 3)):
    # Permute the labels on site 2 consistently in its unary, all incident
    # edges (including a repeated reversed pair), and its evidence neighbor.
    factors = [((0,), [5, 9, 13, 8]), ((2,), [7 + 3*a for a in labels]),
               ((1,), [3, 2, 11, 7])]
    scopes = [(2, 0), (0, 2), (3, 0), (2, 3), (1, 2), (3, 1)]
    for j, scope in enumerate(scopes):
        axes = [labels if i == 2 else range(4) for i in scope]
        table = [160 + (a*(j + 7) + 2*b + a*b) % 19 for a, b in product(*axes)]
        factors.append((scope, table))
    # Oracle reads declared axes directly, without folding or canonicalizing.
    total = 0
    masses = {(i, a): 0 for i in range(4) for a in range(4)}
    for x in product(range(4), repeat=4):
        if x[1] != 2:
            continue
        weight = 1
        for scope, table in factors:
            index = 0
            for i in scope:
                index = 4*index + x[i]
            weight *= table[index]
        total += weight
        for i, a in enumerate(x):
            masses[i, a] += weight
    return write(tmp_path, 4, factors), {k: F(v, total) for k, v in masses.items()}


def prepared(path, queries):
    """Request a field instruction for a tiny oracle even when exact is cheaper."""
    req = InferenceRequest(path, budget=12, memory_mib=1024, epsilon='1/100',
                           delta='1/3000000', seed=37, queries=queries)
    deadline = time.monotonic() + req.budget
    meta = inspect_model(path, requested_queries=req.queries, deadline=deadline)
    problem = QueryProblem.from_metadata(meta, req, deadline=deadline,
                                         memory_bytes=req.memory_mib << 20)
    choice, = validate_plan(meta, problem, req, [fields.choice(problem)],
                            remaining=deadline-time.monotonic(), deadline=deadline)
    args = SimpleNamespace(input=path, output=path.with_suffix('.json'), backend='response',
        deadline=deadline, epsilon=req.epsilon, delta=req.delta/4, request_delta=req.delta,
        seed=req.seed, memory_bytes=problem.memory_bytes, memory_mib=req.memory_mib,
        mode=req.mode, structural_route='auto', configuration=None, policy='automatic',
        expected_binding=meta['binding'], expected_problem=problem.fingerprint,
        queries=req.queries, attempt_nonce='a'*32)
    return req, problem, choice, args


def invoke(problem, choice, args):
    packet = PlannedAttempt.create(problem, 'automatic', choice)
    args.execution_plan = packet.packet()
    worker.run(args)
    result = json.loads(args.output.read_bytes())
    if result['published']:
        assert packet.fingerprint == result['execution_plan_fingerprint']
    return result


FREE = tuple(product((0, 2, 3), range(4)))


@pytest.mark.parametrize('queries', [None, FREE, ((3, 2), (1, 2), (0, 1)), ((2, 3),)])
@pytest.mark.parametrize('labels', [(0, 1, 2, 3), (3, 0, 2, 1)])
def test_worker_in_original_labels(tmp_path, kernel, queries, labels):
    path, truth = small(tmp_path, labels)
    req, problem, choice, args = prepared(path, queries)
    d = invoke(problem, choice, args)
    expected = [q for q in problem.requested_coordinates if q[0] != 1]
    assert d['outcome'] == 'COMPLETE' and d['positive_mass_witness'], d
    assert d['query_problem']['query_kind'] == ('all_nonobserved' if queries is None else 'explicit')
    receipt = d['mechanism']['joint_field']
    assert receipt['status'] == 'CERTIFIED' and receipt['gap_method'] == 'rowgeom'
    assert F(receipt['allocated_delta']) == req.delta/8
    assert receipt['native_build']['uses_request_seed'] is False
    assert receipt['native_build']['independent_uniform_bits_assumed'] is True
    assert receipt['sites'] == sorted({i for i, _ in expected})
    assert [(r['variable'], r['state']) for r in d['answers']] == expected
    for key, row in zip(expected, d['answers'], strict=True):
        assert row['guarantee'] == 'PAC'
        assert F(row['lo']) <= truth[key] <= F(row['hi'])
        assert abs(F(row['point']) - truth[key]) <= req.epsilon
    if queries in (None, FREE):
        for i in (0, 2, 3):
            assert sum(F(r['point']) for r in d['answers'] if r['variable'] == i) == 1
    else:
        assert not {'points_ticks', 'lower_ticks', 'upper_ticks'} & receipt.keys()


@pytest.mark.parametrize('field', ['binding', 'sites', 'free', 'ell', 'burn_exponent',
                                    'stride', 'workspace_bytes', 'allocated_delta', 'legacy_delta',
                                    'entropy', 'prospective_delta', 'problem_fingerprint', 'order'])
def test_semantic_forgeries_with_new_valid_digest(tmp_path, field):
    path, _ = small(tmp_path)
    req, problem, choice, args = prepared(path, [(0, 1)])
    original = PlannedAttempt.create(problem, 'automatic', choice)
    instruction = choice['configuration']['joint_field']
    if field in ('prospective_delta', 'problem_fingerprint', 'order'):
        choice['planning_evidence'][field] = {
            'prospective_delta': str(req.delta), 'problem_fingerprint': '0'*64, 'order': 1}[field]
    elif field == 'binding':
        instruction[field]['evidence_sha256'] = '0'*64
    elif field == 'sites':
        instruction[field] = [2]
    elif field == 'free':
        instruction[field] = [0, 2]
    elif field in ('allocated_delta', 'legacy_delta'):
        instruction[field] = str(req.delta/4)
    elif field == 'entropy':
        instruction[field] = 'request seed'
    else:
        instruction[field] -= 1
    # No second configuration or original packet is supplied to the worker.
    # Recognition must come from independent semantic checks.
    d = invoke(problem, choice, args)
    assert PlannedAttempt.from_packet(args.execution_plan).fingerprint != original.fingerprint
    assert d['outcome'] == 'BINDING' and d['published'] == 0


def test_unbound_configuration_does_not_authorize_sampling(tmp_path):
    path, _ = small(tmp_path)
    _, _, choice, args = prepared(path, None)
    args.configuration = choice['configuration']
    d = worker.run(args)
    assert d['outcome'] == 'BINDING' and d['published'] == 0


@pytest.mark.parametrize('changed', ['model', 'evidence', 'scope', 'delta', 'seed', 'mode'])
def test_rebind_after_planning(tmp_path, changed):
    path, _ = small(tmp_path)
    req, problem, choice, args = prepared(path, None)
    if changed == 'model':
        path.write_text(path.read_text().replace('5 9 13 8', '5 9 13 7'))
    elif changed == 'evidence':
        path.with_suffix('.uai.evid').write_text('1 1 0\n')
    elif changed == 'scope':
        args.queries = FREE  # same inventory, different source contract
    elif changed == 'delta':
        args.delta = req.delta
    elif changed == 'seed':
        args.seed += 1
    else:
        args.mode = 'deterministic'
    d = invoke(problem, choice, args)
    assert d['outcome'] == 'BINDING' and d['published'] == 0


def test_automatic_overwide_clique_with_evidence(tmp_path, kernel):
    # All free sites exchangeable. Count worlds by label occupancies for
    # independent exact truth without enumerating 4**18 configurations.
    n = 18
    table = [100 + int(a == b) for a, b in product(range(4), repeat=2)]
    path = write(tmp_path, n+1, [(ij, table) for ij in combinations(range(n+1), 2)])
    queries = ((9, 3), (1, 0), (5, 2), (1, 2))
    req = InferenceRequest(path, queries=queries, budget=12, memory_mib=1024,
                           delta='1/2000000', epsilon='1/80', seed=91)
    result = infer(request=req)
    d = result.data
    assert result.complete and result.guarantee == 'PAC', d
    a = d['attempts'][0]
    assert a['backend'] == 'response' and a['accepted']
    assert a['mechanism']['joint_field']['status'] == 'CERTIFIED'
    assert F(a['worker_delta']) == F(a['planning_evidence']['prospective_delta']) == req.delta/4
    assert a['worker_problem'] == d['execution_plan']['problem']
    assert a['work_deadline_s'] < a['return_deadline_s'] and a['allowance_fraction'] < 1
    assert 0 < a['peak_tree_rss_bytes'] <= req.memory_mib << 20
    assert not a['cleanup_final']['unresolved']
    assert [(r['variable'], r['state']) for r in result.answers] == list(queries)
    totals = [0]*4
    for x, y, z in product(range(n+1), repeat=3):
        if x+y+z > n:
            continue
        counts = (x, y, z, n-x-y-z)
        ways = math.factorial(n) // math.prod(map(math.factorial, counts))
        matches = z + sum(math.comb(v, 2) for v in counts)
        weight = ways * 101**matches * 100**(math.comb(n+1, 2)-matches)
        for label, count in enumerate(counts):
            totals[label] += weight * count
    for row in result.answers:
        i, label = row['variable'], row['state']
        assert row['guarantee'] == ('EXACT' if i == 1 else 'PAC')
        p = int(label == 2) if i == 1 else F(totals[label], sum(totals))
        assert F(row['lo']) <= p <= F(row['hi'])


@pytest.mark.parametrize('options', [dict(mode='exact'), dict(mode='deterministic'),
                                     dict(delta=0), dict(queries=[]), dict(queries=[(1, 2)])])
def test_guarantees_and_no_free_targets(tmp_path, options):
    path, truth = small(tmp_path)
    d = infer(path, budget=10, memory_mib=1024, **options).data
    assert d['outcome'] == 'COMPLETE' and d['positive_mass_witness'], d
    assert d['guarantee'] in ('EXACT', 'DETERMINISTIC')
    if options.get('mode') == 'exact':
        assert d['guarantee'] == 'EXACT'
    assert all('joint_field' not in (a.get('configuration') or {}) for a in d['attempts'])
    expected = list(options.get('queries', FREE))
    assert [(r['variable'], r['state']) for r in d['answers']] == expected
    for key, r in zip(expected, d['answers'], strict=True):
        assert F(r['lo']) <= truth[key] <= F(r['hi'])


def test_publication_after_deadline_withholds_worker_rows(tmp_path, kernel, monkeypatch):
    path, _ = small(tmp_path)
    _, problem, choice, args = prepared(path, [(3, 0)])
    # Only the final pre-write clock of this worker is late.
    monkeypatch.setattr(publication, 'time', SimpleNamespace(monotonic=lambda: args.deadline + 1))
    d = invoke(problem, choice, args)
    assert d['outcome'] == 'DEADLINE' and not d['positive_mass_witness']
    assert d['mechanism']['suppressed_rows'] == 1 and d['published'] == 0
    assert d['answers'][0]['guarantee'] == 'NOT_PUBLISHED'


def supervised(tmp_path):
    path, _ = small(tmp_path)
    req, problem, choice, args = prepared(path, [(0, 1)])
    packet = PlannedAttempt.create(problem, 'automatic', choice)
    choice.update(_execution_plan=packet.packet(), execution_plan_fingerprint=packet.fingerprint,
                  expected_binding=args.expected_binding, expected_problem=problem.fingerprint,
                  _query_problem=problem)
    return req, problem, choice, args


def test_recover_checkpoint_with_field_audit_data(tmp_path, kernel, monkeypatch):
    req, problem, choice, args = supervised(tmp_path)
    # Present the controller with a suppressed terminal publication. Only the
    # previous checkpoint can qualify, using the real supervisor ledger,
    # complete launch binding, payload digest and acknowledgment times.
    read = attempts._read_staged_output
    originals = []

    def suppress_terminal(path, limit):
        value = read(path, limit)
        if path.name == '0-response.json':
            originals.append(value)
            return publication.suppressed(value, problem.requested_coordinates)
        return value

    monkeypatch.setattr(attempts, '_read_staged_output', suppress_terminal)
    d, record = attempts.run_attempt(choice, req, args.deadline, tmp_path, 0)
    assert d and record['accepted'] and record['checkpoint_recovery']['validated']
    assert d['answers'] == originals[0]['answers'] and d['published'] == 1
    assert d['execution_plan_fingerprint'] == choice['execution_plan_fingerprint']
    audit = d['mechanism']['joint_field']
    assert audit == originals[0]['mechanism']['joint_field']
    assert audit['reciprocal_sum_ticks'] and audit['coefficients_b64'] and audit['gram_b64']


@pytest.mark.parametrize('failure', ['BACKEND_EXIT', 'MEMORY'])
def test_supervised_interruption_inside_sampler(tmp_path, kernel, monkeypatch, failure):
    req, problem, choice, args = supervised(tmp_path)
    # Keep the real supervisor, worker and source. The memory test stalls the
    # first sampling batch and injects an over-cap RSS sample into its parent.
    injected = f"""
import os, time
from pgm.algorithms.fields import native
from pgm.backends import worker
original = native.Chain.run
def interrupt(self, steps, observe, rep=1):
    if observe:
        {'os._exit(73)' if failure == 'BACKEND_EXIT' else 'time.sleep(30)'}
    original(self, steps, observe, rep)
native.Chain.run = interrupt
worker.main()
"""
    launch = subprocess.Popen

    def intercept(cmd, **kwargs):
        i = cmd.index('pgm.backends.worker')
        assert cmd[i-1] == '-m'
        return launch(cmd[:i-1] + ['-c', injected] + cmd[i+1:], **kwargs)

    monkeypatch.setattr(subprocess, 'Popen', intercept)
    if failure == 'MEMORY':
        memory = attempts.psutil.Process.memory_info
        phase = tmp_path / '0-response.json.phase.json'

        def over_limit(process):
            if phase.exists() and json.loads(phase.read_bytes())['phase'] == 'field.sample':
                return SimpleNamespace(rss=problem.memory_bytes+1)
            return memory(process)

        monkeypatch.setattr(attempts.psutil.Process, 'memory_info', over_limit)
    candidate, record = attempts.run_attempt(choice, req, args.deadline, tmp_path, 0)
    assert candidate is None and record['outcome'] == failure and not record['accepted']
    assert record['last_worker_phase']['phase'] == 'field.sample'
    if failure == 'BACKEND_EXIT':
        assert record['supervisor_receipt']['returncode'] == 73
    else:
        assert record['peak_tree_rss_bytes'] > problem.memory_bytes
    assert not record['cleanup_final']['unresolved']


def test_public_low_memory_never_publishes(tmp_path):
    path, _ = small(tmp_path)
    d = infer(path, budget=4, memory_mib=1).data
    assert d['outcome'] == 'MEMORY' and d['published'] == 0
    assert all(not a['accepted'] for a in d['attempts'])
