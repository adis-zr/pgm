"""Offline DENSE-QUERY-3 field and public audit from exact byte strings.

No producer imports. The external monitor checks outer wall/RSS and process exit.
DS1 supplies the independent mesh, Gram, support, point, worker and provenance
checks. This adapter rebuilds ordered, explicit, arbitrary-target problems,
including changed budgets and descriptor sizes, and charges missing pairs.
The checks establish consistency of the retained statistics only.
"""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import math
from pathlib import Path
import numpy as np
import gmpy2 as gp
import sys

# The pinned review modules add their own import roots. Do not let those
# roots shadow the caller's scoring, generator or validation scripts.
_original_path = sys.path[:]
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from research.dense_scaling_1.publicaudit import (
    RISK, EPS, D, CAP, GUARANTEES, check_legacy, geometry, provenance,
    require, match, encoded, ordered)
from research.dense_scaling_1.fieldaudit import (
    GRID, CUNIT, SCORE, integer, same, support, _point, _spectral, _unpack)
from research.dense_scaling_1 import rowgap
sys.path[:] = _original_path

# A separate look inventory avoids importing the clock from the producer.
LOOKS = [256, 512, 1024, 2048, 4096, 8192, 16384, 32768,
         49152, 65536, 81920, 98304, 114688, 131072, 196608, 262144]
EPSILONS = dict(G=EPS, L0=F(1,400), L1=F(1,400), L2=F(1,400), L3=F(1,400), R=F(1,16))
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
    require((risk,k) in {(D/8,1), (D/32,2), (D/48,1)}, 'allocation or target count')
    events = len(LOOKS) * k * 4 * 2
    e = F(271828,100000)
    require(e < sum(F(1,math.factorial(i)) for i in range(10)), 'exp bound')
    burn = next(x for x in range(1,257) if 1/(2*e**x) <= risk/16)
    ell = next(x for x in range(1,257) if events/e**x <= 15*risk/16)
    total = 1/(2*e**burn) + events/e**ell
    require(1/(2*e**(burn-1)) > risk/16 and events/e**(ell-1) > 15*risk/16, 'minimality')
    require(total <= risk and (burn,ell) == ((18,21) if risk==D/8 else (20,23)),
            'allocation or tail count')
    return burn, ell, total


def _describe(parsed, sites, kind):
    n, scopes, _, _, _, binding = parsed
    k = len(sites)
    require(k == (2 if kind=='L0' else 1) and len(set(sites)) == k and
            all(type(i) is int and 0 <= i < n for i in sites), 'target sites')
    eps, delta = EPSILONS[kind], D if kind=='G' else D/4 if kind=='L0' else D/6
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


def _history(record, eta, certified, progressive=False):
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
        if m < obs and not progressive:
            require(F(pair[1],GRID) > eps, 'earlier reported pass')
    if certified:
        require(obs in LOOKS and history[-1][1]==integer(record['radius_ticks']) and
                (progressive or (obs*eta > ell and F(record['radius_ticks'],GRID)<=eps)),
                'terminal look')
    return obs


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
            stats = _field(field,instr,parsed,native,published if used else None, public=True)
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


def _binary_tie_check(tabs, sites, n):
    """Reconstruct the host's rounded slopes solely for ambiguous provenance.

    Preserve the slow/fast axes of the host log rows. This branch is a
    diagnostic check of dyadic provenance. Support applies to actual dyadics.
    """
    c = []
    for v in sites:
        f = tabs[v,]
        u = np.array([float(f[a,] / max(f.values())) for a in range(4)])
        weights = np.ones((n, 4, 4))
        for j in range(n):
            s = min(v,j), max(v,j)
            if s not in tabs:
                continue
            tab = tabs[s]
            peak = max(tab.values())
            for a,b in product(range(4), repeat=2):
                weights[j,b,a] = float(tab[(a,b) if j>v else (b,a)] / peak)
        rows = np.log(weights.swapaxes(1,2))
        centers = rows.mean(axis=-1)
        logits = np.log(u) + centers.sum(axis=0)
        dist = np.exp(logits - max(logits))
        dist /= dist.sum()
        centered = rows-centers[:,:,None]
        excess = centered - (centered*dist[None,:,None]).sum(axis=1)[:,None,:]
        c.append(np.rint((excess*dist[None,:,None]).swapaxes(0,1)*CUNIT))
    return np.array(c, dtype=np.int32)


