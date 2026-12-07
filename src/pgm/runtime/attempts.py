"""One supervised backend attempt: owned process group, process-tree memory, absolute deadline, terminal receipt.

Moved from the first-stage switchboard unchanged in semantics: each attempt runs ``pgm.backends.worker`` under
the retained owned-tree supervisor (``pgm.supervision``, zero grace); acceptance requires an on-time exit, a
terminal COMPLETED receipt with empty owned and nested groups, and a bounded output file.  Cleanup is part of
the charged attempt and precedes every acceptance.
"""
from __future__ import annotations

from fractions import Fraction as F
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time
from time import process_time
import uuid

import psutil

from .. import policies
from .envelope import AttemptEnvelope, finite_time, native_forecast_fits
from .completion import CompletionRefused, clean_observation_cleanup, validate_completion
from .query_transport import QueryTransportRefused, write_queries
from ..planning.setup import SetupAllocation


def ledger_records(path, *, tolerate_partial=False):
    """Read durable supervisor records; a trailing interrupted write is refused."""
    if not path.exists():
        return []
    records = []
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
            if not isinstance(record, dict):
                raise ValueError('ownership ledger record must be an object')
            records.append(record)
        except ValueError:
            if not tolerate_partial:
                raise
    return records


def owned_groups(ledger):
    """This invocation's DURABLE ownership: the SPAWNED groups of the attempt ledger and every nested registration whose
    parent chain leads to this START (the supervisor's `<owner_dir>/groups.jsonl`).  Returns {pgid: identity} with the
    recorded leader pid and INCARNATION (creation time), plus whether a valid terminal receipt already establishes cleanup.
    When established, nested history is unnecessary and only local SPAWNED identities are returned."""
    records = ledger_records(ledger, tolerate_partial=True)
    starts = [r for r in records if r.get("kind") == "START"]
    groups = {}
    for r in records:
        if r.get("kind") == "SPAWNED" and r.get("pgid") is not None:
            groups[r["pgid"]] = dict(pid=r.get("pid"), jid=r.get("jid"), create_time=r.get("leader_create_time"), source="SPAWNED")
    own = starts[-1] if starts else None
    receipts = [r for r in records if r.get("kind") == "RECEIPT" and own is not None and r.get("jid") == own.get("jid")]
    receipt = receipts[-1] if receipts else None
    established = bool(receipt and receipt.get("cleanup_unresolved") is False and receipt.get("group_empty_at_receipt") is True
                       and receipt.get("nested_groups_live_at_receipt") == 0)
    if established:
        # Closed ownership needs no lookup of past or nested registrations.
        # The caller already treats this same durable receipt as terminal.
        return groups, True, receipt
    if own is not None and own.get("owner_dir"):
        registrations = ledger_records(Path(own["owner_dir"]) / "groups.jsonl", tolerate_partial=True)
        parents = {r.get("jid"): r.get("parent_jid") for r in registrations}
        def owned(jid):
            visited = set()
            while jid is not None and jid not in visited:
                if jid == own["jid"]:
                    return True
                visited.add(jid)
                jid = parents.get(jid)
            return False
        for r in registrations:
            if r.get("pgid") is not None and owned(r.get("jid")):
                groups.setdefault(r["pgid"], dict(pid=r.get("pid"), jid=r.get("jid"), create_time=r.get("leader_create_time"), source="registry"))
    return groups, established, receipt


INCARNATION_TOLERANCE_S = 0.01


