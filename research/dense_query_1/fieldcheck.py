"""Offline DENSE-QUERY-1 field and public audit from exact byte strings.

No producer imports. The external monitor checks outer wall/RSS and process exit.
DS1 supplies the independent mesh, Gram, support, point, worker and provenance
checks. This adapter rebuilds ordered, explicit, arbitrary-target problems,
including changed budgets and descriptor sizes, and charges missing pairs.
The checked statistics are conditional evidence, not a trajectory attestation.
"""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import math
from pathlib import Path
import sys

# The pinned review modules add their own import roots. Do not let those
# roots shadow the caller's scoring, generator or validation scripts.
_original_path = sys.path[:]
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from research.dense_scaling_1.publicaudit import (
    RISK, EPS, D, CAP, GUARANTEES, check_legacy, geometry, provenance,
    require, match, encoded, ordered)
from research.dense_scaling_1.fieldaudit import (
    GRID, CUNIT, SCORE, integer, same, support, _point, _spectral)
sys.path[:] = _original_path

# A separate look inventory avoids importing the clock from the producer.
LOOKS = [256, 512, 1024, 2048, 4096, 8192, 16384, 32768,
         49152, 65536, 81920, 98304, 114688, 131072, 196608, 262144]
EPSILONS = dict(G=EPS, L0=F(1,400), L1=F(1,400), R=F(1,64))
METHOD = 'joint-field-innovation-v1'
VERSION = 'joint-field-1'


def digest(raw):
    return sha256(raw).hexdigest()


def source(raw, evidence):
    """Separate byte parser. Preserve scope sequence for fingerprints but
    fold exact products in canonical orientation for the gap and start bound.
    Strictly positive constants cancel from normalized probabilities.
    """
    stream = iter(raw.split())
    require(next(stream) == b'MARKOV' and evidence.split() == [b'0'], 'law or evidence')
    n = int(next(stream))
    require(2 <= n <= 128 and [int(next(stream)) for _ in range(n)] == [4]*n, 'free sites')
    count = int(next(stream))
    require(1 <= count <= 32768, 'factor count')
    scopes, tabs = [], {}
    for _ in range(count):
        d = int(next(stream))
        require(0 <= d <= 2, 'factor arity')
        s = tuple(int(next(stream)) for _ in range(d))
        require(len(set(s)) == d and all(0 <= i < n for i in s), 'scope')
        scopes.append(s)
    for s in scopes:
        require(int(next(stream)) == 4**len(s), 'factor volume')
        key = tuple(sorted(s))
        for a in product(range(4), repeat=len(s)):
            f = F(next(stream).decode('ascii'))
            require(f > 0, 'strict positivity')
            if not s:
                continue
            u = tuple(a[s.index(v)] for v in key)
            tab = tabs.setdefault(key, {})
            z = tab[u] = f * tab.get(u, F(1))
            require(max(z.numerator.bit_length(), z.denominator.bit_length()) <= 2048,
                    'folded coefficient range')
    require(next(stream, None) is None, 'unused input')
    require(all((v,) in tabs for v in range(n)), 'missing unary')
    B = 2*n
    max_range = F(1)
    for s, t in tabs.items():
        hi = max(t.values())
        max_range = max(max_range, hi/min(t.values()))
        # ceil(log2(hi / first)) == bit_length(ceil(hi / first) - 1).
        B += (math.ceil(hi/t[(0,)*len(s)])-1).bit_length()
    binding = dict(model_sha256=digest(raw), evidence_sha256=digest(evidence))
    return n, scopes, tabs, B, max_range, binding


def exponents(risk, k):
    events = len(LOOKS) * k * 4 * 2
    e = F(271828,100000)
    require(e < sum(F(1,math.factorial(i)) for i in range(10)), 'exp bound')
    burn = next(x for x in range(1,257) if 1/(2*e**x) <= risk/16)
    ell = next(x for x in range(1,257) if events/e**x <= 15*risk/16)
    total = 1/(2*e**burn) + events/e**ell
    require(total <= risk and (burn,ell) == ((18,21) if risk==D/8 else (20,23)),
            'allocation or tail count')
    return burn, ell, total


