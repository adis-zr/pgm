"""Strict evidence for a late parent observation of already-closed owned work.

This protocol authenticates one trusted worker/supervisor invocation, not an
arbitrary executable. Missing evidence never relaxes a deadline. Ordinary
on-time legacy attempts do not depend on this optional reconciliation path.
"""
from ..planning.problem import QueryProblem
from ..validation.publication import AdapterRefused, accepted_row, normalize_result
from .envelope import finite_time


SCHEMA = 'pgm.worker-commit/1'


class CompletionRefused(ValueError):
    pass


def _require(condition, reason):
    if not condition:
        raise CompletionRefused(reason)


def clean_observation_cleanup(record):
    return (isinstance(record, dict) and record.get('supervisor_alive_at_entry') is False
            and record.get('receipt_established') is True
            and record.get('unresolved') == [] and record.get('killed') == []
            and record.get('identity_refused') == [])


def validate_completion(staged, *, expected, records, process_pid, process_create_time,
                        attempt_start, work_deadline, cleanup, problem, checkpoint=False):
    """Validate the launch chain, worker stamp and requested rows before A.

    The caller samples its unchanged A after this work and final cleanup.
    Returned data is the original checked packet, preserving full-worker
    validation/projection diagnostics rather than rewriting their scope.
    """
    _require(isinstance(problem, QueryProblem), 'missing parent-owned query problem')
    _require(clean_observation_cleanup(cleanup), 'parent cleanup was not a natural closed observation')
    _require(isinstance(staged, dict), 'worker payload is not an object')
    stamp = staged.get('worker_commit')
    _require(isinstance(stamp, dict) and stamp.get('schema') == SCHEMA, 'missing authoritative worker commit')
    _require(isinstance(records, list) and all(isinstance(r, dict) for r in records), 'malformed ownership ledger')
    starts = [r for r in records if r.get('kind') == 'START']
    spawned = [r for r in records if r.get('kind') == 'SPAWNED']
    receipts = [r for r in records if r.get('kind') == 'RECEIPT']
    _require(len(starts) == len(spawned) == len(receipts) == 1, 'ownership chain is missing or ambiguous')
    start, spawn, receipt = starts[0], spawned[0], receipts[0]
    _require(records.index(start) < records.index(spawn) < records.index(receipt), 'ownership records are out of order')
    nonce = expected.get('attempt_nonce')
    _require(type(nonce) is str and len(nonce) == 32 and all(c in '0123456789abcdef' for c in nonce), 'invalid launch nonce')
    _require(all(r.get('attempt_nonce') == nonce for r in (start, spawn, receipt, stamp)), 'attempt nonce mismatch')
    jid = start.get('jid')
    _require(type(jid) is str and bool(jid) and spawn.get('jid') == receipt.get('jid') == jid, 'ownership job identity mismatch')
    _require(start.get('scope') == receipt.get('scope') == 'public-api'
             and start.get('job') == spawn.get('job') == receipt.get('job') == expected['job'], 'ownership scope/job mismatch')
    _require(start.get('mem_cap_gib') == receipt.get('mem_cap_gib') == expected['memory_mib']/1024,
             'supervisor memory contract mismatch')
    _require(start.get('cmd') == expected['worker_command'], 'spawn command differs from launch')
    _require(type(process_pid) is int and process_pid > 0 and finite_time(process_create_time), 'supervisor incarnation unknown')
    _require(all(r.get('supervisor_pid') == process_pid
                 and type(r.get('supervisor_pid')) is int
                 and finite_time(r.get('supervisor_create_time'))
                 and r.get('supervisor_create_time') == process_create_time
                 for r in (start, spawn, receipt)), 'supervisor incarnation mismatch')
    pid, born = spawn.get('pid'), spawn.get('leader_create_time')
    _require(type(pid) is int and pid > 0 and finite_time(born), 'worker incarnation unknown')
    _require(spawn.get('pgid') == pid and receipt.get('pid') == receipt.get('pgid') == pid
             and receipt.get('leader_create_time') == born
             and finite_time(receipt.get('leader_create_time'))
             and type(stamp.get('worker_pid')) is int and stamp.get('worker_pid') == pid
             and finite_time(stamp.get('worker_create_time')) and stamp.get('worker_create_time') == born,
             'worker incarnation or owned group mismatch')
    _require(start.get('parent_jid') == spawn.get('parent_jid') == receipt.get('parent_jid')
             and type(start.get('owner_dir')) is str and bool(start['owner_dir'])
             and start.get('owner_dir') == receipt.get('owner_dir'), 'ownership ancestry mismatch')
    _require(all(finite_time(t) for t in (start.get('deadline_monotonic'), receipt.get('deadline_monotonic'),
                                        stamp.get('worker_return_monotonic'), staged.get('deadline_monotonic'))),
             'nonfinite or boolean worker-return timestamp')
    _require(start.get('deadline_monotonic') == receipt.get('deadline_monotonic') == work_deadline
             and stamp.get('worker_return_monotonic') == work_deadline, 'frozen worker return bound mismatch')
    if checkpoint:
        # A killed worker may have made an earlier checked publication. Only a
        # deadline stop or ordinary completion is eligible, never a memory kill,
        # external signal, backend error or unresolved cleanup.
        _require(receipt.get('outcome') == receipt.get('outcome_before_cleanup')
                 and receipt.get('outcome') in {'TIMEOUT_KILL', 'COMPLETED'},
                 'checkpoint requires a deadline stop or ordinary completion')
        _require(receipt.get('group_empty_at_receipt') is True
                 and receipt.get('cleanup_unresolved') is False
                 and receipt.get('nested_groups_live_at_receipt') == 0
                 and receipt.get('mem_overshoot_bytes') == 0
                 and receipt.get('error') is None and receipt.get('written_by_parent') is None,
                 'checkpoint ownership or resource closure failed')
        if receipt['outcome']=='COMPLETED':
            _require(receipt.get('natural_completion') is True and receipt.get('returncode')==0
                     and receipt.get('signals_sent')==0 and receipt.get('pending_signal') is None
                     and receipt.get('nested_groups_killed')==0
                     and receipt.get('nested_receipts_written_by_parent')==0
                     and receipt.get('descendants_after_leader_exit')==0,
                     'checkpoint completion was not natural')
        times=(attempt_start,start.get('start_monotonic'),stamp.get('worker_started_monotonic'),
               stamp.get('publication_monotonic'),work_deadline)
        _require(all(finite_time(t) for t in times) and all(a<=b for a,b in zip(times,times[1:])),
                 'checkpoint was not committed inside the original worker envelope')
    else:
        _require(receipt.get('outcome') == receipt.get('outcome_before_cleanup') == 'COMPLETED'
                 and type(receipt.get('returncode')) is int and receipt['returncode'] == 0
                 and receipt.get('natural_completion') is True, 'supervisor did not attest natural completion')
        _require(receipt.get('group_empty_at_receipt') is True
                 and receipt.get('cleanup_unresolved') is False
                 and receipt.get('nested_groups_live_at_receipt') == 0
                 and receipt.get('nested_groups_killed') == 0
                 and receipt.get('nested_receipts_written_by_parent') == 0
                 and receipt.get('descendants_after_leader_exit') == 0
                 and receipt.get('signals_sent') == 0 and receipt.get('pending_signal') is None
                 and receipt.get('mem_overshoot_bytes') == 0
                 and receipt.get('error') is None and receipt.get('written_by_parent') is None,
                 'completion involved kill, signal, memory, survivor or unresolved work')
        _require(all(type(receipt.get(k)) is int for k in ('nested_groups_live_at_receipt', 'nested_groups_killed',
                     'nested_receipts_written_by_parent', 'descendants_after_leader_exit', 'signals_sent', 'mem_overshoot_bytes')),
                 'malformed completion counters')
        times = (attempt_start, start.get('start_monotonic'), stamp.get('worker_started_monotonic'),
                 stamp.get('publication_monotonic'), receipt.get('owned_work_closed_monotonic'), work_deadline)
        _require(all(finite_time(t) for t in times) and all(a <= b for a, b in zip(times, times[1:])),
                 'publication or owned-work closure was not inside the original worker envelope')
    _require(spawn.get('start_monotonic') == receipt.get('start_monotonic') == start['start_monotonic'],
             'supervisor start timestamp mismatch')
    _require(staged.get('hard_deadline_respected') is True, 'worker selected late-suppressed output')
    _require(staged.get('binding') == stamp.get('binding') == expected['binding'] == dict(problem.binding), 'source binding mismatch')
    _require(isinstance(staged.get('query_problem'), dict), 'missing worker query descriptor')
    _require((staged.get('query_problem') or {}).get('fingerprint') == stamp.get('query_problem')
             == expected['query_problem'] == problem.fingerprint, 'query problem mismatch')
    for key in ('backend', 'policy', 'mode', 'epsilon', 'delta', 'seed', 'memory_mib'):
        _require(type(stamp.get(key)) is type(expected[key]) and stamp[key] == expected[key], 'worker contract mismatch: '+key)
        _require(type(staged.get(key)) is type(expected[key]) and staged[key] == expected[key], 'payload contract mismatch: '+key)
    _require(stamp.get('request_delta') == expected['request_delta']
             and stamp.get('structural_route') == expected['structural_route']
             and stamp.get('compute_deadline_monotonic') == expected['compute_deadline_monotonic'], 'attempt contract mismatch')
    _require(staged.get('deadline_monotonic') == work_deadline
             and staged.get('compute_deadline_monotonic') == expected['compute_deadline_monotonic'], 'payload envelope mismatch')
    if expected['compute_deadline_monotonic'] is not None:
        _require(finite_time(stamp.get('compute_deadline_monotonic'))
                 and finite_time(staged.get('compute_deadline_monotonic')), 'malformed compute timestamp')
    evidence = dict(problem.evidence)
    emitted = tuple((v, a) for v, a in problem.requested_coordinates if v not in evidence)
    rows = staged.get('answers')
    _require(isinstance(rows, list) and all(isinstance(r, dict) for r in rows), 'malformed worker answer rows')
    _require(all(type(r.get('variable', r.get('var'))) is int and type(r.get('state')) is int
                 and ('var' not in r or r['var'] == r.get('variable', r['var'])) for r in rows),
             'malformed original coordinate identity')
    _require(type(staged.get('K')) is int and type(staged.get('published')) is int,
             'malformed publication counters')
    _require(staged.get('positive_mass_witness') is None or type(staged.get('positive_mass_witness')) is bool,
             'malformed positive-mass witness')
    _require([(r.get('variable', r.get('var')), r.get('state')) for r in rows] == list(emitted), 'emitted inventory differs from parent demand')
    variables = sorted({v for v, _ in emitted})
    full_states = tuple((v, a) for v in variables for a in range(problem.cards[v]))
    try:
        checked = normalize_result(staged, full_states, expected['binding'], problem.epsilon,
                                   publication_inventory=emitted)
        for row in rows:
            if row.get('guarantee') != 'NOT_PUBLISHED':
                _require(accepted_row(row, problem.mode, problem.epsilon) is not None, 'row violates requested guarantee mode')
    except (AdapterRefused, TypeError, ValueError, AttributeError, ZeroDivisionError, OverflowError) as error:
        raise CompletionRefused('parent certificate validation refused: '+str(error)) from error
    for key in ('answers', 'K', 'published', 'outcome', 'guarantee', 'positive_mass_witness'):
        _require(checked.get(key) == staged.get(key), 'worker normalized record differs at '+key)
    return staged
