"""Cold UAI comparison arms for FM44. Run one per process under the outer owner.

auto      accepted pgm.infer
support   same call, admitted native contraction ranked first for the priced pair
stream    same call, admitted stream ranked first for the priced pair
response  accepted DGP10 backend in isolation, full PAC allocation, normal checks
"""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '1'


def demand(path, variables):
    """Request metadata for independent checking and explicit query assembly."""
    model = path.read_bytes()
    ep = Path(str(path) + '.evid')
    evidence = ep.read_bytes() if ep.exists() else b'0'
    binding = dict(model_sha256=sha256(model).hexdigest(), evidence_sha256=sha256(evidence).hexdigest())
    n = int(model.split(None, 2)[1])
    cards = list(map(int, model.split(None, 2+n)[2:2+n]))
    ev = set(map(int, evidence.split()[1::2]))
    selected = [i for i in range(n) if i not in ev] if variables == 'all' else variables
    if len(set(selected)) != len(selected) or not selected or any(v in ev or not 0 <= v < n for v in selected):
        raise ValueError("specify distinct unobserved variables")
    queries = tuple((v, i) for v in selected for i in range(cards[v]))
    return binding, queries


class Unavailable(Exception):
    pass


def rank_first(route, trace):
    """FM41 diagnostic. Keep price and admission checks, record retained fallbacks."""
    from pgm.planning import pairwise
    from pgm.policies import automatic
    winner, candidates = pairwise.winner, automatic.candidates

    def rank(prices):
        trace.update(ordinary_winner=winner(prices))
        return route

    def guard(meta, request, remaining, **kwargs):
        choices = candidates(meta, request, remaining, **kwargs)
        first = choices[0] if choices else {}
        native = (first.get('configuration') or {}).get('native_exact') or {}
        trace.update(method_choice=meta.get('method_choice'), first=first.get('structural_route'),
                     first_backend=first.get('backend'), first_reason=first.get('reason'))
        if (trace['first'] != route or trace['first_backend'] != 'structural'
                or (route == 'support' and (not native.get('identity') or native.get('support_scout')
                    or native['identity'] != meta.get('native_forecast')))):
            raise Unavailable
        return choices

    pairwise.winner, automatic.candidates = rank, guard


def subset(record, keys):
    return {k: record[k] for k in keys.split() if k in record}


def attempt_summary(a):
    row = subset(a, 'backend structural_route outcome reason accepted wall_s published '
                    'worker_wall_s max_published_radius peak_tree_rss_bytes error worker_timings '
                    'hard_deadline_respected returncode last_worker_phase')
    mechanism = a.get('mechanism') or {}
    row['mechanism'] = subset(mechanism, 'route structural_route reason refusal transitions sampling_stop')
    if a.get('backend') == 'response':
        row['mechanism']['observer'] = subset(mechanism.get('response') or {},
                                               'radius n_certified executed unavailable')
    if a.get('backend') == 'structural':
        stats = mechanism.get('stats') or {}
        row['mechanism']['selected'] = (stats.get('native_exact') or {}).get('selected')
        row['mechanism']['components'] = [subset(c.get('stats') or {}, 'kernel_s total_s counters '
                                          'configurations kernel_reason kernel_status')
                                          for c in stats.get('components', ())]
    return row


def response(req, binding, queries, deadline):
    """Dedicated full-delta backend with the production binding and row checks."""
    from pgm.backends import response as backend
    from pgm.backends.base import AdapterContext
    from pgm.model.uai import load_bound
    from pgm.validation.publication import normalize_result
    cap = req.memory_mib << 20
    bound = load_bound(req.model, expected_binding=binding, memory_bytes=cap)
    context = AdapterContext(deadline=deadline, epsilon=req.epsilon, delta=req.delta,
                             seed=req.seed, memory_bytes=cap, mode=req.mode, policy='automatic',
                             queries=req.queries, request_delta=req.delta)
    raw = backend.run(bound, context)
    result = normalize_result(raw, bound.inventory, binding, req.epsilon, publication_inventory=queries)
    mech = result['mechanism']
    stats = subset(mech, 'refusal note transitions sampling_stop native_build checkpoints_completed '
                         'chain certificate constructor_live_ledger_identity query_scope')
    stats['observer'] = subset(mech.get('response') or {}, 'eta_float n_q Q n_certified local_counts '
                               'radius executed unavailable variables_with_response variables_raw_only risks conflicts')
    stats['spectral'] = subset(mech.get('witness') or {}, 'width gap_g eligible refusal seconds')
    stats.update(phases_s=raw.get('phases_s'), unprojected_outcome=raw.get('outcome'),
                 projection=result.get('publication_projection'), Z_enclosure=raw.get('Z_enclosure'))
    result.update(backend='response', diagnostics=stats)
    return result