def _verified_members(pgid, identity):
    """POSITIVE identification of the live members of a recorded group: the leader by its recorded incarnation (pid AND creation
    time); every other member by a parent chain to an already verified member, created no earlier than the leader.  A group id
    reused by a newer unrelated process (different creation time), a missing / malformed recorded identity, or a member without
    a verified parent chain is UNVERIFIED and is never signalled.  -> (verified, unverified, refusal_reason)"""
    from .supervise import group_members
    members = group_members(pgid)
    if not members:
        return [], [], None
    leader_pid = identity.get("pid"); recorded = identity.get("create_time")
    if not isinstance(leader_pid, int) or not isinstance(recorded, (int, float)):
        return [], sorted(members), "no recorded incarnation identity (pid + creation time) for this group"
    procs = {}
    for pid in members:
        try:
            procs[pid] = psutil.Process(pid)
        except psutil.Error:
            pass
    verified = set()
    try:
        if leader_pid in procs and abs(procs[leader_pid].create_time() - recorded) <= INCARNATION_TOLERANCE_S:
            verified.add(leader_pid)
    except psutil.Error:
        pass
    changed = True
    while changed:
        changed = False
        for pid, p in procs.items():
            if pid in verified:
                continue
            try:
                if p.ppid() in verified and p.create_time() >= recorded - INCARNATION_TOLERANCE_S:
                    verified.add(pid); changed = True
            except psutil.Error:
                pass
    unverified = sorted(pid for pid in members if pid not in verified)
    reason = None
    if unverified:
        reason = ("recorded leader incarnation is not alive: group id %d is held by a different process" % pgid) if leader_pid not in verified else "members without a verified parent chain to the owned leader"
    return sorted(verified), unverified, reason


def _kill_pids_and_wait(pids, wait_s):
    """signal POSITIVELY identified processes individually (never the whole group) and wait for them to disappear"""
    processes = []; unverified = set()
    for pid in pids:
        try:
            process = psutil.Process(pid)
            process.kill()             # psutil checks the captured process incarnation before signalling
            processes.append(process)
        except (psutil.NoSuchProcess, ProcessLookupError):
            pass
        except (psutil.AccessDenied, PermissionError):
            unverified.add(pid)        # inability to signal/inspect must remain unresolved
    deadline = time.monotonic() + wait_s
    while True:
        alive = set(unverified)
        for process in processes:
            try:
                if process.is_running() and process.status() != psutil.STATUS_ZOMBIE:
                    alive.add(process.pid)
            except psutil.NoSuchProcess:
                pass                  # ordinary exit between the liveness and status reads
            except psutil.AccessDenied:
                alive.add(process.pid)
        remaining = deadline - time.monotonic()
        if not alive or remaining <= 0:
            return sorted(alive)
        time.sleep(min(0.02, remaining))


def kill_owned(process, ledger, wait_s=0.5):
    """Terminate the supervisor if it is still running, then reconcile this invocation's durable ownership whenever a valid
    terminal receipt does not establish cleanup -- including when the supervisor has already exited or was killed.  A valid
    terminal receipt (owned tree empty, nothing unresolved) CLOSES ownership: no later scan or signal from its registrations.
    Otherwise every recorded group is checked member by member against the recorded process incarnation; only positively
    identified processes are signalled, individually; unverified members are reported and leave the attempt UNRESOLVED
    (fail closed).  Never signals the caller's own process group.  Returns the cleanup record (`unresolved` non-empty means
    success must be refused)."""
    record = dict(supervisor_alive_at_entry=process.poll() is None, receipt_established=False, groups=[], killed=[], unresolved=[], identity_refused=[])
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=0.25)
        except subprocess.TimeoutExpired:
            pass
    own_pgid = os.getpgrp()
    try:
        groups, established, _receipt = owned_groups(ledger)
    except (OSError, ValueError, KeyError) as e:
        groups, established = {}, False
        record["ledger_error"] = str(e)[:200]
    record["receipt_established"] = established
    if not established:
        for pgid, identity in groups.items():
            if pgid == own_pgid:
                record["identity_refused"].append(dict(pgid=pgid, reason="caller's own process group")); continue
            verified, unverified, reason = _verified_members(pgid, identity)
            entry = dict(pgid=pgid, source=identity.get("source"), leader_pid=identity.get("pid"), recorded_create_time=identity.get("create_time"), verified=verified, unverified=unverified)
            if unverified:
                record["identity_refused"].append(dict(pgid=pgid, pids=unverified, reason=reason))
                record["unresolved"].append(dict(pgid=pgid, pids=unverified, reason="unverified members not signalled: " + str(reason)))
            if verified:
                still = _kill_pids_and_wait(verified, wait_s)
                entry["killed"] = [pid for pid in verified if pid not in still]; record["killed"] += entry["killed"]
                if still:
                    record["unresolved"].append(dict(pgid=pgid, pids=still, reason="identified processes survived the signal"))
            record["groups"].append(entry)
    if process.poll() is None:
        process.kill()
        try:
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            record["unresolved"].append(dict(pgid=None, pids=[process.pid], reason="supervisor did not exit"))
    return record


