"""Independent DS1 receipt audit. No inference imports or solver calls.

Trust boundaries: an outer owner binds file hashes, launch, RSS, process exit
and the cold clock. Here we check the retained inner contract, plan and
publication receipts. Neither the transient worker files nor its execution
can be authenticated by the JSON left after TemporaryDirectory cleanup.
Non-field large-model rows get no proof credit without a replayable witness.
"""
import argparse
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
import re
import sys
import traceback

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
from fieldaudit import source, problem_digest, verify_field, exponents, model_stats

D = F(1, 10**6)
EPS = F(1, 200)
CAP = 3 << 30
RISK = dict(structural=F(0), block=D/2, quotient=D/4, response=D/4)
RANK = ('EXACT', 'DETERMINISTIC', 'PAC')
VERSIONS = {'current': 'joint-field-1', 'previous': 'pairwise-choice-39'}
GUARANTEES = dict(structural=list(RANK[:2]), response=['PAC'], quotient=list(RANK), block=list(RANK))
LOOKS = [256, 512, 1024, 2048, 4096, 8192, 16384, 32768,
         49152, 65536, 81920, 98304, 114688, 131072, 196608, 262144]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encoded(v):
    return json.dumps(v, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def match(rec, **expected):
    for k, v in expected.items():
        require(k in rec and encoded(rec[k]) == encoded(v), 'contract mismatch at ' + k)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), 'duplicate JSON field')
    return result


def read(path):
    def reject(x):
        raise ValueError('invalid constant ' + x)
    return json.loads(Path(path).read_bytes(), object_pairs_hook=unique, parse_constant=reject)


