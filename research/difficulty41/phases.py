"""Offline FM41 audit. Read original receipts only. All elapsed fields are seconds.

OWNED_KEYS sum to owned_s. API_KEYS split api_s within that partition. No
forecast, construction subclock, worker CPU, or attempt total is additive
to either partition. Unknown times stay in the narrowest enclosing residual.
A null audit flag means no applicable evidence. File packets are rebuilt from
the returned instruction and compared to its SHA-256, never labelled inline.
"""
from pathlib import Path
import hashlib
import json
import math

OWNED_KEYS = ('bind_s', 'start_s', 'api_s', 'copy_s', 'write_s', 'exit_reap_s',
              'check_s', 'hash_terminal_s')
API_KEYS = ('api_shell_s', 'inspect_s', 'problem_s', 'plan_s',
            'startup_supervise_cleanup_s', 'worker_parse_s', 'adapter_host_s',
            'kernel_s', 'adapter_unsplit_s', 'transport_checkpoint_normalization_s',
            'controller_publication_s', 'controller_other_s')
CALIBRATION = 'e1d7c2c9dd975e3e59a4a76927885697e751bc7aa7b25dbccdca0af6002bc087'


def _read(p):
    return json.loads(p.read_text()) if p.is_file() else {}


def _lines(p):
    return [json.loads(s) for s in p.read_text().splitlines() if s.strip()] if p.is_file() else []


def _encode(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _digest(x):
    return hashlib.sha256(_encode(x).encode()).hexdigest()


def _close(a, b):
    return math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-7)


def _conjunction(xs):
    observed = [x for x in xs if x is not None]
    return all(observed) if observed else None