def _coefficients(record, tabs, sites, n, stats):
    """Compute unscaled log interactions in MPFR from exact rational factors."""
    k = len(sites)
    nearest = np.zeros((k,4,n,4), dtype=np.int32)
    close = []
    logs = 0
    def logarithm(x):
        nonlocal logs
        logs += 1
        return gp.log(gp.mpfr(gp.mpq(x.numerator, x.denominator)))
    with gp.context(precision=192, round=gp.RoundToNearest):
        mindist = gp.mpfr(1)/2
        for i,v in enumerate(sites):
            intercept = [logarithm(tabs[v,][a,]) for a in range(4)]
            fluctuations = {}
            for j in range(n):
                edge = tuple(sorted((v,j)))
                if edge not in tabs:
                    continue
                diff = []
                for a in range(4):
                    row = [logarithm(tabs[edge][(a,b) if v<j else (b,a)]) for b in range(4)]
                    center = sum(row)/4
                    intercept[a] += center
                    diff.append([s-center for s in row])
                fluctuations[j] = diff
            e = [gp.exp(x-max(intercept)) for x in intercept]
            p = [x/sum(e) for x in e]
            for j,diff in fluctuations.items():
                for b in range(4):
                    mean = sum(p[a]*diff[a][b] for a in range(4))
                    for a in range(4):
                        x = CUNIT*p[a]*(diff[a][b]-mean)
                        tick = int(gp.rint(x))
                        require(abs(tick) <= CUNIT+1, 'reconstructed coefficient range')
                        nearest[i,a,j,b] = tick
                        dist = gp.mpfr(1)/2 - abs(x-tick)
                        mindist = min(mindist, dist)
                        if dist <= gp.mpfr(1)/4096:
                            close.append(dict(index=[i,a,j,b], value=str(x), nearest=tick))
    check_tensor = nearest.copy()
    if close:
        # Predeclared diagnostic threshold in units of one slope tick. No
        # numeric tolerance on the selected coefficient or coefficient hash.
        binary = _binary_tie_check(tabs, sites, n)
        for near in close:
            ndx = tuple(near['index'])
            observed = int(binary[ndx])
            near['host_tick'] = observed
            require(abs(observed-near['nearest']) <= 1, 'coefficient near-tie mismatch')
            check_tensor[ndx] = observed
        require(np.array_equal(check_tensor,binary), 'coefficient disagreement outside near-tie')
    require(digest(check_tensor.tobytes()) == record['coefficient_sha256'], 'coefficient digest')
    # Also redo the pinned DS1 guard independently on the transported tensor.
    if 'coefficients_b64' in record:
        widths = support(record,k,n)
        require(np.array_equal(check_tensor, np.load(_unpack(record['coefficients_b64']),
                                                    allow_pickle=False)), 'coefficient tensor provenance')
    else:
        # A refusal can omit transport. The digest still binds a unique
        # reconstructed candidate under the assumed collision resistance.
        t = check_tensor.astype(np.int64)
        bounds = np.abs(t).max(axis=-1)
        require(bounds.max() <= CUNIT and bounds.sum(axis=2).max() <= 24*CUNIT,
                'reconstructed control bound')
        w = np.ptp(t,axis=-1).sum(axis=2)
        require(w.max() <= 32*CUNIT and same(w.tolist(),record['padding_ticks']),
                'reconstructed support')
        widths = w.tolist()
    stats.update(audit_mpfr192_logs=logs, audit_mpfr192_exp=4*k,
                 audit_entries_quantized=logs-4*k, audit_coeff_near_ties=len(close),
                 audit_host_log64=(16*n+4)*k if close else 0, audit_host_exp64=4*k if close else 0,
                 audit_support_entries=16*k*n, max_support_ticks=max(map(max,widths)),
                 coefficient_sha256=record['coefficient_sha256'],
                 tensor_transported='coefficients_b64' in record,
                 coefficient_mpfr192_sha256=digest(nearest.tobytes()),
                 coefficient_min_half_tick_distance=str(mindist), coefficient_near_ties=close)
    return widths