def inventory(n, scope):
    require(n in (4, 8, 32, 64, 128) and scope in ('SINGLE', 'ALL'), 'unknown inventory')
    sites = [57*n//64] if scope == 'SINGLE' else list(range(n))
    return sites, list(product(sites, range(4)))


def preflight():
    """No solver, no draws. Carried by the first tiny public audit."""
    sizes = {}
    for n, site, V, ell in ((32, 28, 8064, 25), (64, 57, 32512, 25), (128, 114, 130560, 26)):
        require(4*n + 8*n*(n-1) == V, 'source volume')
        for scope, k, exponent in (('SINGLE', 1, 21), ('ALL', n, ell)):
            sites, coords = inventory(n, scope)
            require(sites == ([site] if k == 1 else list(range(n))) and
                    len(set(coords)) == 4*k and exponents(k) == (18, exponent), 'size check')
            sizes[f'{n}-{scope}'] = dict(k=k, V=V, burn_exponent=18, ell=exponent)
    require(sum(16*r['k'] for r in sizes.values()) == 3632, 'per-arm inventory')
    return sizes


def exact(tabs, n, sites, answers):
    """One common integer grid per factor. No floating point or one-hot proxy."""
    scale = 1 << 24
    integer = []
    for scope, tab in tabs.items():
        vals = {x: v*scale for x, v in tab.items()}
        require(all(v.denominator == 1 and v > 0 for v in vals.values()), 'integer scale')
        integer.append((scope, {x: int(v) for x, v in vals.items()}))
    sums = {site: [0]*4 for site in sites}
    z = 0
    for state in product(range(4), repeat=n):
        weight = 1
        for scope, tab in integer:
            weight *= tab[tuple(state[j] for j in scope)]
        z += weight
        for site in sites:
            sums[site][state[site]] += weight
    require(z > 0 and all(sum(v) == z for v in sums.values()), 'positive normalized truth')
    marginals = {}
    max_error = F(0)
    for site in sites:
        marginals[site] = []
        for label, total in enumerate(sums[site]):
            truth = F(total, z)
            r = answers[site, label]
            error = abs(F(r['point']) - truth)
            require(F(r['lo']) <= truth <= F(r['hi']) and error <= EPS, 'exact truth mismatch')
            max_error = max(error, max_error)
            marginals[site].append(str(truth))
    return dict(worlds=4**n, factor_products=4**n*len(integer),
                integer_additions=4**n*(len(sites)+1), scaled_Z_bits=z.bit_length(),
                Z=str(F(z, scale**len(integer))), truth=marginals, max_error=str(max_error))


def descriptor(n, sites, key):
    # Five numerator/denominator/seed bit lengths give 1+1+1+3+1 bytes.
    k = len(sites)
    count = n*(n+1)//2
    charge = 8192 + 128*n + 160*count + 128*n*n + 224*4*k + 4*7
    return dict(schema='query-problem-1', fingerprint=key,
                query_kind='explicit' if k == 1 else 'all_nonobserved',
                requested_coordinate_count=4*k, requested_variable_count=k,
                retained_factor_count=count, evidence_conditioned_factor_count=0,
                representation='all_original_factors_with_conditioned_scopes',
                reduction='identity', original_state_mapping='identity',
                global_positive_mass_required=True,
                normalization_scope='entire_evidence_conditioned_model',
                epsilon=str(EPS), request_delta=str(D), mode='auto', seed=1,
                memory_bytes=CAP, descriptor_charge_bytes=charge)


def instruction(n, sites, key, binding):
    k = len(sites)
    V = 4*n + 8*n*(n-1)
    b, ell = exponents(k)
    return dict(schema='pgm.joint-field/1', problem=key, binding=binding,
                free=list(range(n)), sites=sites, query_kind='all' if k == n else 'explicit',
                epsilon=str(EPS), stride=8*n, source_entries=V,
                workspace_bytes=(224 << 20) + 1024*V + 8192*n*n + 2048*n*k
                + descriptor(n, sites, key)['descriptor_charge_bytes'],
                gap='signed-row-geometry-mesh8', coefficients='conditional-innovation-22',
                entropy='independent OS bits', legacy_delta=str(D/8), allocated_delta=str(D/8),
                burn_exponent=b, ell=ell, tail_events=128*k, checkpoints=LOOKS)


def plan(result, arm, n, sites, key, binding):
    """Hash the canonical ordered instructions, including unused alternatives.

    The actual instruction body is reconstructed from dispatch and, for the
    scheduled native/field configurations in this panel, attempt.configuration.
    Never use an attempt's possibly overwritten diagnostic 'reason'.
    """
    version = VERSIONS[arm]
    risk = {k: str(v) for k, v in RISK.items()}
    match(result, api_version='1', mode='auto', policy='automatic', policy_version=version,
          seed=1, memory_mib=3072, requested_budget_s=19.5,
          epsilon=str(EPS), delta=str(D), risk_allocations=risk)
    match(result['policy_record'], policy='automatic', policy_version=version,
          risk_shares={k: str(v/D) for k, v in RISK.items()})
    require(sum(RISK.values()) == D, 'total charge')
    dispatch = result['dispatch']
    attempts = result['attempts']
    match(result['return_boundaries'], version='nested-return-1', api_publication_reserve_s=.15)
    if result['query_problem'] is None:
        require(not result['published'] and not attempts and not dispatch and
                not result['execution_plan'], 'unbound execution')
        if result['binding']:
            require(result['binding'] == binding, 'early binding')
        return None
    require(result['binding'] == binding, 'public binding')
    match(result['query_problem'], **descriptor(n, sites, key))
    if result['execution_plan'] is None:
        require(not result['published'] and not attempts, 'missing plan')
        return None
    require(len(dispatch) == 4 and {d['backend'] for d in dispatch} == set(RISK),
            'prospective backend inventory')
    match(result['execution_plan'], schema='pgm.execution-plan/1', problem=key,
          attempts=len(dispatch), flow=['filter', 'plan', 'execute'])
    attempted = [d['backend'] for d in dispatch if d['attempted']]
    require(attempted == [a['backend'] for a in attempts], 'attempt order')
    lookup = {a['backend']: a for a in attempts}
    require(sum(F(a['delta']) for a in attempts if 'delta' in a) <= D, 'spent risk')
    meta = result['planning']
    info = meta.get('joint_field') or {}
    planned = info.get('status') == 'PLANNED'
    if arm == 'previous':
        require(not info, 'field forecast on preceding public engine')
    if n <= 8:
        require(dispatch[0]['backend'] == 'structural' and not info,
                'affordable easy-route precedence')
    facts = dict(original_variables=n, source_factors=n*(n+1)//2,
                 source_table_entries=4*n+8*n*(n-1), conditioned_max_arity=2,
                 source_zero_entries=0, source_zeros_imply_sparse_intermediates=False)
    digests = []
    metadata = 4096
    for index, d in enumerate(dispatch):
        backend = d['backend']
        a = lookup.get(backend)
        proof = d['planning_evidence']
        match(proof, schema='pgm.plan-evidence/1', problem_fingerprint=key,
              order=index, policy='automatic', policy_version=version,
              reason=d['reason'], observed_facts=facts,
              publication_guarantees=GUARANTEES[backend],
              guarantees_require_execution_certificate=True,
              prospective_delta=risk[backend])
        instr = {k: d[k] for k in ('backend', 'reason', 'allowance_fraction',
                                     'structural_route', 'planning_evidence')}
        if planned and backend == 'response':
            require(index == 0 and arm == 'current' and d['allowance_fraction'] == .90
                    and d['structural_route'] == 'auto', 'field precedence')
            instr['configuration'] = dict(joint_field=instruction(n, sites, key, binding))
        elif a and 'configuration' in a:
            require(backend == 'structural' and 'native_exact' in a['configuration'],
                    'unexpected configured alternative')
            instr['configuration'] = a['configuration']
        raw = encoded(dict(schema='pgm.execution-plan/1', problem=key,
                           policy='automatic', instruction=instr))
        metadata += 8192 + 8*len(raw)
        digests.append(sha256(raw).hexdigest())
        if a is not None:
            if a.get('outcome') == 'INVALID_PLAN' and not a.get('accepted') and 'delta' not in a:
                continue
            match(a, expected_problem=key, delta=risk[backend],
                  structural_route=d['structural_route'], allowance_fraction=d['allowance_fraction'],
                  execution_plan_fingerprint=digests[-1], planning_evidence=proof)
            require(a.get('configuration') == instr.get('configuration'), 'attempt configuration')
            if a.get('worker_delta') is not None:
                match(a, worker_delta=risk[backend])
            if a.get('worker_problem') is not None:
                match(a, worker_problem=key)
            mechanism = a.get('mechanism') or {}
            field = mechanism.get('joint_field')
            if field is not None:
                require(backend == 'response' and planned, 'field without planned allocation')
                match(field, **instr['configuration']['joint_field'],
                      method_id='joint-field-innovation-v1', problem_fingerprint=key)
                require(field['status'] in ('CERTIFIED', 'REFUSE'), 'field status')
                if 'native_build' in field:
                    require(field['native_build']['binary_sha256'] == field['binary_sha256'],
                            'binary self-binding')
            if backend == 'response':
                check_legacy(mechanism, D/8 if planned else D/4)
    fingerprint = sha256((key + ''.join(digests)).encode()).hexdigest()
    match(result['execution_plan'], fingerprint=fingerprint, metadata_bytes=metadata)
    return fingerprint


def check_legacy(mechanism, allocated):
    """Check prospective spending independently of any legacy row credit."""
    if 'burn_in' in mechanism:
        require(F(mechanism['burn_in']['beta']) == allocated/2, 'legacy burn allocation')
    risks = (mechanism.get('response') or {}).get('risks')
    if risks:
        require([F(risks[x]) for x in ('beta', 'raw_total', 'moment_total', 'mean_total')]
                == [allocated/2, allocated/4, allocated/8, allocated/8]
                and 0 <= F(risks['declared_total']) <= allocated, 'legacy prospective risks')
    cert = mechanism.get('certificate')
    if cert:
        require(0 <= F(cert['total_failure_probability']) <= allocated, 'legacy total')


def ordered(*times):
    return all(type(t) in (int, float) and math.isfinite(t) for t in times) and all(
        x <= y for x, y in zip(times, times[1:]))


def producer(result, idx, count, key, binding, coords, n):
    """Check stamps and recoveries against parent-owned deadlines and identities."""
    a = result['attempts'][idx]
    backend = a['backend']
    match(a, accepted=True, hard_deadline_respected=True, worker_problem=key,
          worker_delta=str(RISK[backend]), delta=str(RISK[backend]))
    require(a['outcome'] not in ('NOT_STARTED', 'DEADLINE', 'MEMORY', 'BACKEND_EXIT',
                                  'OUTPUT_REFUSED', 'CLEANUP_UNRESOLVED', 'INVALID_TASK',
                                  'CERTIFICATE_DEFECT', 'ZERO_EVIDENCE', 'BINDING')
            and not a.get('rejected_inconsistent_candidate')
            and not a.get('staged_candidate_rejected')
            and not a.get('cleanup_interrupt'), 'rejected producer')
    require(count <= a['published'] <= len(coords) and a['peak_tree_rss_bytes'] <= CAP,
            'worker publication or memory cap')
    start, W, A = a['started_s'], a['work_deadline_s'], a['return_deadline_s']
    window = a['execution_window']
    choice = a['planning_evidence']['order']
    admission = result['return_boundaries']['optional_admissions'][choice]
    match(admission, admitted=True, backend=backend, choice=choice)
    t = window['selected_at']
    reserve = lambda allowance: min(.15, max(0., allowance)/10)
    C = W - reserve(W-t) if backend == 'structural' else None
    match(window, schema='pgm.attempt-envelope/1', attempt_return=A, worker_return=W,
          compute_deadline=C)
    match(a, compute_deadline_s=C, return_reserve_s=A-W)
    require(ordered(t, start, W, A) and W == A - reserve(A-t) and
            admission['allowance_s'] == A-t and 0 <= a['wall_s'] <= A-start
            and A-t <= admission['remaining_s'] + 1e-8
            and abs(admission['remaining_s'] +
                    admission['complete_cost']['already_paid_s'] - 19.35) <= 1e-7,
            'attempt envelope')
    if backend != 'structural':
        require(A == t + admission['remaining_s']*a['allowance_fraction'], 'attempt share')
    else:
        stage = a['compute_stage']
        match(stage, allocation=a['setup_allocation'])
        require(stage['allocation']['envelope'] == window and
                stage['compute_deadline_monotonic'] == min(C, stage['ready_monotonic']
                                                         + stage['planned_compute_s']),
                'structural compute stage')
    if len(coords) == 4:
        q = a['query_transport']
        match(q, schema='pgm.query-transport/1', kind='owned-file',
              bytes=len(encoded(coords)), coordinates=4)
        require(q['bytes'] <= q['payload_limit_bytes'], 'query charge')
    else:
        require('query_transport' not in a, 'implicit all transported as explicit query')
    projection = a.get('worker_publication_projection')
    if projection is not None:
        match(projection, schema='query-publication-1', validated_inventory_count=4*n,
              emitted_inventory_count=len(coords), emitted_published=a['published'])
        require(a['published'] <= projection['validated_published'] <= 4*n, 'projection counts')
    for label in ('cleanup', 'cleanup_final'):
        match(a[label], receipt_established=True, unresolved=[], identity_refused=[], killed=[])
    nonce = a['attempt_nonce']
    require(re.fullmatch('[0-9a-f]{32}', nonce), 'nonce')
    stamp, receipt = a['worker_commit'], a['supervisor_receipt']
    match(stamp, schema='pgm.worker-commit/1', attempt_nonce=nonce, binding=binding,
          query_problem=key, worker_return_monotonic=W, compute_deadline_monotonic=C,
          backend=backend, policy='automatic', mode='auto', epsilon=str(EPS),
          delta=str(RISK[backend]), request_delta=str(D), seed=1, memory_mib=3072,
          structural_route=a['structural_route'])
    match(receipt, kind='RECEIPT', scope='public-api', job=f'{idx}-{backend}',
          attempt_nonce=nonce, pid=stamp['worker_pid'], pgid=stamp['worker_pid'],
          leader_create_time=stamp['worker_create_time'],
          supervisor_create_time=a['supervisor_create_time'], deadline_monotonic=W,
          group_empty_at_receipt=True, cleanup_unresolved=False, nested_groups_live_at_receipt=0,
          mem_overshoot_bytes=0, error=None)
    require(receipt['mem_cap_gib'] == 3 and receipt['peak_tree_rss_bytes'] <= CAP and
            ordered(start, receipt['start_monotonic'], stamp['worker_started_monotonic'],
                    stamp['publication_monotonic'], W), 'worker publication time or RSS')
    recovery = a.get('checkpoint_recovery')
    if recovery is not None:
        match(recovery, validated=True, schema='pgm.checked-checkpoint/1', attempt_nonce=nonce,
              payload_ready_monotonic=stamp['publication_monotonic'])
        require(type(recovery['sequence']) is int and recovery['sequence'] >= 0
                and recovery['slot'] == recovery['sequence'] % 2
                and re.fullmatch('[0-9a-f]{64}', recovery['payload_sha256'])
                and receipt['outcome'] in ('TIMEOUT_KILL', 'COMPLETED'), 'checkpoint identity')
    if not recovery or receipt['outcome'] == 'COMPLETED':
        match(receipt, outcome='COMPLETED', outcome_before_cleanup='COMPLETED',
              natural_completion=True, returncode=0, signals_sent=0, pending_signal=None,
              nested_groups_killed=0, nested_receipts_written_by_parent=0,
              descendants_after_leader_exit=0)
        require(a['returncode'] == 0, 'supervisor exit')
    if not recovery:
        require(ordered(stamp['publication_monotonic'], receipt['owned_work_closed_monotonic'], W),
                'late owned-work closure')
    if a.get('parent_work_deadline_observation') and not recovery:
        match(a['completion_reconciliation'], validated=True)
        require(a['completion_reconciliation']['validated_monotonic'] <= A, 'late reconciliation')
    return 'checkpoint' if recovery else 'terminal'


def geometry(result, sites, coords, diagnostic):
    rows = result['answers']
    published = {}
    grades = dict.fromkeys(RANK, 0)
    maximum = None
    totals = {v: [F(0), F(0), F(0), 0] for v in sites}
    seen = set()
    for row in rows:
        v, label = row['variable'], row['state']
        require(type(v) is int and type(label) is int and (v, label) not in seen
                and (v, label) in coords, 'duplicate or out-of-scope row')
        if not diagnostic:
            match(row, var=v)
        seen.add((v, label))
        grade = row['guarantee']
        if grade == 'NOT_PUBLISHED':
            require(not any(k in row for k in ('lo', 'point', 'hi', 'source')),
                    'unpublished payload')
            continue
        require(grade in RANK and all(type(row[k]) is str for k in ('lo', 'point', 'hi')),
                'unknown grade or non-rational label')
        l, p, h = map(F, (row['lo'], row['point'], row['hi']))
        radius = max(p-l, h-p)
        require(0 <= l <= p <= h <= 1 and radius <= EPS and (grade != 'EXACT' or radius == 0),
                'invalid interval, point, grade or accuracy')
        maximum = radius if maximum is None else max(maximum, radius)
        grades[grade] += 1
        for i, x in enumerate((l, p, h, 1)):
            totals[v][i] += x
        published[v, label] = row
    if result.get('query_problem') is not None or diagnostic or published:
        require(seen == set(coords), 'requested inventory differs')
    normalized = {}
    for v, (l, p, h, count) in totals.items():
        require(l <= 1 <= h+4-count, 'infeasible simplex')
        # The public interface allows general coordinate-wise safe points.
        # The stronger normalized point condition is mandatory for a field.
        normalized[v] = (p == 1) if count == 4 else None
    if published:
        require(result['positive_mass_witness'] is True, 'missing positive mass')
    if not diagnostic:
        require(result['K'] == len(seen), 'reported K')
        count = len(published)
        full = count == len(coords)
        grade = (max((g for g in grades if grades[g]), key=RANK.index) if full else
                 'PARTIAL' if count else 'NONE')
        match(result, published=count, guarantee=grade,
              max_published_radius=None if not count else float(maximum))
        require((result['outcome'] == 'COMPLETE') == full and
                (not count or full or result['outcome'] == 'PARTIAL'), 'outcome and inventory')
        require(result['outcome'] not in ('ZERO_EVIDENCE', 'CERTIFICATE_DEFECT',
                                          'BINDING', 'INVALID_TASK', 'INVALID_PLAN'),
                'fatal controller refusal on valid input')
        require(ordered(0, result['wall_s']) and
                result['hard_deadline_respected'] is (result['wall_s'] <= 19.5),
                'controller wall or deadline')
        if not result['hard_deadline_respected']:
            require(not count and result['outcome'] == 'DEADLINE', 'late publication')
        match(result, last_attempted_backend=(result['attempts'][-1]['backend']
                                              if result['attempts'] else None))
    return published, grades, maximum, normalized


def provenance(result, published, key, binding, coords, n):
    attempts = result['attempts']
    counts = Counter()
    for r in published.values():
        idx, backend = r['source']['attempt'], r['source']['backend']
        require(type(idx) is int and 0 <= idx < len(attempts) and
                backend == attempts[idx]['backend'] and
                r['guarantee'] in GUARANTEES[backend], 'producer or route grade')
        counts[idx, backend] += 1
    sources = [dict(attempt=i, backend=b, published=c) for (i,b), c in sorted(counts.items())]
    route = sources[0]['backend'] if len(sources) == 1 else 'mixed' if sources else None
    match(result, publication_sources=sources, backend=route)
    return {idx: producer(result, idx, count, key, binding, coords, n)
            for (idx, _), count in counts.items()}


def rejected(case, func):
    try:
        func()
    except ValueError as exc:
        return str(exc)
    raise ValueError('accepted tampering: ' + case)


def tamper_public(result, arm, n, sites, coords, key, binding):
    checks = {}
    altered = deepcopy(result)
    altered['binding']['model_sha256'] = '0'*64
    checks['binding'] = rejected('binding', lambda: plan(altered, arm, n, sites, key, binding))
    altered = deepcopy(result)
    altered['answers'][-1] = altered['answers'][0]
    checks['duplicate_row'] = rejected('duplicate_row', lambda: geometry(altered, sites, coords, False))
    altered = deepcopy(result)
    i = altered['answers'][0]['source']['attempt']
    a = altered['attempts'][i]
    a['worker_commit']['publication_monotonic'] = a['work_deadline_s'] + .01
    checks['late_publication'] = rejected('late_publication', lambda: producer(
        altered, i, len(coords), key, binding, coords, n))
    return checks


def tamper_field(field, verify):
    checks = {}
    for case in ('wrong_scope', 'gram_cost', 'support', 'confidence', 'reciprocal'):
        a = deepcopy(field)
        if case == 'wrong_scope':
            a['sites'] = [0]
        elif case == 'gram_cost':
            a['proof']['cost_ticks'][0] += 1
        elif case == 'support':
            a['padding_ticks'][0][0] += 1
        elif case == 'confidence':
            a['ell'] -= 1
        else:
            a['reciprocal_sum_ticks'][0][0][0] = 0
        checks[case] = rejected(case, lambda: verify(a))
    return checks


def audit(model, query, answer, arm, native, scope, n, diagnostic=False, tamper=False):
    model, query, answer = map(Path, (model, query, answer))
    if not isinstance(native, dict):
        native = read(native)
    require(arm in VERSIONS and (not diagnostic or (arm == 'current' and n in (4, 8))),
            'unsupported arm or diagnostic')
    require(not tamper or (n == 4 and arm == 'current'), 'tamper window')
    sites, coords = inventory(n, scope)
    spec = dict(kind='marginal', sites=sites if scope == 'SINGLE' else 'all',
                epsilon=str(EPS), delta=str(D))
    require(query.read_bytes() == (json.dumps(spec, separators=(',', ':')) + '\n').encode(),
            'query bytes')
    binding, tabs, B = source(model, n)
    key = problem_digest(binding, tabs, scope == 'SINGLE', n)
    result = read(answer)
    checks = {}
    exact_check = trace = field_stats = None
    rec = None
    plan_hash = None
    via = {}
    published, grades, maximum, normalized = geometry(result, sites, coords, diagnostic)
    if diagnostic:
        match(result, binding=binding, outcome='COMPLETE', positive_mass_witness=True)
        rec = result['mechanism']['joint_field']
    else:
        plan_hash = plan(result, arm, n, sites, key, binding)
        via = provenance(result, published, key, binding, coords, n)
        for i, attempt in enumerate(result['attempts']):
            f = (attempt.get('mechanism') or {}).get('joint_field')
            if f is None:
                continue
            if 'native_build' in f:
                match(f, native_build=native, binary_sha256=native['binary_sha256'])
            if 'B' in f:
                require(f['B'] == B, 'retained start bound')
            if i in via:
                if f['status'] == 'CERTIFIED':
                    require(len(via) == 1 and len(published) == len(coords) and
                            attempt['guarantee'] == 'PAC' and attempt['outcome'] == 'COMPLETE',
                            'field producer scope')
                    rec = f
                else:
                    require(f.get('legacy_attempted') is True, 'field refusal without fallback')
        if tamper:
            checks = tamper_public(result, arm, n, sites, coords, key, binding)
    if rec is not None:
        def verify(record):
            return verify_field(record, published, sites, binding, tabs, B, key, n, native,
                                diagnostic=diagnostic)
        field_stats = verify(rec)
        require(all(normalized.values()), 'field point normalization')
        if diagnostic:
            from tapeaudit import verify_tape
            trace = verify_tape(model, result)
            if tamper:
                checks = tamper_field(rec, verify)
    if n <= 8:
        require(len(published) == len(coords) and
                (diagnostic or (result['backend'] == 'structural'
                                and grades['PAC'] == 0)), 'tiny completion or precedence')
        exact_check = exact(tabs, n, sites, published)
    sizes = preflight() if arm == 'current' and n == 4 and not diagnostic else None
    extra = model_stats(tabs, B, n) if arm == 'current' and scope == 'SINGLE' and not diagnostic else None
    verified = bool(published) and (rec is not None or exact_check is not None)
    if verified:
        status, reason = 'VERIFIED', None
    elif published:
        status = 'REPORTED_UNVERIFIED'
        reason = ('No independent route proof for retained rows. Legacy records lack full '
                  'occupation and observer statistics. No large-model exact reference.')
    else:
        status, reason = 'REFUSAL', (result.get('error') or result['outcome'])
    require(not any(k.split('.')[0] == 'pgm' for k in sys.modules), 'solver imported')
    return dict(status=status, valid=True, verified=verified,
                complete=verified and len(published)==len(coords),
                diagnostic=diagnostic, field=rec is not None, field_stats=field_stats,
                published=len(published), verified_rows=len(published) if verified else 0,
                grades=grades, tamper=checks, reason=reason, problem=key,
                plan=plan_hash, B=B, route=result.get('backend'), publication_via=via,
                radius=None if maximum is None else str(maximum), exact=exact_check,
                normalized_point_by_site=normalized, trace_audit=trace, size_checks=sizes,
                model_stats=extra, arm=arm, n=n, scope=scope, requested=len(coords),
                query_sha256=sha256(query.read_bytes()).hexdigest(),
                answer_sha256=sha256(answer.read_bytes()).hexdigest(), **binding)


def main():
    parser = argparse.ArgumentParser()
    for key in ('model', 'query', 'answer', 'arm', 'native', 'scope'):
        parser.add_argument(key)
    parser.add_argument('n', type=int)
    parser.add_argument('--diagnostic', action='store_true')
    parser.add_argument('--tamper', action='store_true')
    args = parser.parse_args()
    try:
        data = audit(**vars(args))
        print(json.dumps(data, allow_nan=False))
    except Exception as exc:
        traceback.print_exc()
        print(json.dumps(dict(status='INVALID', valid=False, verified=False, complete=False,
                              reason=f'{type(exc).__name__}: {exc}')))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