REFUSAL_OUTCOMES = frozenset(("NOT_STARTED", "DEADLINE", "MEMORY", "BACKEND_EXIT", "OUTPUT_REFUSED", "CLEANUP_UNRESOLVED"))


def accepted_candidate(record):
    """the single terminal acceptance predicate: a staged candidate is accepted only when the attempt's terminal state and BOTH
    cleanup records (post-run and final) are consistent with success"""
    return (record.get("outcome") not in REFUSAL_OUTCOMES and not (record.get("cleanup") or {}).get("unresolved")
            and not (record.get("cleanup_final") or {}).get("unresolved") and (record.get("cleanup_final") or {}).get("unresolved") is not None)


def _read_staged_output(path, limit):
    """Read a bounded stable regular file after the owned worker has closed."""
    # Open must not wait for a FIFO peer or follow a substituted final symlink.
    # Refuse on platforms without the flags needed for that admission contract.
    if not hasattr(os, 'O_NONBLOCK') or not hasattr(os, 'O_NOFOLLOW'):
        raise ValueError('safe worker output admission is unavailable')
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW | getattr(os, 'O_CLOEXEC', 0))
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode):
            raise ValueError('worker output must be a regular file')
        if before.st_size > limit:
            raise ValueError('worker output exceeds its admission bound')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            payload = stream.read(limit+1)
        after = os.fstat(fd)
    finally:
        os.close(fd)
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns)
    if len(payload) > limit or len(payload) != before.st_size or identity(before) != identity(after):
        raise ValueError('worker output changed after owned completion')
    return json.loads(payload)