def public(req, trace):
    import pgm
    result = pgm.infer(request=req)
    data = result.data
    # Keep route and work diagnostics compact. The API owns worker cleanup.
    diag = subset(data, 'error phase_timings last_attempted_backend risk_allocations publication_sources')
    diag['method_choice'] = data.get('planning', {}).get('method_choice')
    diag['attempts'] = [attempt_summary(a) for a in data['attempts']]
    diag.update(trace)
    return dict(data, diagnostics=diag)


def summarize(args, result, binding, queries, api_s):
    if result.get('binding') and result['binding'] != binding:
        raise RuntimeError('source binding mismatch')
    requested = set(queries)
    radii, answers, extra = {}, [], []
    for row in result.get('answers', []):
        if row['guarantee'] == 'NOT_PUBLISHED':
            continue
        key = row['variable'], row['state']
        assert key in requested and key not in radii and result['binding'] == binding
        lo, hi, point = map(F, (row['lo'], row['hi'], row['point']))
        assert 0 <= lo <= point <= hi <= 1
        assert row['guarantee'] in ('EXACT', 'DETERMINISTIC', 'PAC')
        assert row['guarantee'] != 'PAC' or args.delta > 0
        radii[key] = max(point-lo, hi-point)
        assert radii[key] <= args.epsilon
        answers.append(subset(row, 'variable state lo hi point guarantee'))
    assert len(answers) == result.get('published', 0)
    for row in result.get('enclosures', []):
        key = row['var'], row['state']
        if key not in requested:
            continue
        assert key not in radii
        lo, hi = F(row['lo']), F(row['hi'])
        assert 0 <= lo <= hi <= 1
        radii[key] = (hi-lo)/2  # unpublished midpoint diagnostic only
        extra.append(dict(variable=key[0], state=key[1], lo=row['lo'], hi=row['hi']))
    witness = result.get('positive_mass_witness') is True
    assert not (answers or extra) or witness
    peak = max(resource.getrusage(w).ru_maxrss for w in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN))
    if sys.platform == 'darwin':
        peak //= 1024
    complete = bool(result['outcome'] == 'COMPLETE' and witness and len(answers) == len(queries)
                    and api_s <= args.budget and peak <= args.memory_mib*1024)
    return dict(model=str(args.model), arm=args.arm, variables=args.variables, binding=binding,
                epsilon=str(args.epsilon), delta=str(args.delta), seed=args.seed, budget_s=args.budget,
                memory_mib=args.memory_mib, api_s=api_s, peak_rss_kib=peak, outcome=result['outcome'],
                complete=complete, published=len(answers), K=len(queries), positive_mass_witness=witness,
                guarantee=result.get('guarantee', 'NONE'), backend=result.get('backend'),
                worst_radius=float(max(radii.values())) if set(radii) == requested else None,
                answers=answers, enclosures=extra, diagnostics=result['diagnostics'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('model', type=Path)
    p.add_argument('--arm', choices=('auto', 'response', 'support', 'stream'), default='auto')
    p.add_argument('--variables', '--query', default='all')
    p.add_argument('--budget', '--seconds', type=float, default=4.)
    p.add_argument('--memory-mib', '--mib', type=int, default=3072)
    p.add_argument('--seed', type=int, default=4001)
    p.add_argument('--epsilon', type=F, default='1/200')
    p.add_argument('--delta', type=F, default='0')
    p.add_argument('--output', type=Path)
    args = p.parse_args()
    if args.arm == 'response' and not args.delta:
        p.error('response requires positive delta')
    if args.arm in ('support', 'stream') and args.delta:
        p.error('force pairwise rank on deterministic requests only')
    args.variables = 'all' if args.variables.lower() == 'all' else list(map(int, args.variables.split(',')))
    binding, queries = demand(args.model, args.variables)
    import pgm
    from pgm.validation.publication import AdapterRefused
    from pgm.model.uai import SourceRefused
    from pgm.planning import PlanningRefused
    req = pgm.InferenceRequest(args.model, args.budget, args.memory_mib, args.epsilon, args.delta,
                               args.seed, 'auto', None if args.variables == 'all' else queries)
    trace = {}
    start = monotonic()
    try:
        if args.arm == 'response':
            result = response(req, binding, queries, start + args.budget)
        else:
            if args.arm != 'auto':
                rank_first(args.arm, trace)
            result = public(req, trace)
    except Unavailable:
        result = dict(outcome='UNAVAILABLE', diagnostics=trace)
    except (AdapterRefused, PlanningRefused, SourceRefused) as exc:
        result = dict(outcome=exc.kind, diagnostics=dict(reason=exc.reason))
    row = summarize(args, result, binding, queries, monotonic()-start)
    body = json.dumps(row, separators=(',', ':'), allow_nan=False)
    if args.output:
        args.output.write_text(body + '\n')
    else:
        print(body)


if __name__ == '__main__':
    main()