def _packet(j, folder, terminal, problem, index, attempt, registered):
    """Audit one dispatched attempt without inferring a launch from an instruction."""
    a = attempt
    nonce = a.get('attempt_nonce')
    fp = a.get('execution_plan_fingerprint')
    commit = a.get('worker_commit') or {}
    receipt = a.get('supervisor_receipt') or {}
    published = bool(a.get('published') and a.get('accepted'))
    checkpoint = (a.get('checkpoint_recovery') or {}).get('validated') is True
    result = dict(index=index, fingerprint=fp, mode='no worker receipt',
                  packet_ok=None, consumption_ok=None, pid=None, registration_ok=None)
    journal = folder / 'registrations' / ('api-' + str(nonce) + '.jsonl')
    records = _lines(journal)
    starts = [x for x in records if x.get('kind') == 'START']
    if not starts:
        if published or commit:
            result.update(packet_ok=False, consumption_ok=False, registration_ok=False)
        return result
    start = starts[0]
    cmd = start.get('cmd') or []
    def arg(k):
        return cmd[cmd.index(k) + 1] if k in cmd and cmd.index(k) + 1 < len(cmd) else None
    fields = ('backend', 'reason', 'allowance_fraction', 'structural_route',
              'configuration', 'planning_evidence')
    instruction = {k: a[k] for k in fields if k in a}
    expected = dict(schema='pgm.execution-plan/1', problem=problem, policy='automatic',
                    instruction=instruction)
    body = _encode(expected)
    reconstructed = _digest(expected)
    checks = [len(starts) == 1, bool(problem), reconstructed == fp,
              arg('--attempt-nonce') == nonce, arg('--expected-problem') == problem,
              arg('--policy') == 'automatic', arg('--backend') == a.get('backend'),
              arg('--structural-route') == a.get('structural_route'),
              arg('--epsilon') == j.get('epsilon'), arg('--delta') == '0',
              arg('--request-delta') == '0', arg('--memory-mib') == str(j.get('memory_mib')),
              arg('--mode') == j.get('mode'), arg('--seed') == str(j.get('seed')),
              bool(arg('--queries-file')), Path(arg('--input') or '').name == Path(j['model']).name]
    try:
        checks.append(json.loads(arg('--expected-binding') or 'null') == j['binding'])
        if arg('--execution-plan') is not None:
            result['mode'] = 'inline'
            packet = json.loads(arg('--execution-plan'))
            checks += [packet.get('fingerprint') == fp, packet.get('body') == body,
                       '--execution-plan-file' not in cmd]
        elif arg('--execution-plan-file'):
            result['mode'] = 'file, reconstructed digest'
            checks.append(len(_encode(dict(body=body, fingerprint=fp)).encode()) > 32768)
        else:
            checks.append(False)
    except (TypeError, ValueError, AttributeError):
        checks.append(False)
    result['packet_ok'] = all(checks)
    reg = registered.get(start.get('jid')) or {}
    result['pid'] = reg.get('pid')
    if reg or receipt or commit or published:
        result['registration_ok'] = bool(reg and receipt and
            reg.get('parent_jid') == j['id'] and reg.get('jid') == receipt.get('jid') and
            reg.get('pgid') == receipt.get('pgid') and reg.get('pgid') in terminal.get('groups', []) and
            receipt.get('group_empty_at_receipt') and not receipt.get('cleanup_unresolved') and
            not receipt.get('nested_groups_live_at_receipt') and
            not (a.get('cleanup_final') or {}).get('unresolved'))
    if receipt and reg:
        spawned = [x for x in records if x.get('kind') == 'SPAWNED']
        receipts = [x for x in records if x.get('kind') == 'RECEIPT']
        result['registration_ok'] = bool(result['registration_ok'] and len(spawned) == len(receipts) == 1
            and receipts[0] == receipt and spawned[0].get('pid') == receipt.get('pid') == reg.get('pid')
            and spawned[0].get('leader_create_time') == receipt.get('leader_create_time') == reg.get('leader_create_time')
            and all(x.get('attempt_nonce') == nonce and x.get('parent_jid') == j['id']
                    and x.get('jid') == reg.get('jid') for x in (start, spawned[0], receipt)))
    if published or a.get('worker_problem') or (commit and not a.get('query_problem_not_constructed')):
        result['consumption_ok'] = bool(result['packet_ok'] and result['registration_ok']
            and problem == a.get('expected_problem') == a.get('worker_problem') == commit.get('query_problem')
            and nonce == commit.get('attempt_nonce') and reg.get('pid') == commit.get('worker_pid')
            and commit.get('binding') == j['binding'] and commit.get('backend') == a.get('backend')
            and commit.get('structural_route') == a.get('structural_route')
            and commit.get('policy') == 'automatic' and commit.get('delta') == '0'
            and all(commit.get(k) == j[k] for k in ('mode', 'epsilon', 'seed', 'memory_mib'))
            and commit.get('request_delta') == '0'
            and commit.get('worker_return_monotonic') == a.get('work_deadline_s')
            and commit.get('compute_deadline_monotonic') == a.get('compute_deadline_s')
            and (not published or receipt.get('natural_completion') or
                 (checkpoint and receipt.get('outcome') == 'TIMEOUT_KILL'))
            and (not published or commit.get('publication_monotonic', math.inf) <= a['work_deadline_s']))
    return result


def _price_equations(route, quote, entries, variables, coordinates):
    # Static arithmetic audit of recorded quotes against pinned pairwise_rates.py.
    # Never generate a quote for an unpriced method or invoke production selection.
    if route == 'stream':
        host = .027622172157816118 + 4.266411565891804e-06*entries + .0001715805152094441*variables
        unit = 1.5698612172219274e-09
    else:
        host = .01892996320388689 + .00013240122163179783*variables
        unit = 1.690664431351351e-07
    expected = dict(startup_plan_cleanup=.16095600662538342, worker_parse=4.510738881299094e-06*entries,
        transport_check_output=.000942941625184672 + 4.539429686319221e-05*coordinates,
        preparation_enclosure=host, global_kernel=unit*quote['global_units'],
        recovery_kernel=unit*quote['recovery_units'])
    observed = quote['phases_seconds']
    return expected.keys() == observed.keys() and all(
        math.isclose(observed[k], v, rel_tol=1e-12, abs_tol=1e-14) for k, v in expected.items())