def _optimal(box):
    """Closed form from all 15 nonempty subsets. No binary search."""
    require(all(0<=l<=u<=GRID for l,u in box) and
            sum(l for l,_ in box)<=GRID<=sum(u for _,u in box), 'raw box infeasible')
    lo = [max(x,GRID-sum(h for j,(_,h) in enumerate(box) if i!=j))
          for i,(x,_) in enumerate(box)]
    hi = [min(y,GRID-sum(l for j,(l,_) in enumerate(box) if i!=j))
          for i,(_,y) in enumerate(box)]
    d = [y-x for x,y in zip(lo,hi)]
    available = min(GRID-sum(lo),sum(hi)-GRID)
    r = (max(d)+1)//2
    for mask in range(1,16):
        num = sum(w for i,w in enumerate(d) if mask>>i & 1) - available
        r = max(r, -(-num//mask.bit_count()))
    bottom = [max(x,y-r) for x,y in zip(lo,hi)]
    p = [min(y,x+r) for x,y in zip(lo,hi)]
    for i in reversed(range(4)):
        p[i] -= min(p[i]-bottom[i],sum(p)-GRID)
    points = list(zip(lo,p,hi))
    require(_point(box,points)[0]==r, 'point feasibility or tie break')
    return r,points


def _statistics(ticks, previous, count, elapsed, widths, sites, penalty, stats):
    require(type(ticks) is list and len(ticks)==len(sites), 'reciprocal site shape')
    output = []
    boxes = []
    radius = 0 if count>penalty else GRID
    deficit = F(0)
    for i,v in enumerate(sites):
        require(type(ticks[i]) is list and len(ticks[i])==4, 'reciprocal state shape')
        raw = []
        for a,pair in enumerate(ticks[i]):
            require(type(pair) is list and len(pair)==2, 'reciprocal pair')
            increment = [integer(t) - (previous[i][a][j] if previous else 0)
                         for j,t in enumerate(pair)]
            for length, data in ((count,pair),(elapsed,increment)):
                require(all(length*(SCORE//80+1) <= t <= length*(5*SCORE+2) < 2**63
                            for t in data), 'reciprocal range or increment')
                offset = F(1,4)+F(widths[i][a],CUNIT)
                slack = 1+2*offset - sum(F(length*SCORE,t) for t in data)
                require(slack >= 0, 'complementary harmonic bound')
                if length==count:
                    deficit = max(deficit,slack)
            stats['audit_tick_checks'] += 2
            if count>penalty:
                floors = [max(0, math.floor(GRID*((count-penalty)*SCORE/t-offset)))
                          for t in pair]
                raw.append((floors[0], GRID-floors[1]))
                stats['audit_endpoint_floors'] += 2
        if count>penalty:
            r,points = _optimal(raw)
            radius = max(radius,r)
            stats['audit_projections'] += 1
            boxes.append([[str(F(l,GRID)),str(F(u,GRID))] for l,_,u in points])
            output.extend(dict(variable=v,state=a,lo=str(F(l,GRID)),hi=str(F(u,GRID)),
                               point=str(F(p,GRID)),guarantee='PAC')
                          for a,(l,p,u) in enumerate(points))
    return radius,boxes or None,output,str(deficit)


def _looks(record, obs, eta, widths, public, published, stats, progressive=False):
    """Replay every available look. Never interpolate global scalar history."""
    sites = record['sites']
    eps, penalty = F(record['epsilon']), F(record['ell'])/eta
    history = record.get('history',[])
    terminal = record.get('reciprocal_sum_ticks')
    observed = record.get('tick_history',[])
    if public:
        require('tick_history' not in record,'unexpected global telemetry')
        counts = [m for m,_ in history]
    else:
        require(type(observed) is list and len(history) <= len(observed) <= len(history)+1,
                'tick history length')
        counts = LOOKS[:len(observed)]
        require(len(counts)==len(observed) and all(len(pair)==2 and integer(pair[0])==m and m<=obs
                for pair,m in zip(observed,counts)), 'tick history prefix')
        if len(history)<len(counts):
            require(record['status']=='REFUSE' and counts[-1]==obs, 'unscored look')
    if terminal is not None:
        # A continuing trajectory can fail between successive look counts.
        # Its last reciprocal snapshot is still bound to the last full look.
        require(counts and (counts[-1]==obs or progressive and record['status']=='REFUSE')
                and len(history)==len(counts), 'terminal score prefix')
        if not public:
            require(same(terminal,observed[-1][1]),'terminal reciprocal sum mismatch')
    if record['status'] in ('CERTIFIED','STATISTIC'):
        require(terminal is not None and counts[-1]==obs,'terminal sums missing')
    prev = None
    at = 0
    for j,m in enumerate(counts):
        reported = history[j][1] if j<len(history) else None
        ticks = (terminal if m==obs else None) if public else observed[j][1]
        look = dict(count=m, radius_ticks=reported, radius=None if reported is None else str(F(reported,GRID)),
                    positive_numerator=m>penalty, replayed=False, sites=sites, boxes=None,
                    passes=None if reported is None else F(reported,GRID)<=eps,
                    ticks_sha256=None, answers=[], reason='public scalar only')
        if ticks is not None:
            radius,boxes,rows,deficit = _statistics(ticks,prev,m,m-at,widths,sites,penalty,stats)
            if reported is not None:
                require(radius==reported, 'look radius mismatch')
            require(progressive or m==obs or F(radius,GRID)>eps, 'earlier recomputed pass')
            look.update(replayed=True, radius_ticks=radius, radius=str(F(radius,GRID)),
                        passes=F(radius,GRID)<=eps, ticks_sha256=digest(encoded(ticks)),
                        boxes=boxes, answers=rows, max_harmonic_deficit=deficit,
                        reason=None if m>penalty else 'nonpositive confidence numerator')
            if reported is None:
                look.update(reason='unreported radius on refusal')
            prev,at = ticks,m
            if terminal is not None and m==counts[-1]:
                require(radius==integer(record['radius_ticks']) and (progressive or F(radius,GRID)<=eps),
                        'terminal minimax mismatch')
                if published is not None:
                    require(set(published)==set(product(sites,range(4))), 'point inventory')
                    for row in rows:
                        actual = published[row['variable'],row['state']]
                        require(actual['guarantee']=='PAC' and all(type(actual[name]) is str
                                and F(actual[name])==F(row[name]) for name in ('lo','point','hi')),
                                'terminal answer mismatch')
                stats.update(radius_ticks=radius, max_harmonic_deficit=deficit)
        stats['looks'].append(look)


def _partial_mesh(record,tabs,n):
    """Recheck recorded table debits even if no Gram was transported."""
    proof = record['proof']
    match(proof, mode='rowgeom', mesh=8)
    matrix, states, old = rowgap.interaction([4]*n,tabs,[[v] for v in range(n)],'sharp')
    require(int(np.abs(matrix).max())<=GRID,'centered range')
    vertices,adjacent = rowgap.table_neighbors(8)
    due = [0]*n
    baseline = [0]*n
    eligible = improved = 0
    distinct = set()
    edges = [(i,j) for i in range(n) for j in range(i+1,n)]
    for start in range(0,len(edges),24):
        todo = []
        for i,j in edges[start:start+24]:
            tile = matrix[4*i:4*i+4,4*j:4*j+4]
            span = max(int(np.ptp(a-b)) for a,b in rowgap.combinations(tile,2))
            u = math.ceil(F(2048*(span+36),GRID))
            require(u<2048,'non-weak edge')
            distinct.add(u)
            cost = rowgap.charge(u,4,'sharp')
            for v in (i,j):
                due[v] += cost
                baseline[v] += cost
            if u<=1024:
                todo.append((i,j,tile,u,cost))
                eligible += 1
        if todo:
            z = (np.stack([r[2] for r in todo])*16384 + GRID)//(2*GRID)
            d = np.array([r[3] for r in todo],np.int64)
            values = np.minimum(*(rowgap.proof_terms(t,d,8,vertices,adjacent)
                                  for t in (z,z.swapaxes(1,2))))
            for value,(i,j,_,u,cost) in zip(values,todo,strict=True):
                x = F(u,2048)
                root = rowgap.upperroot(F(int(value),16)*(F(GRID,8*8192**2)/(1-x/6))**2)
                excess = x**4*(4+x)/((2+x)*(4-x)*(16*(2-x)-x**2*(2+x)))
                saving = max(0,cost-root-math.ceil(GRID*(x**3/64+excess)))
                improved += int(saving>0)
                due[i] -= saving
                due[j] -= saving
    require(baseline==old and max(due)<GRID and same(due,proof['cost_ticks']), 'cost vector')
    scores = proof['score_ticks']
    require(len(scores)==n and all(integer(v)>=4*c for v,c in zip(scores,due)) and
            integer(proof['max_pad'])>=9*4*n and
            1-F(max(scores),4*GRID)==F(proof['m']) and float(F(proof['m']))==proof['margin'],
            'untransported Gram summary')
    return dict(eligible_edges=eligible, improved_edges=improved, distinct_deltas=len(distinct),
                audit_edge_batches=(len(edges)+23)//24, vertices=len(vertices),
                neighbors=len(adjacent), reported_margin=proof['m'])


def _field(record, expected, parsed, native, published=None, public=False, progressive=False):
    n, _, tabs, B, span, _ = parsed
    k = len(expected['sites'])
    match(record, **expected, method_id=METHOD, problem_fingerprint=expected['problem'])
    require(record['status'] in ('STATISTIC' if progressive else 'CERTIFIED','REFUSE'), 'field status')
    require(ordered(0,record['total_inside_s']), 'field elapsed')
    certified = record['status'] in ('CERTIFIED','STATISTIC')  # proof material required, no publication implied
    if certified:
        require(not record.get('legacy_attempted') and record['B']==B, 'field vs legacy')
    else:
        require(published is None and record.get('refusal_kind') and record.get('reason'),
                'field refusal')
    stats = dict(looks=[], audit_tick_checks=0, audit_endpoint_floors=0, audit_projections=0,
                 audit_mpfr192_logs=0, audit_mpfr192_exp=0, audit_entries_quantized=0,
                 audit_support_entries=0, audit_coeff_near_ties=0, audit_mpfr160_logs=0,
                 gram_checked=False)
    if 'B' in record:
        require(integer(record['B'])==B and span<=16, 'initial mass or dynamic range')
        require(integer(record['point_scale'])==GRID, 'grid scale')
        widths = _coefficients(record,tabs,expected['sites'],n,stats)
    else:
        require(not set(record).intersection(('coefficient_sha256','padding_ticks','history','margin_m')),
                'missing coefficient setup')
    if 'native_build' in record:
        _native(record,native)
        require('margin_m' in record, 'missing native margin')
    if 'margin_m' in record:
        m = F(record['margin_m'])
        require(0<m<=1 and F(record['proof']['m'])==m, 'reported margin')
        eta = 8*m/(1+8*m)
        burn = math.ceil((F(347,1000)*B + expected['burn_exponent'])*n/m)
        require(integer(record['burn'])==burn and F(record['eta'])==eta, 'burn or stride')
        obs = _history(record,eta,certified,progressive)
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
            else:
                # A failed native batch can be partially performed without
                # advancing the Python commit counters. One extra batch at most.
                extra = min(60000,burn-done) if done<burn else min(128,LOOKS[-1]-obs)*8*n
                require(words <= (1 if 2048%n==0 else 64)*(updates+extra), 'word overrun')
                if 'updates' in record:
                    require(updates==integer(record['updates']), 'update count')
        require(same(record['groups'],[[i] for i in range(n)]) and record['gap_method']=='rowgeom',
                'field proof inventory')
        work = record['spectral_work']
        match(work, pairs=n*(n-1)//2, dimension=4*n)
        require(integer(work['eigensolves']) in ((1,24) if 4*n<=320 else (1,))
                and all(ordered(0,work[f],record['total_inside_s'])
                        for f in ('row_build_s','fit_s','check_s')), 'fit inventory')
        if 'gram_b64' in record:
            stats.update(_spectral(record,tabs,n,True), gram_checked=True)
        else:
            require(not certified, 'missing signed Gram')
            stats.update(_partial_mesh(record,tabs,n))
        edges = sum(len(s)==2 for s in tabs)
        stats.update(audit_mpfr160_logs=32*edges, padded_missing_pairs=n*(n-1)//2-edges)
        _looks(record,obs,eta,widths,public,published,stats,progressive)
    else:
        require(not set(record).intersection(('spectral_work','observations','burn_completed',
                'reciprocal_sum_ticks','random_uint64_consumed','updates','gram_b64'))
                and not record.get('history') and not record.get('tick_history'), 'unbound trajectory')
    if not certified:
        return dict(status='REFUSAL', reason=record['reason'], verified=False,
                    missing=[key for key in ('gram_b64','coefficients_b64','reciprocal_sum_ticks')
                             if key not in record], **stats)
    require('native_build' in record and 'margin_m' in record and 'random_uint64_consumed' in record
            and 'coefficients_b64' in record and done==burn, 'field proof inventory')
    b,ell,total = exponents(F(expected['allocated_delta']),k)
    rate = 36*n*n + 16*k*n
    core = 4*n*burn + rate*obs
    require(core==4*n*(updates+n*obs)+16*k*n*obs, 'core identity')
    stats.update(B=B, burn=burn, burn_exponent=b, ell=ell, stride=8*n, eta=str(eta),
                 risk_upper=str(total), gap=str(m/n), observations=obs, updates=updates,
                 words=words, rejected_words=words-updates, refills=(words+8191)//8192,
                 products_per_observation=rate, core_products=core, coordinates=4*k)
    if progressive:
        return dict(status='STATISTIC', verified=True, **stats)
    return dict(status='NOT_PUBLISHED' if published is None else 'VERIFIED',
                verified=published is not None, **stats)


def _increments(now, then):
    return [[[v-(then[i][j][k] if then else 0) for k,v in enumerate(pair)]
             for j,pair in enumerate(site)] for i,site in enumerate(now)]


def _log_score(look):
    """Canonical score from independently inverted rational endpoint rows."""
    if not look['positive_numerator']:
        require(not look['answers'] and look['boxes'] is None, 'invented evidence')
        return None
    points = {}
    lo,hi = [],[]
    for v in look['sites']:
        rows = [r for r in look['answers'] if r['variable']==v]
        x,p,y = [[int(F(row[k])*GRID) for row in rows] for k in ('lo','point','hi')]
        points[str(v)] = p
        lo.append(x)
        hi.append(y)
    return dict(points_ticks=points,radius_ticks=look['radius_ticks'],
                lower_ticks=lo,upper_ticks=hi)


def _batches(field, stats, kind, n, deadline, pending=False):
    """Each completed native batch must be a legal successor on the same stream.

    Every checkpoint is a snapshot between the corresponding advance and
    any further advance. The caller separately verifies the interleaving.
    """
    hid = 1+['L0','L1','L2','L3','R'].index(kind)
    match(field, handle=hid)
    certified = field['status']=='STATISTIC'
    if certified:
        match(field, poisoned=False)
    last = field['opened']
    require(ordered(0,last) and (not certified or last < deadline), 'handle opening')
    if not pending:
        require(ordered(last,field['closed']), 'handle closing')
    burn, obs, words = 0,0,0
    logs = field['looks']
    require(len(logs)==len(stats['looks']), 'look inventory')
    index, previous = 0,None
    for at,steps,m,w in field['batches']:
        require(ordered(last,at,deadline) and at < deadline, 'batch clock')
        prev = burn + obs*8*n
        if burn < field['burn']:
            burn = min(field['burn'],burn+60000)
        else:
            obs += 128
        require(integer(steps)==burn and integer(m)==obs,'batch continuity')
        updates = burn + obs*8*n
        require(updates-prev <= integer(w)-words <= (updates-prev)*(1 if 2048%n==0 else 64),
                'batch words')
        last, words = at,w
        if obs in LOOKS and index < len(logs):
            look = stats['looks'][index]
            ticks = field['tick_history'][index][1]
            item = logs[index]
            match(item, count=obs, handle=hid, words=words, updates=updates,
                  ticks_delta=_increments(ticks,previous), data=_log_score(look))
            require(ordered(last,item['at']), 'look clock')
            last = item['at']
            previous = ticks
            index += 1
    require(index==len(logs) and obs==field.get('observations',0)
            and burn==field.get('burn_completed',0), 'committed batch inventory')
    if not pending:
        require(ordered(last,field['closed']), 'batches after close')
    if not field['poisoned']:
        require(words==field['random_uint64_consumed'], 'terminal word count')
    else:
        require(not certified and field['reason'] in ('field_rounding_or_failed_batch',
                'field_entropy_failure','ambiguous_field_transition','field_denominator_refusal',
                'field_site_rejection_limit','field_observation_limit','field_native_failure'),
                'poisoned handle reuse')
    stats.update(handle=hid,batches=len(field['batches']),resumable=True)


def progressive(model, evidence, sites, result, native, kind, deadline, pending=False):
    """Internal statistics only. No local accuracy threshold or subpublication."""
    parsed = source(model,evidence)
    n,scopes,tabs,B,span,binding = parsed
    spec = _describe(parsed,sites,kind)
    instr = spec['choice']['configuration']['joint_field']
    field = result['mechanism']['joint_field']
    ok = field['status']=='STATISTIC'
    match(result, binding=binding, outcome='INTERNAL' if ok else 'FIELD_REFUSED',
          positive_mass_witness=ok, answers=[])
    stats = _field(field,instr,parsed,native,progressive=True)
    if 'opened' in field:
        _batches(field,stats,kind,n,deadline,pending)
    else:
        require(not ok and not stats['looks'], 'missing progressive handle')
    return dict(status=stats['status'], valid=True, verified=ok, complete=False,
                kind=kind,n=n,B=B,field=ok,field_stats=stats, exact=None,grade='NONE',
                producer=METHOD if ok else None,route='internal',reason=stats.get('reason'),
                published=0,requested=4*len(sites),problem=spec['problem']['fingerprint'],
                radius=None if not ok else str(F(stats['radius_ticks'],GRID)),plan=None,
                publication_via={},max_range=str(span),source_factors=len(scopes),
                source_entries=instr['source_entries'], **binding)