def _diagnostic_copy(value):
    """Keep raw evidence for validation; never publish nonfinite diagnostics."""
    if type(value) is float and not finite_time(value):
        return None
    if isinstance(value, dict):
        return {key: _diagnostic_copy(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_diagnostic_copy(item) for item in value]
    return value


def _engine_phases_diagnostic(value):
    """Bounded optional copy of the worker engine's own ``phases_s`` map.

    Missing, non-object and oversized maps are omitted. Within an admitted
    map, malformed entries are ignored; the retained prefix also fits a
    conservative 16 KiB object charge. Only builtin strings/numbers survive,
    so this diagnostic never traverses arrays, nested values or custom types.
    It neither validates the certificate nor changes candidate acceptance.
    """
    if type(value) is not dict or len(value) > 64:
        return None
    phases = {}; retained = 256
    for name, elapsed in value.items():
        if (type(name) is not str or not 0 < len(name) <= 64
                or not finite_time(elapsed) or elapsed < 0):
            continue
        # Include key/scalar objects and generous per-entry map capacity.
        # This also bounds wide Unicode keys and large but finite integers.
        charge = 128 + sys.getsizeof(name) + sys.getsizeof(elapsed)
        if retained + charge > 16384:
            break
        phases[name] = elapsed; retained += charge
    return phases or None


def run_attempt(choice, request, deadline, directory, number):
    # The caller owns the return deadline. Stop the child earlier so process
    # reconciliation, output validation and terminal acceptance are charged too.
    start = time.monotonic(); cpu_start = process_time()
    binding = choice.get("expected_binding")
    backend = choice["backend"]
    try:
        envelope = (AttemptEnvelope.from_packet(choice['execution_window'], deadline=deadline,
                    now=start, structural=backend == 'structural') if 'execution_window' in choice else
                    AttemptEnvelope.create(start, deadline, structural=backend == 'structural'))
        setup = None
        if choice.get('setup_allocation') is not None:
            if backend != 'structural':
                raise ValueError('setup allocation requires a structural attempt')
            setup = SetupAllocation.from_packet(choice['setup_allocation'], envelope=envelope, now=start)
    except ValueError as error:
        return None, dict(backend=backend, outcome='INVALID_PLAN', accepted=False,
                          reason=str(error), wall_s=time.monotonic()-start,
                          cleanup_final=dict(unresolved=[], note='invalid envelope; no process started'))
    work_deadline = envelope.worker_return
    return_reserve = deadline-work_deadline
    compute_deadline = envelope.compute_deadline
    output = directory / (str(number) + "-" + backend + ".json")
    stderr = directory / (str(number) + "-" + backend + ".stderr")
    # A surrounding supervisor must still find this nested receipt after the
    # request's TemporaryDirectory is deleted.
    ledger_root = Path(os.environ.get("GBIDI_OWNER_DIR", str(directory)))
    nonce = uuid.uuid4().hex
    ledger = ledger_root / ("api-" + nonce + ".jsonl")
    job = str(number) + '-' + backend
    policy = policies.get(getattr(request, "policy", policies.DEFAULT_POLICY))
    delta = request.delta * policy.RISK_SHARES.get(backend, F(0))
    worker = [sys.executable, "-m", "pgm.backends.worker", "--backend", backend,
              "--input", str(request.model), "--output", str(output), "--deadline", repr(work_deadline),
              "--epsilon", str(request.epsilon), "--delta", str(delta), "--seed", str(request.seed),
              "--memory-mib", str(request.memory_mib), "--mode", request.mode,
              "--structural-route", choice["structural_route"], "--policy", policy.NAME,
              '--attempt-nonce', nonce]
    if compute_deadline is not None:
        worker += ['--compute-deadline', repr(compute_deadline)]
    if setup is not None:
        worker += ['--setup-allocation', json.dumps(setup.packet(), sort_keys=True)]
    if choice.get('_execution_plan'):
        packet = choice['_execution_plan']
        if len(packet.encode()) > 32768:
            plan_path = directory / (str(number) + '-execution-plan.json')
            plan_path.write_text(packet)
            worker += ['--execution-plan-file', str(plan_path)]
        else:
            worker += ['--execution-plan', packet]
    elif choice.get("configuration"):
        worker += ["--configuration", json.dumps(choice["configuration"], sort_keys=True)]
    query_path = None
    if request.queries is not None:
        query_path = directory / (str(number) + '-queries.json')
        worker += ['--queries-file', str(query_path)]
    if binding:
        worker += ["--expected-binding", json.dumps(binding, sort_keys=True)]
    if choice.get("expected_problem") is not None:
        worker += ["--expected-problem", choice["expected_problem"], "--request-delta", str(request.delta)]
    env = os.environ.copy()
    src = str(Path(__file__).resolve().parents[2])
    env["PYTHONPATH"] = src + os.pathsep + env.get("PYTHONPATH", "")
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        env[key] = "1"
    record = dict({k: v for k, v in choice.items() if k not in ("expected_binding", "_query_problem", "_execution_plan")}, delta=str(delta), started_s=start, allowance_s=max(0, deadline-start),
                  outcome="NOT_STARTED", peak_tree_rss_bytes=0, wall_s=0.0,
                  work_deadline_s=work_deadline, return_deadline_s=deadline,
                  compute_deadline_s=compute_deadline, execution_window=envelope.packet(),
                  return_reserve_s=return_reserve, attempt_nonce=nonce)
    expected_completion = dict(attempt_nonce=nonce, job=job, worker_command=worker,
        binding=binding, query_problem=choice.get('expected_problem'), backend=backend,
        policy=policy.NAME, mode=request.mode, epsilon=str(request.epsilon), delta=str(delta),
        request_delta=str(request.delta), seed=request.seed, memory_mib=request.memory_mib,
        structural_route=choice['structural_route'], compute_deadline_monotonic=compute_deadline)
    # Preparing a large query/configuration is charged too. Do not launch a
    # supervisor after that preparation has exhausted the child's work window.
    def launch_admitted(now):
        record.update(wall_s=now-start, hard_deadline_respected=now <= deadline)
        if now >= (compute_deadline if compute_deadline is not None else work_deadline):
            record.update(outcome='DEADLINE', accepted=False,
                          cleanup_final=dict(unresolved=[], note='expired before process launch'))
            return False
        native = (choice.get('configuration') or {}).get('native_exact')
        if compute_deadline is not None and policy.NAME == 'automatic' and isinstance(native, dict):
            available = min(compute_deadline-now, setup.compute_seconds) if setup is not None else compute_deadline-now
            fit = native_forecast_fits(native.get('identity'), allowance=available,
                memory_bytes=request.memory_mib << 20, rows_per_second=policy.NATIVE_ROWS_PER_SECOND)
            scout_seconds = native.get('scout_seconds', 0)
            scout = native.get('support_scout') is True and finite_time(scout_seconds) and scout_seconds > 0
            dag = native.get('source_dag_fallback') is True
            record['native_launch_admission'] = dict(identity_admitted=fit,
                remaining_compute_s=available, compute_deadline_s=compute_deadline,
                hard_compute_remaining_s=compute_deadline-now, setup_cost_pending=setup is not None,
                support_scout_eligible=scout, source_dag_eligible=dag,
                meaning='scheduling forecast; worker independently checks the model and actual remaining time')
            if not (fit or scout or dag):
                record.update(outcome='FORECAST', accepted=False,
                              reason='no admitted identity or eligible pre-execution structural alternative',
                              cleanup_final=dict(unresolved=[], note='no eligible action; no process started'))
                return False
        return True
    if not launch_admitted(time.monotonic()):
        return None, record
    process = None; candidate = None; supervisor_create_time = None
    try:
        if query_path is not None:
            record['query_transport'] = write_queries(query_path, request.queries,
                deadline=compute_deadline if compute_deadline is not None else work_deadline,
                memory_bytes=request.memory_mib << 20)
        cmd = [sys.executable, "-m", "pgm.supervision", "--ledger", str(ledger),
               "--scope", "public-api", "--job", job,
               "--timeout", repr(max(0.0, work_deadline-start)), "--interval", "0.01",
               "--deadline-monotonic", repr(work_deadline), '--attempt-nonce', nonce,
               "--mem-gib", repr(request.memory_mib / 1024), "--", *worker]
        with stderr.open("wb") as log:
            if not launch_admitted(time.monotonic()):
                return None, record
            process = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=log, env=env)
            try:
                supervisor_create_time = psutil.Process(process.pid).create_time()
            except psutil.Error:
                pass  # Ordinary compatibility path remains; unknown identity cannot reconcile a race.
            if not finite_time(supervisor_create_time):
                supervisor_create_time = None
            record['supervisor_create_time'] = supervisor_create_time
            while process.poll() is None:
                rss = psutil.Process().memory_info().rss
                try:
                    root = psutil.Process(process.pid)
                    for child in [root] + root.children(recursive=True):
                        try:
                            rss += child.memory_info().rss
                        except psutil.Error:
                            pass
                except psutil.Error:
                    pass
                record["peak_tree_rss_bytes"] = max(record["peak_tree_rss_bytes"], rss)
                now = time.monotonic()
                if rss > request.memory_mib * (1 << 20) or now >= deadline:
                    record["outcome"] = "MEMORY" if rss > request.memory_mib * (1 << 20) else "DEADLINE"
                    record["cleanup_interrupt"] = kill_owned(process, ledger)
                    break
                if now >= work_deadline:
                    # W is still enforced by the independent supervisor. Only
                    # receipt transport/reconciliation may use the existing A
                    # reserve; no late worker or owned-work closure can qualify.
                    record['outcome'] = 'DEADLINE'
                    record.setdefault('parent_work_deadline_observation',
                                      dict(observed_monotonic=now, provisional=True,
                                           worker_return_monotonic=work_deadline))
                stop = deadline if 'parent_work_deadline_observation' in record else work_deadline
                time.sleep(min(0.01, max(0, stop-now)))
        # Cleanup is part of the charged attempt and precedes every acceptance (durable ownership reconciled even when the
        # supervisor already exited).  Nothing is returned from inside this block: the candidate is STAGED only.
        record["cleanup"] = kill_owned(process, ledger)
        ended = time.monotonic()
        record.update(wall_s=ended-start, returncode=process.returncode)
        records = ledger_records(ledger)
        receipts = [r for r in records if r.get("kind") == "RECEIPT"]
        receipt = receipts[-1] if receipts else None
        record["supervisor_receipt"] = _diagnostic_copy(receipt)
        reconsider = (record['outcome'] == 'DEADLINE'
                      and 'parent_work_deadline_observation' in record
                      and 'cleanup_interrupt' not in record)
        if record["cleanup"]["unresolved"]:
            record.update(outcome="CLEANUP_UNRESOLVED", reason="owned process groups could not be reconciled")
        elif record["outcome"] != "NOT_STARTED" and not reconsider:
            pass
        elif ended > deadline:
            record["outcome"] = "DEADLINE"
        elif not (process.returncode == 0 and receipt
                  and receipt.get("outcome") == "COMPLETED"
                  and receipt.get("group_empty_at_receipt") is True
                  and receipt.get("nested_groups_live_at_receipt") == 0
                  and receipt.get("cleanup_unresolved") is False):
            reason = receipt.get("outcome", "MISSING_RECEIPT") if receipt else "MISSING_RECEIPT"
            record.update(outcome="MEMORY" if reason == "MEMORY_KILL" else "BACKEND_EXIT", reason=reason)
        elif not output.exists() or output.stat().st_size > request.memory_mib * (1 << 18):
            record["outcome"] = "OUTPUT_REFUSED"
        else:
            staged = _read_staged_output(output, request.memory_mib * (1 << 18))
            if not isinstance(staged, dict):
                raise ValueError('worker payload must be an object')
            if setup is not None and (staged.get('published', 0) or staged.get('positive_mass_witness')):
                setup.check_stage(staged.get('compute_stage'), ended)
            if reconsider:
                try:
                    validate_completion(staged, expected=expected_completion, records=records,
                        process_pid=process.pid, process_create_time=supervisor_create_time,
                        attempt_start=start, work_deadline=work_deadline, cleanup=record['cleanup'],
                        problem=choice.get('_query_problem'))
                except CompletionRefused as error:
                    record['completion_reconciliation'] = dict(validated=False, reason=str(error))
                else:
                    record['completion_reconciliation'] = dict(validated=True,
                        validated_monotonic=time.monotonic(),
                        meaning='publication and owned work closed by W; parent observed completion later')
                    candidate = staged
            else:
                candidate = staged
            if candidate is not None:
                record.update(outcome=staged.get("outcome", "REFUSED"), published=staged.get("published", 0),
                              guarantee=staged.get("guarantee"), mechanism=staged.get("mechanism"),
                              worker_problem=(staged.get("query_problem") or {}).get("fingerprint"),
                              worker_delta=staged.get("delta"), worker_commit=_diagnostic_copy(staged.get('worker_commit')),
                              worker_publication_projection=staged.get("publication_projection"),
                              worker_wall_s=staged.get("wall_s"), worker_timings=staged.get("runtime_timings"),
                              worker_cpu_timings=_diagnostic_copy(staged.get("runtime_cpu_timings")),
                              worker_resources=_diagnostic_copy(staged.get("runtime_resources")))
                if setup is not None:
                    record['compute_stage'] = _diagnostic_copy(staged.get('compute_stage'))
                phases = _engine_phases_diagnostic(staged.get('phases_s'))
                if phases is not None:
                    record['worker_engine_phases_s'] = phases
                    record['worker_engine_phases_scope'] = (
                        'Reported engine phases only; may overlap and are not an exhaustive clock decomposition.')
    except QueryTransportRefused as e:
        record.update(outcome=e.kind, reason=e.reason); candidate = None
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        record.update(outcome="BACKEND_EXIT", reason=str(e)[:250]); candidate = None
    # ---- TERMINAL ACCEPTANCE: final cleanup and final accounting are known before the ONE acceptance decision.
    if process is not None:
        final = kill_owned(process, ledger)
        record["cleanup_final"] = final
        if final["unresolved"]:
            record.update(outcome="CLEANUP_UNRESOLVED", reason="owned process groups could not be reconciled at exit")
        if ((record.get('completion_reconciliation') or {}).get('validated') is True
                and not clean_observation_cleanup(final)):
            record.update(outcome='CLEANUP_UNRESOLVED',
                          reason='final cleanup did not establish a natural completed observation')
    else:
        record["cleanup_final"] = dict(unresolved=[], note="no supervisor process was started")
    # Phase records are diagnostic even when no checked answer exists.
    from .progress import recover as recover_checkpoint
    phase_path=Path(str(output)+'.phase.json')
    if phase_path.exists():
        try:
            journal=_read_staged_output(phase_path,16384)
            if journal.get('attempt_nonce')==nonce:
                record['last_worker_phase']=journal
        except (OSError,ValueError,AttributeError):
            record['phase_journal_refused']=True
    # The worker may be killed after publishing a checked prefix. Recover only
    # within the unchanged return reserve, after both cleanup boundaries, and
    # never use a checkpoint to conceal an explicit certificate defect.
    if (candidate is None or record.get('outcome')=='DEADLINE') and process is not None:
        checkpoint_path=Path(str(output)+'.checkpoint.commit.json')
        reason=(record.get('supervisor_receipt') or {}).get('outcome')
        if (checkpoint_path.exists() and record.get('outcome') in {'DEADLINE','BACKEND_EXIT'}
                and reason in {'TIMEOUT_KILL','COMPLETED'} and time.monotonic()<=deadline
                and not ('completion_reconciliation' in record and not record['completion_reconciliation']['validated'])
                and (reason=='TIMEOUT_KILL' or (candidate is not None and candidate.get('outcome')=='DEADLINE'))
                and clean_observation_cleanup(record.get('cleanup_final'))):
            try:
                staged,ack=recover_checkpoint(output,read=_read_staged_output,
                    expected=expected_completion,records=records,process_pid=process.pid,
                    process_create_time=supervisor_create_time,attempt_start=start,work_deadline=work_deadline,
                    cleanup=record['cleanup'],problem=choice.get('_query_problem'),
                    limit=request.memory_mib*(1<<18))
                if setup is not None:
                    setup.check_stage(staged.get('compute_stage'),ack['payload_ready_monotonic'])
            except (OSError,ValueError,TypeError,KeyError) as error:
                record['checkpoint_recovery']=dict(validated=False,reason=str(error))
            else:
                candidate=staged
                record.update(outcome=staged['outcome'],published=staged['published'],guarantee=staged['guarantee'],
                    mechanism=staged.get('mechanism'),worker_problem=staged['query_problem']['fingerprint'],
                    worker_delta=staged['delta'],worker_commit=staged['worker_commit'],
                    worker_publication_projection=staged.get('publication_projection'),
                    checkpoint_recovery=dict(validated=True,**ack,
                        meaning='earlier checked rows survived a later deadline; final computation did not complete'))
    if stderr.exists():
        with stderr.open("rb") as f:
            f.seek(max(0, stderr.stat().st_size-1200))
            record["stderr_tail"] = f.read().decode(errors="replace")
    rejection = (dict(outcome=candidate.get("outcome"), published=candidate.get("published"),
                      reason="terminal attempt state, deadline or cleanup contradicts success")
                 if candidate is not None else None)
    terminal = time.monotonic()
    record.update(wall_s=terminal-start, controller_cpu_s=process_time()-cpu_start, hard_deadline_respected=terminal <= deadline)
    if terminal > deadline and record["outcome"] != "CLEANUP_UNRESOLVED":
        record["outcome"] = "DEADLINE"
    record["accepted"] = bool(candidate is not None and terminal <= deadline and accepted_candidate(record))
    if candidate is not None and not record["accepted"]:
        record["staged_candidate_rejected"] = rejection
    return (candidate if record["accepted"] else None), record