def _choice(j, folder, d, output, attempts):
    planning = d.get('planning') or {}
    mc = planning.get('method_choice') or {}
    first = mc.get('selected')
    output.update(comparison=mc.get('status', 'OUTSIDE'), choice=first, choice_id=mc.get('id'),
                  choice_ok=None, choice_refusal=mc.get('reason'),
                  optional_cost_s=mc.get('construction_s'), paid_controller_s=mc.get('paid_controller_s'),
                  api_shell_estimate_s=mc.get('api_shell_estimate_s'),
                  stream_forecast_s=None, contraction_forecast_s=None,
                  forecast_api_s=None, forecast_error_s=None)
    if mc.get('status') != 'PRICED':
        return
    qs = mc.get('quotes') or {}
    native = planning.get('native_forecast') or {}
    dispatch = d.get('dispatch') or []
    expected_digest = _digest(dict(selected=first, order=native.get('order'),
                                   mask=native.get('query_variables'), quotes=qs))
    checks = [expected_digest == mc.get('id'), set(qs) == {'stream', 'support'},
              len(dispatch) >= 2, bool(native.get('order'))]
    if not all(checks):
        output['choice_ok'] = False
        return
    cheapest = min(('stream', 'support'), key=lambda k: qs[k]['remaining_seconds'])
    output['ordinary_price_winner'] = cheapest
    checks.append(first == (j.get('force') or cheapest))
    if j.get('force'):
        trace = _read(folder / 'diagnostic.json')
        checks += [trace.get('automatic_winner') == cheapest, trace.get('quotes') == qs,
                   trace.get('force') == first]
    checks.append([x.get('structural_route') for x in dispatch[:2]] ==
                  [first, 'support' if first == 'stream' else 'stream'])
    for route, label in [('stream', 'stream'), ('support', 'contraction')]:
        quote = qs[route]
        total = mc['total_api_s'][route]
        phases = quote['phases_seconds']
        checks += [quote.get('calibration') == CALIBRATION, quote.get('fixed_overhead_included'),
                   _close(sum(phases.values()), quote['remaining_seconds']),
                   _close(total, mc['paid_controller_s'] + mc['api_shell_estimate_s'] + quote['remaining_seconds'])]
        output.update({label + '_forecast_s': total, label + '_remaining_s': quote['remaining_seconds'],
                       label + '_global_units': quote['global_units'],
                       label + '_recovery_units': quote['recovery_units'],
                       label + '_unit_kind': quote['unit_kind'], label + '_estimate_bytes': quote['memory_bytes']})
        output.update({label + '_forecast_' + k + '_s': v for k, v in phases.items()})
    output['price_equations_ok'] = bool(
        mc['source_entries'] == planning['source_entries'] and mc['coordinates'] == j['requested']
        and mc['api_shell_estimate_s'] == .06265022475008662
        and all(_price_equations(k, q, mc['source_entries'], mc['requested_variables'], mc['coordinates'])
                for k, q in qs.items()))
    for x in dispatch[:2]:
        ev = x.get('planning_evidence') or {}
        quoted = qs.get(x.get('structural_route')) or {}
        checks += [x.get('backend') == 'structural', ev.get('prospective_delta') == '0',
                   all((ev.get('forecasts') or {}).get(k) == v for k, v in quoted.items())]
    for a in attempts:
        if a.get('backend') != 'structural':
            continue
        cfg = a.get('configuration') or {}
        route = a.get('structural_route')
        checks += [cfg.get('choice_id') == mc.get('id'), cfg.get('complete_cost') == qs.get(route)]
        if route == 'support':
            checks.append((cfg.get('native_exact') or {}).get('identity') == native)
    output['choice_ok'] = all(checks)
    output['forecast_api_s'] = mc['total_api_s'].get(first)
    # A fallback or failed call does not measure the originally quoted complete route.
    if (len(attempts) == 1 and attempts[0].get('structural_route') == first
            and d.get('outcome') == 'COMPLETE' and attempts[0].get('accepted') and first in qs):
        output['forecast_error_s'] = output['forecast_api_s'] - output['api_s']