def _describe(parsed, sites, kind):
    n, scopes, _, _, _, binding = parsed
    k = len(sites)
    require(k == (2 if kind=='L0' else 1) and len(set(sites)) == k and
            all(type(i) is int and 0 <= i < n for i in sites), 'target sites')
    eps, delta = EPSILONS[kind], D if kind=='G' else D/4
    h = sha256(b'query-problem-1')
    for label in sorted(binding):
        h.update((label + binding[label]).encode('ascii'))

    def put(x):
        b = x.to_bytes(max(1, (x.bit_length()+7)//8), 'big')
        h.update(b'+' + len(b).to_bytes(8, 'big') + b)

    def seq(items):
        put(len(items))
        for item in items:
            put(item)

    seq([4]*n)
    put(0)
    put(len(scopes))
    for s in scopes:
        seq(s)
    h.update(b'explicit')
    queries = [[v,a] for v in sites for a in range(4)]
    put(len(queries))
    for q in queries:
        seq(q)
    values = [eps.numerator, eps.denominator, delta.numerator, delta.denominator, 1]
    for x in values + [CAP]:
        put(x)
    h.update(b'auto')
    key = h.hexdigest()
    numeric_bytes = sum((x.bit_length()+7)//8 for x in values)
    charge = (8192 + 128*n + 160*len(scopes) + 128*sum(map(len,scopes))
              + 224*len(queries) + 4*numeric_bytes)
    problem = dict(schema='query-problem-1', fingerprint=key, query_kind='explicit',
                   requested_coordinate_count=4*k, requested_variable_count=k,
                   retained_factor_count=len(scopes), evidence_conditioned_factor_count=0,
                   representation='all_original_factors_with_conditioned_scopes',
                   reduction='identity', original_state_mapping='identity',
                   global_positive_mass_required=True,
                   normalization_scope='entire_evidence_conditioned_model',
                   epsilon=str(eps), request_delta=str(delta), mode='auto', seed=1,
                   memory_bytes=CAP, descriptor_charge_bytes=charge)
    entries = sum(4**len(s) for s in scopes)
    burn, ell, _ = exponents(delta/8, k)
    # The fingerprint preserves explicit caller order. The native tensor is
    # indexed by the sorted nonobserved mask even when Q > A.
    instruction = dict(schema='pgm.joint-field/1', problem=key, binding=binding,
                       free=list(range(n)), sites=sorted(sites), query_kind='explicit',
                       epsilon=str(eps), stride=8*n, source_entries=entries,
                       workspace_bytes=(224<<20)+1024*entries+8192*n*n+2048*n*k+charge,
                       gap='signed-row-geometry-mesh8', coefficients='conditional-innovation-22',
                       entropy='independent OS bits', legacy_delta=str(delta/8),
                       allocated_delta=str(delta/8), burn_exponent=burn, ell=ell,
                       tail_events=128*k, checkpoints=LOOKS)
    require(instruction['workspace_bytes'] <= CAP, 'workspace too large')
    choice = dict(backend='response', structural_route='auto',
                  reason='positive four-state pairs, checked joint-field responses before legacy response',
                  allowance_fraction=.90, configuration=dict(joint_field=instruction))
    return dict(problem=problem, choice=choice, queries=queries)


def describe(model, evidence, sites, kind):
    return _describe(source(model, evidence), sites, kind)


def _native(record, native):
    match(record, native_build=native, binary_sha256=native['binary_sha256'],
          random_source='Linux getrandom(GRND_NONBLOCK), independent uniform bits, request seed unused')
    match(native, uses_request_seed=False, independent_uniform_bits_assumed=True,
          source_sha256='f5715e80526d6928b51029f6e43a0ba597f9a220cadb0610e55722d4d6b70cd7',
          random_source='getrandom(GRND_NONBLOCK)', platform='linux', abi=1,
          flags=['-std=c++17', '-O3', '-ffp-model=strict', '-ffp-contract=off',
                 '-fno-fast-math', '-fno-unsafe-math-optimizations', '-fno-reciprocal-math',
                 '-fno-associative-math', '-fPIC', '-shared'])
    require('random_seed_hex' not in record and 'clang' in native['compiler_version'].lower(),
            'native build or entropy')


def _history(record, eta, certified):
    ell, eps = record['ell'], F(record['epsilon'])
    obs = integer(record.get('observations', 0))
    require(0 <= obs <= LOOKS[-1] and obs%128==0, 'batch count')
    history = record.get('history', [])
    permissible = [m for m in LOOKS if m <= obs]
    # A refusal during scoring can lack the last reached look.
    if not certified and obs in LOOKS and len(history)+1 == len(permissible):
        permissible.pop()
    require(len(history)==len(permissible), 'look count')
    for m, pair in zip(permissible,history,strict=True):
        require(len(pair)==2 and integer(pair[0])==m and 0<=integer(pair[1])<=GRID,
                'look sequence or radius')
        if m*eta <= ell:
            require(pair[1]==GRID, 'empty numerator')
        if m < obs:
            require(F(pair[1],GRID) > eps, 'earlier reported pass')
    if certified:
        require(obs in LOOKS and obs*eta > ell and history[-1][1]==integer(record['radius_ticks'])
                and F(record['radius_ticks'],GRID)<=eps, 'terminal look')
    return obs


def _points(record, answers, widths, penalty):
    M = record['observations']
    tiles = record['reciprocal_sum_ticks']
    sites = record['sites']
    require(integer(record['point_scale'])==GRID and len(tiles)==len(sites) and
            set(answers)==set(product(sites,range(4))), 'point inventory')
    attained, deficit = 0, F(0)
    for j,v in enumerate(sites):
        require(len(tiles[j])==4, 'reciprocal label count')
        box, points = [], []
        for a,pair in enumerate(tiles[j]):
            c = F(1,4)+F(widths[j][a],CUNIT)
            require(len(pair)==2 and all(M*(SCORE//80+1) <= integer(t) <= M*(5*SCORE+2)
                                         < (1<<63) for t in pair), 'reciprocal range')
            # Harmonic <= arithmetic for each complementary score stream.
            gap = 1+2*c - sum(F(M*SCORE,t) for t in pair)
            require(gap>=0, 'complementary harmonic bound')
            deficit = max(deficit,gap)
            l,r = [max(0,math.floor(GRID*((M-penalty)*SCORE/t-c))) for t in pair]
            box.append((l, GRID-r))
            row = answers[v,a]
            coords = tuple(GRID*F(row[name]) for name in ('lo','point','hi'))
            require(row['guarantee']=='PAC' and all(v.denominator==1 for v in coords),
                    'coordinate grade or grid')
            points.append(coords)
        # DS1 verifies simplex intersection, normalized sum, feasibility,
        # infeasibility at one fewer tick and lexicographic tie break.
        attained = max(attained, _point(box,points)[0])
    require(record['radius_ticks']==attained, 'attained radius')
    return attained, deficit


def _field(record, expected, parsed, native, published=None):
    n, _, tabs, B, span, _ = parsed
    k = len(expected['sites'])
    match(record, **expected, method_id=METHOD, problem_fingerprint=expected['problem'])
    require(record['status'] in ('CERTIFIED','REFUSE'), 'field status')
    require(ordered(0,record['total_inside_s']), 'field elapsed')
    certified = record['status']=='CERTIFIED'
    if certified:
        require(not record.get('legacy_attempted') and record['B']==B, 'field vs legacy')
    if 'B' in record:
        require(integer(record['B'])==B and span<=16, 'initial mass or dynamic range')
    if 'native_build' in record:
        _native(record,native)
    if 'margin_m' in record:
        m = F(record['margin_m'])
        require(0<m<=1 and F(record['proof']['m'])==m, 'reported margin')
        eta = 8*m/(1+8*m)
        burn = math.ceil((F(347,1000)*B + expected['burn_exponent'])*n/m)
        require(integer(record['burn'])==burn and F(record['eta'])==eta, 'burn or stride')
        obs = _history(record,eta,certified)
        done = integer(record.get('burn_completed',0))
        require(0 <= done <= burn and (done==burn or (done%60000==0 and obs==0)), 'burn prefix')
        updates = done + 8*n*obs
        if 'random_uint64_consumed' in record:
            words = integer(record['random_uint64_consumed'])
            require(words >= updates, 'word prefix')
            if certified:
                require(updates==integer(record['updates']) and
                        (words==updates if 2048%n==0 else words <= 64*updates),
                        'update or site rejection count')
    if not certified:
        require(published is None and record.get('refusal_kind') and record.get('reason'),
                'field refusal')
        return dict(status='REFUSAL', reason=record['reason'], verified=False,
                    missing=[key for key in ('gram_b64','coefficients_b64','reciprocal_sum_ticks')
                             if key not in record])
    require('native_build' in record and 'margin_m' in record and 'random_uint64_consumed' in record
            and same(record['groups'],[[i] for i in range(n)]) and record['gap_method']=='rowgeom'
            and done==burn, 'field proof inventory')
    stats = _spectral(record,tabs,n,True)
    # FM45/DS1 charge all dense pairs in debit geometry, but take logarithms
    # only on present pair tables. Correct the complete-graph work annotation.
    edges = sum(len(s)==2 for s in tabs)
    stats.update(audit_mpfr160_logs=32*edges, padded_missing_pairs=n*(n-1)//2-edges)
    widths = support(record,k,n)
    b,ell,total = exponents(F(expected['allocated_delta']),k)
    rate = 36*n*n + 16*k*n
    core = 4*n*burn + rate*obs
    require(core==4*n*(updates+n*obs)+16*k*n*obs, 'core identity')
    stats.update(B=B, burn=burn, burn_exponent=b, ell=ell, stride=8*n, eta=str(eta),
                 risk_upper=str(total), gap=str(m/n), observations=obs, updates=updates,
                 words=words, rejected_words=words-updates, refills=(words+8191)//8192,
                 products_per_observation=rate, core_products=core, audit_support_entries=16*k*n,
                 max_support_ticks=max(map(max,widths)), coordinates=4*k,
                 coefficient_sha256=record['coefficient_sha256'])
    if published is None:
        return dict(status='NOT_PUBLISHED',verified=False,**stats)
    radius, deficit = _points(record,published,widths,F(ell)/eta)
    return dict(status='VERIFIED',verified=True,radius_ticks=radius,
                max_harmonic_deficit=str(deficit),audit_endpoint_floors=8*k,**stats)


# Adapted from DS1 publicaudit.plan. No production imports.
def _plan(result, parsed, spec):
    """Hash the canonical ordered instructions, including unused alternatives.

    The actual instruction body is reconstructed from dispatch and, for the
    scheduled native/field configurations in this panel, attempt.configuration.
    Never use an attempt's possibly overwritten diagnostic 'reason'.
    """
    n, scopes, _, _, _, binding = parsed
    descriptor = spec['problem']
    key, version = descriptor['fingerprint'], VERSION
    field_choice = spec['choice']
    field_instruction = field_choice['configuration']['joint_field']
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
    match(result['query_problem'], **descriptor)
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
    if planned:
        pairs = n*(n-1)//2
        opening = (36*n*n+16*n)*LOOKS[0]
        forecast = (0.65 + field_instruction['source_entries']/100_000 + pairs/2_500
                    + (4*n)**3/40_000_000 + opening/500_000_000)
        match(info,pairs=pairs,matrix_dimension=4*n,target_sites=1,
              workspace_bytes=field_instruction['workspace_bytes'],opening_forecast_s=forecast,
              first_checkpoint_products=opening,max_sample_updates=LOOKS[-1]*8*n,
              protected_continuation_fraction='1/10',completion_guarantee=False)
        require(forecast <= info['available_s'], 'field opening')
    facts = dict(original_variables=n, source_factors=len(scopes),
                 source_table_entries=field_instruction["source_entries"], conditioned_max_arity=2,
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
            require(index == 0 and d['reason']==field_choice['reason'] and d['allowance_fraction'] == .90
                    and d['structural_route'] == 'auto', 'field precedence')
            instr['configuration'] = field_choice['configuration']
        elif a and a.get('configuration') is not None:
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


def _truth(n,tabs,published,epsilon):
    """Tiny-only exact enumeration, with an arbitrary denominator per factor."""
    integer_factors = []
    for scope,t in tabs.items():
        scale = math.lcm(*(x.denominator for x in t.values()))
        integer_factors.append((scope,{s:int(x*scale) for s,x in t.items()}))
    totals = {v:[0]*4 for v,_ in published}
    mass = 0
    for state in product(range(4),repeat=n):
        w = math.prod(t[tuple(state[i] for i in scope)] for scope,t in integer_factors)
        for v in totals:
            totals[v][state[v]] += w
        mass += w
    truth = {}
    for (v,s),row in published.items():
        p = F(totals[v][s],mass)
        require(F(row['lo'])<=p<=F(row['hi']) and abs(p-F(row['point']))<=epsilon,
                'tiny truth outside published certificate')
        truth[f'{v},{s}'] = str(p)
    return dict(worlds=4**n, factor_products=4**n*len(tabs), truth=truth)


def verify(model, evidence, sites, result, native, kind, seconds=19.5):
    """Verify raw solve result or public infer.to_dict() against exact bytes.

    G is only credited for a complete, replayed field proof or an independently
    checked tiny law. A later fallback that publishes after field refusal is
    recorded as such. Missing large-model fallback proof earns no credit.
    """
    require(not any(k.split('.')[0]=='pgm' for k in sys.modules), 'solver imported')
    parsed = source(model,evidence)
    n, scopes, tabs, B, span, binding = parsed
    spec = _describe(parsed,sites,kind)
    key = spec['problem']['fingerprint']
    instr = spec['choice']['configuration']['joint_field']
    coords = list(product(sites,range(4)))
    stats = exact = plan_hash = reason = None
    via = {}
    if kind=='G':
        require(seconds==19.5, 'public budget')
        published, _, maximum, normalized = geometry(result,sites,coords,False)
        plan_hash = _plan(result,parsed,spec)
        via = provenance(result,published,key,binding,coords,n)
        route, grade = result['backend'], result['guarantee']
        producer = 'legacy-response' if route=='response' else route
        for i,attempt in enumerate(result['attempts']):
            field = (attempt.get('mechanism') or {}).get('joint_field')
            if field is None:
                if i in via and attempt['backend']=='response' and (
                        attempt.get('configuration') or {}).get('joint_field'):
                    require(False,'missing planned field record in response publication')
                continue
            require(stats is None, 'duplicate field attempt')
            used = i in via and field['status']=='CERTIFIED'
            if used:
                require(len(via)==1 and len(published)==len(coords) and
                        attempt['guarantee']=='PAC' and attempt['outcome']=='COMPLETE'
                        and all(normalized.values()), 'public field inventory')
                producer = METHOD
            elif i in via:
                require(field.get('legacy_attempted') is True,'unexplained fallback')
            stats = _field(field,instr,parsed,native,published if used else None)
    else:
        match(result,binding=binding)
        field = result['mechanism']['joint_field']
        require(not field.get('legacy_attempted'), 'direct subcall fallback')
        rows = result['answers']
        published = {(r['variable'],r['state']):r for r in rows}
        require(len(published)==len(rows) and all(type(v) is int and type(s) is int
                for v,s in published), 'duplicate or malformed subanswer')
        if field['status']=='CERTIFIED':
            match(result,outcome='COMPLETE',positive_mass_witness=True)
            require(list(published)==list(product(sorted(sites),range(4))), 'native row order')
        else:
            match(result,outcome='FIELD_REFUSED',positive_mass_witness=False,answers=[])
        stats = _field(field,instr,parsed,native,published or None)
        route = 'field'
        producer = METHOD if published else None
        grade = 'PAC' if published else 'NONE'
        maximum = F(stats['radius_ticks'],GRID) if published else None
    if n<=8 and published:
        exact = _truth(n,tabs,published,EPSILONS[kind])
    field_answer = producer==METHOD
    verified = bool(published) and (field_answer or exact is not None)
    if verified:
        status = 'VERIFIED'
    elif published:
        status = 'REPORTED_UNVERIFIED'
        reason = 'Fallback without an independently replayable full witness.'
    else:
        status = 'REFUSAL'
        reason = (stats or {}).get('reason') or result.get('error') or result['outcome']
    return dict(status=status, valid=True, verified=verified, complete=verified and len(published)==len(coords),
                kind=kind,n=n,B=B,field=field_answer,field_stats=stats,
                exact=exact,grade=grade,producer=producer,route=route,reason=reason,
                published=len(published),requested=len(coords),problem=key,
                radius=None if maximum is None else str(maximum),plan=plan_hash,
                publication_via=via,max_range=str(span),source_factors=len(scopes),
                source_entries=instr['source_entries'], **binding)