def phases(j, folder, cl):
    """Return one flat row for a completed API measurement, including typed refusals."""
    folder = Path(folder)
    r = _read(folder / 'terminal.json')
    p = _read(folder / 'probe.json')
    d = _read(folder / 'result.json')
    w = _read(folder / 'work.json') or []
    ch = _read(folder / 'validation.json')
    owned = cl['through_terminal_s']
    outer = dict(bind_s=r['launch_at'] - r['start'], start_s=p['api_start'] - r['launch_at'],
                 api_s=p['api_call_s'], copy_s=p['copy_s'], write_s=p['serialization_s'],
                 exit_reap_s=r['cleanup_end'] - p['output_written'],
                 check_s=r['check_end'] - r['cleanup_end'], hash_terminal_s=cl['at'] - r['check_end'])
    result = dict(owned_s=owned, **outer, owned_partition_ok=(
        _close(sum(outer.values()), owned) and min(outer.values()) >= -1e-7
        and _close(p['api_return'] - p['api_start'], p['api_call_s'])))
    if not d:
        return result
    attempts = d.get('attempts') or []
    dispatch = d.get('dispatch') or []
    attempted = [x for x in dispatch if x.get('attempted')]
    plan = d.get('execution_plan') or {}
    problem = (d.get('query_problem') or {}).get('fingerprint')
    registered = {x['jid']: x for x in _lines(folder / 'registrations/groups.jsonl') if 'jid' in x}
    packets = [_packet(j, folder, r, problem, i, a, registered) for i, a in enumerate(attempts)]
    result.update(problem_fingerprint=problem, plan_fingerprint=plan.get('fingerprint'),
                  packet_audits=packets,
                  attempt_fingerprints='|'.join(x['fingerprint'] or '' for x in packets),
                  worker_pids='|'.join(str(x['pid'] or '') for x in packets),
                  packet_modes='|'.join(x['mode'] for x in packets),
                  packet_count=sum(x['packet_ok'] is not None for x in packets),
                  packet_ok=_conjunction(x['packet_ok'] for x in packets),
                  consumption_ok=_conjunction(x['consumption_ok'] for x in packets),
                  registration_ok=_conjunction(x['registration_ok'] for x in packets),
                  dispatch_ok=None)
    if plan or attempts:
        result['dispatch_ok'] = bool(problem and plan.get('problem') == problem
            and plan.get('attempts') == len(dispatch) and len(attempted) == len(attempts)
            and ch.get('problem', problem) == problem
            and all((x.get('planning_evidence') or {}).get('problem_fingerprint') == problem for x in dispatch)
            and all(all(x.get(k) == a.get(k) for k in ('backend', 'structural_route', 'planning_evidence'))
                    for x, a in zip(attempted, attempts)))
    ticks = d.get('phase_timings') or {}
    parse = host = unsplit = kernel = transport = 0.0
    split = unsplit_count = 0
    for i, a in enumerate(attempts):
        t = a.get('worker_timings') or {}
        parse += t.get('source_parse_s', 0)
        transport += sum(v for k, v in t.items() if k not in ('source_parse_s', 'adapter_s'))
        if 'adapter_s' not in t:
            continue
        work = w[i] if i < len(w) else {}
        value = work.get('kernel_s', work.get('prefix_kernel_s'))
        if value is None:
            unsplit += t['adapter_s']
            unsplit_count += 1
        else:
            split += 1
            kernel += value
            host += t['adapter_s'] - value
    inner = dict(api_shell_s=p['api_call_s'] - d['wall_s'], inspect_s=ticks.get('inspection_s', 0),
                 problem_s=ticks.get('query_problem_s', 0), plan_s=ticks.get('planning_s', 0),
                 startup_supervise_cleanup_s=ticks.get('attempts_s', 0) - parse - host - kernel - unsplit - transport,
                 worker_parse_s=parse, adapter_host_s=host if split else None, kernel_s=kernel if split else None,
                 adapter_unsplit_s=unsplit if unsplit_count else None, transport_checkpoint_normalization_s=transport,
                 controller_publication_s=ticks.get('publication_s', 0), controller_other_s=d['wall_s'] - sum(ticks.values()))
    observed = [v for v in inner.values() if v is not None]
    result.update(**inner, api_partition_ok=_close(sum(observed), p['api_call_s']) and min(observed) >= -1e-7,
                  timed_workers=sum(bool(a.get('worker_timings')) for a in attempts),
                  unsplit_adapters=unsplit_count, split_adapters=split)
    _choice(j, folder, d, result, attempts)
    return result
