#!/usr/bin/env python3
"""Bounded, optional, same-source spectral construction comparison (48 cells)."""
from __future__ import annotations
import time
PROCESS_STARTED = time.monotonic()
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import resource
import statistics
import subprocess
import sys

if __package__:
    from . import query_adaptive14 as base
else:
    import query_adaptive14 as base

HERE, REPO = Path(__file__).resolve().parent, Path(__file__).resolve().parents[2]
NOTE = 'documentation/query-adaptive14/SPECTRAL_CONSTRUCTION_PROTOCOL.md'
SELF = 'benchmarks/external/spectral_construction14.py'
SPECTRAL_SOURCE = 'src/pgm/algorithms/response/spectral_witness.py'
ARMS = ('LEGACY', 'INTEGER')
EXCLUDED = frozenset(('seconds', 'seconds_construct', 'seconds_verify', 'bytes', 'retained_bytes',
                      'retained_released', 'owner', 'token', 'construction'))
sha, atomic_json = base.sha, base.atomic_json


def protocol():
    return dict(schema='PGM_SPECTRAL_CONSTRUCTION_PLAN_14', models=12, arms=list(ARMS), replicates=[1, 2],
        expected_cells=48, outer_seconds=20, internal_seconds=19.5, memory_mib=3072,
        constructor_bytes=128 << 20, ceiling_s=1200, cleanup_reserve_s=2, spectral_policy='revised',
        prior_scope_prefix='spectral_construction14',
        parent_candidate=base.ROUND13, arithmetic_excluded_keys=sorted(EXCLUDED),
        observer='Both arms: array-buffer hashes and at most12 stage records, all included in outer wall.',
        exposure='Original round13 generic dense models; exposed diagnostic, no new holdout.',
        publication=False, production_dispatch_changed=False)


def jobs_for(models):
    if len(models) != 12 or len({model['name'] for model in models}) != 12:
        raise ValueError('Expected exactly twelve unique generic models')
    ordered = sorted(models, key=lambda model: base.inherited.digest(['spectral14-order', model['model_sha256'], model['evidence_sha256']]))
    jobs = []
    for repeat in (1, 2):
        for index, model in enumerate(ordered):
            arms = list(ARMS)
            if (index + repeat) % 2: arms.reverse()
            for position, arm in enumerate(arms):
                jobs.append(dict(job=model['name'] + '__' + arm + '__r' + str(repeat), model=model['name'], arm=arm,
                    replicate=repeat, pair_id=model['name'] + '__r' + str(repeat), pair_position=position,
                    schedule_index=len(jobs)))
    return jobs


def source_manifest(root):
    result = base.source_manifest(root)
    for relative in (SELF, NOTE):
        path = Path(root) / relative
        if path.is_file(): result[relative] = sha(path)
    return dict(sorted(result.items()))


def runtime_identity():
    distribution = importlib.metadata.distribution('numpy')
    files = {}
    for relative in distribution.files or []:
        name = str(relative)
        if '.so' in Path(name).name or name.endswith('numpy/__init__.py'):
            path = Path(distribution.locate_file(relative)).resolve()
            if path.is_file(): files[str(path)] = sha(path)
    if not files: raise RuntimeError('No NumPy runtime artifact inventory')
    return dict(python=str(Path(sys.executable).absolute()), python_sha256=sha(Path(sys.executable).resolve()),
        python_version=sys.version, numpy_version=distribution.version, numpy_artifacts=files)


def live_identity(config):
    if config.get('protocol') != protocol(): raise ValueError('Construction protocol changed')
    for key, record in config['roots'].items():
        base.common.clean_tree(record['path'])
        if base.git(record['path'], 'rev-parse', 'HEAD') != record['commit'] or source_manifest(record['path']) != record['sources']:
            raise RuntimeError('Frozen source changed:' + key)
    if runtime_identity() != config['runtime']: raise RuntimeError('Runtime artifacts changed')


def _models(root, config):
    if sha(root / 'INPUTS.json') != config['inputs_sha256']: raise ValueError('Input manifest changed')
    payload = json.loads((root / 'INPUTS.json').read_text())
    if payload.get('schema') != 'PGM_SPECTRAL_INPUTS_14': raise ValueError('Input schema differs')
    for name, digest in payload['provenance'].items():
        if not base._safe_relative(name) or sha(root / name) != digest: raise ValueError('Parent provenance changed')
    old = json.loads((root / 'provenance/INPUTS.json').read_text())
    oldfreeze = json.loads((root / 'provenance/FREEZE.json').read_text())
    if oldfreeze['roots']['candidate']['commit'] != base.ROUND13 or oldfreeze['inputs_sha256'] != sha(root / 'provenance/INPUTS.json'):
        raise ValueError('Wrong round13 model source')
    originals = {model['name']: model for model in old['models'] if model['panel'] == 'generic'}
    models = payload['models']
    if len(models) != 12 or {model['name'] for model in models} != set(originals): raise ValueError('Generic inventory differs')
    for model in models:
        if base.semantic_task(model) != base.semantic_task(originals[model['name']]): raise ValueError('Input semantics changed')
        base.inherited.verify_input(base._relocated(model, root))
    return models


def freeze(args):
    root = args.run_dir
    if any(path.name != '.runner.lock' or path.is_symlink() or not path.is_file() for path in root.iterdir()):
        raise RuntimeError('Fresh freeze directory required')
    source = args.source_root.resolve()
    roots = {}
    for key, path in (('source', source), ('harness', REPO)):
        base.common.clean_tree(path)
        commit = base.git(path, 'rev-parse', 'HEAD')
        if commit != args.source_commit: raise ValueError('Both construction arms and harness require one explicit source commit')
        roots[key] = dict(path=str(path), commit=commit, sources=source_manifest(path))
    required = 'src/pgm/algorithms/response/spectral_interaction_exact.py'
    if required not in roots['source']['sources']: raise ValueError('Optional builder missing from frozen source')
    original_witness = subprocess.check_output(['git', '-C', str(source), 'show', base.ROUND13 + ':' + SPECTRAL_SOURCE])
    if hashlib.sha256(original_witness).hexdigest() != roots['source']['sources'][SPECTRAL_SOURCE]:
        raise ValueError('The logarithms, legacy builder and spectral proof source must remain unchanged from round13')
    config = dict(schema='PGM_SPECTRAL_CONSTRUCTION_14', protocol=protocol(), roots=roots,
        legacy_spectral_source_sha256=hashlib.sha256(original_witness).hexdigest(),
        runtime=runtime_identity(), run_directory=str(root), prior_charge_ledgers=args.prior_charge_ledger)
    base.prior_charge_snapshot(config, root)
    parent = args.round13_dense.resolve()
    provenance = {}
    for name in ('FREEZE.json', 'INPUTS.json'):
        relative = 'provenance/' + name; digest = sha(parent / name)
        base._copy_bytes(parent / name, root / relative, digest); provenance[relative] = digest
    old = json.loads((parent / 'INPUTS.json').read_text())
    models = []
    for model in old['models']:
        if model['panel'] != 'generic': continue
        live = base.dense13.relocated(model, parent)
        models.append(base._copy_task(live, root, 'generic'))
    atomic_json(root / 'INPUTS.json', dict(schema='PGM_SPECTRAL_INPUTS_14', models=models, provenance=provenance))
    config['inputs_sha256'] = sha(root / 'INPUTS.json')
    models = _models(root, config); jobs = jobs_for(models)
    atomic_json(root / 'JOBS.json', dict(schema='PGM_SPECTRAL_JOBS_14', jobs=jobs))
    config['jobs_sha256'] = sha(root / 'JOBS.json')
    config['prior_charged_s'] = base.inherited.charged_seconds([root / value['path'] for value in config['prior_charge_receipts']])
    prior_receipts(root, config)
    if config['prior_charged_s'] + 22 > 1200: raise ValueError('No phase allowance remains')
    live_identity(config); atomic_json(root / 'FREEZE.json', config)
    print(json.dumps(dict(frozen=True, cells=len(jobs), source=args.source_commit)), flush=True)
    return 0


def load(root):
    config = json.loads((root / 'FREEZE.json').read_text())
    if config.get('schema') != 'PGM_SPECTRAL_CONSTRUCTION_14' or config.get('protocol') != protocol(): raise ValueError('Wrong construction freeze')
    if set(config['roots']) != {'source', 'harness'} or len({record['commit'] for record in config['roots'].values()}) != 1:
        raise ValueError('Same-source identity differs')
    models = _models(root, config); jobs = jobs_for(models)
    if sha(root / 'JOBS.json') != config['jobs_sha256'] or json.loads((root / 'JOBS.json').read_text()) != dict(schema='PGM_SPECTRAL_JOBS_14', jobs=jobs):
        raise ValueError('Frozen job matrix differs')
    return config, models, jobs


def arithmetic(value):
    """Typed full arithmetic projection; excluded fields are frozen explicitly."""
    if value is None or isinstance(value, (str, bool, int)): return value
    if isinstance(value, float): return dict(float_hex=value.hex())
    if isinstance(value, Fraction): return dict(rational=[value.numerator, value.denominator])
    if isinstance(value, (list, tuple)): return [arithmetic(item) for item in value]
    if isinstance(value, dict): return {key: arithmetic(item) for key, item in sorted(value.items()) if key not in EXCLUDED}
    if hasattr(value, 'dtype') and hasattr(value, 'shape'):
        if value.dtype.hasobject or not value.flags.c_contiguous: raise TypeError('Expected contiguous numeric array')
        return dict(dtype=value.dtype.str, shape=list(value.shape), sha256=hashlib.sha256(memoryview(value).cast('B')).hexdigest())
    raise TypeError('Unexpected arithmetic field: ' + type(value).__name__)


def cell(args):
    root = args.run_dir
    config = json.loads((root / 'FREEZE.json').read_text())
    jobs = json.loads((root / 'JOBS.json').read_text())['jobs']
    job = next(value for value in jobs if value['job'] == args.job)
    model_record = next(value for value in json.loads((root / 'INPUTS.json').read_text())['models'] if value['name'] == job['model'])
    task = base._relocated(model_record, root); folder = root / 'runs' / job['job']
    events, timings, captured = [], {}, {}
    def event(stage):
        if len(events) >= 12: raise RuntimeError('Bounded observer event limit')
        record = dict(index=len(events), stage=stage, worker_s=time.monotonic()-PROCESS_STARTED)
        events.append(record)
        with (folder / 'EVENTS.jsonl').open('a') as stream: stream.write(json.dumps(record, sort_keys=True)+'\n')
    event('WORKER_ENTRY')
    from pgm.algorithms.structural import core as CORE
    from pgm.model import uai as UAI
    from pgm.algorithms.quotient import coarse_envelope as CE
    from pgm.algorithms.response import spectral_witness as SW
    from pgm.algorithms.response import spectral_interaction_exact as SI
    import numpy as np
    original = SW.build_interaction
    if original.__module__ != SW.__name__ or original.__name__ != 'build_interaction':
        raise RuntimeError('Legacy builder has been replaced before the experimental injection')
    selected = original if job['arm'] == 'LEGACY' else SI.build_interaction
    budget = CE.Budget(config['protocol']['constructor_bytes'])
    clock = CE.Clock(PROCESS_STARTED + config['protocol']['internal_seconds'], {})
    canonical_live, witness, canonical_model, parsed = 0, None, None, None
    canonical_complete, status, error = False, 'UNKNOWN', None
    runtime = dict(python=sys.version, numpy=np.__version__, source_commit=config['roots']['source']['commit'])
    expected_source = Path(config['roots']['source']['path']) / 'src'
    if CORE.read_uai is not UAI.read_uai: raise RuntimeError('Canonical parser alias differs')
    for module in (CORE, UAI, CE, SW, SI):
        path = Path(module.__file__).resolve()
        if not path.is_relative_to(expected_source): raise RuntimeError('Imported source escaped frozen root')
        relative = str(path.relative_to(expected_source.parent))
        if sha(path) != config['roots']['source']['sources'][relative]: raise RuntimeError('Loaded source differs')
    runtime['imported_sources'] = {module.__name__: str(Path(module.__file__).resolve().relative_to(expected_source.parent)) for module in (CORE, UAI, CE, SW, SI)}
    def observed_builder(*positional, **keywords):
        event('BUILDER_ENTRY')
        before = time.monotonic()
        cache = keywords.get('cache', positional[3] if len(positional) > 3 else None)
        try:
            built = selected(*positional, **keywords)
            observation = time.monotonic()
            captured['arithmetic'] = arithmetic(built)
            captured['construction'] = built.get('construction')
            captured['bytes'] = built.get('bytes')
            captured['builder_reported_seconds'] = built.get('seconds')
            captured['observer_s'] = time.monotonic()-observation
            event('MATRIX_CAPTURED')
            return built
        finally:
            captured['builder_wrapper_s'] = time.monotonic()-before
            captured['cache_at_builder_exit'] = cache.record() if cache is not None else None
    SW.build_interaction = observed_builder
    try:
        clock.poll('before source parse'); event('PARSE_ENTRY'); before = time.monotonic()
        parsed, binding = CORE.read_uai(task['model'])
        timings['parse_s'] = time.monotonic()-before
        if binding.get('model_sha256') != task['model_sha256'] or binding.get('evidence_sha256') != task['evidence_sha256']:
            raise ValueError('Parsed source binding differs')
        event('CANONICAL_ENTRY'); before = time.monotonic()
        canonical_model = CE.canonicalize(parsed, clock, budget)
        timings['canonical_s'] = time.monotonic()-before
        canonical_complete = True; canonical_live = budget.live
        if canonical_model.zero_mass or canonical_model.scalar <= 0: raise CE.Refused('ZERO_MASS', 'canonical global mass scalar is not positive')
        if not canonical_model.cards: raise CE.Refused('TRIVIAL', 'no retained variables for spectral construction')
        canonical_record = dict(cards=list(canonical_model.cards), scalar=str(canonical_model.scalar),
            orig_of=list(canonical_model.orig_of), factors=len(canonical_model.factors), zero_mass=canonical_model.zero_mass)
        event('CERTIFY_ENTRY'); before = time.monotonic()
        witness = SW.certify(canonical_model, budget, clock, policy=SW.POLICY_REVISED)
        timings['certify_s'] = time.monotonic()-before
        captured['witness_arithmetic'] = arithmetic(SW.witness_record(witness))
        captured['witness_record'] = SW.witness_record(witness)
        status = 'RETURNED'; event('CERTIFY_RETURNED')
    except (CE.Refused, SW.RefusedSpectral) as exc:
        status = 'REFUSED'; error = dict(kind=exc.kind, reason=exc.reason); event('TYPED_REFUSAL')
    except Exception as exc:
        status = 'ERROR'; error = dict(kind=type(exc).__name__, reason=str(exc)); event('ERROR')
    finally:
        SW.build_interaction = original
        retained_before_release = budget.live
        if witness is not None: SW.release_retained(witness, budget)
        after_witness = budget.live
        witness_cleanup_identity = after_witness == canonical_live if canonical_complete else None
        canonical_model = parsed = witness = None
        budget.release(canonical_live if canonical_complete else budget.live)
        event('CLEANUP_FINISHED')
    result = dict(schema='PGM_SPECTRAL_CELL_14', job=job, input_binding={key: task[key] for key in ('model_sha256', 'evidence_sha256')},
        runtime=runtime, status=status, error=error, captured=captured,
        canonical=canonical_record if canonical_complete and 'canonical_record' in locals() else None,
        timings=timings, worker_s=time.monotonic()-PROCESS_STARTED,
        memory=dict(cap=budget.cap, canonical_live=canonical_live, retained_before_release=retained_before_release,
            after_witness_release=after_witness, witness_cleanup_identity=witness_cleanup_identity,
            final_live=budget.live, peak=budget.peak, cumulative=budget.cumulative,
            process_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024),
        observer=dict(events=len(events), included_in_outer_wall=True, array_aliases_retained=False),
        proof_scope='Unchanged spectral construction/proof only; no inference output or mixing claim.')
    atomic_json(folder / 'result.json', result)
    return 0 if status != 'ERROR' and result['memory']['final_live'] == 0 and witness_cleanup_identity is not False else 1


def environment(config):
    env = {key: value for key, value in os.environ.items() if key not in ('PYTHONPATH', 'PGM_NATIVE_CACHE', 'GBIDI_OWNER_DIR', 'GBIDI_JID', 'GBIDI_PARENT_JID')}
    env.update(PYTHONPATH=str(Path(config['roots']['source']['path']) / 'src'), PYTHONHASHSEED='0',
        OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1', VECLIB_MAXIMUM_THREADS='1', NUMEXPR_NUM_THREADS='1')
    return env


def command(config, job):
    return [config['runtime']['python'], str(Path(config['roots']['harness']['path']) / SELF), 'cell',
        '--run-dir', config['run_directory'], '--job', job['job']]


def supervisor(config, job):
    folder = Path(config['run_directory']) / 'runs' / job['job']
    env = environment(config)
    cmd = [config['runtime']['python'], str(Path(config['roots']['harness']['path']) / 'benchmarks/external/strict_supervisor.py'),
        '--ledger', str(Path(config['run_directory']) / 'RECEIPTS.jsonl'), '--scope', 'spectral_construction14', '--job', job['job'],
        '--timeout', '20', '--mem-gib', '3', '--interval', '.01', '--cwd', config['roots']['source']['path'],
        '--stdout', str(folder / 'stdout.log'), '--stderr', str(folder / 'stderr.log')]
    for key in ('PYTHONPATH', 'PYTHONHASHSEED', 'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        cmd += ['--env', key + '=' + env[key]]
    return cmd + ['--', *command(config, job)]


def prior_receipts(root, config):
    values = []
    for record in config.get('prior_charge_receipts', []):
        if not base._safe_relative(record['path']) or not record['path'].startswith('prior-charges/') or sha(root / record['path']) != record['sha256']:
            raise ValueError('Prior same-phase ledger changed')
        values.extend(base._closed_ledger(root / record['path']))
    if len({value['jid'] for value in values}) != len(values): raise ValueError('Duplicate prior charge identity')
    if any(not str(value.get('scope', '')).startswith('spectral_construction14') for value in values):
        raise ValueError('Prior receipt belongs to another named phase')
    if sum(value['wall_s'] for value in values) != config['prior_charged_s']: raise ValueError('Prior phase charge differs')
    return values


def run(args):
    root = args.run_dir; config, models, jobs = load(root); live_identity(config)
    ledger = root / 'RECEIPTS.jsonl'; receipts = base.checks.receipts(ledger)
    rows = [json.loads(path.read_text()) for path in (root / 'runs').glob('*/cell.json')]
    if (rows or receipts) and not args.continue_run: raise RuntimeError('Explicit completed-prefix continuation required')
    if base.validation.validate_execution_order(jobs, base._events(ledger)):
        raise RuntimeError('Run ledger is not a closed serial prefix')
    base.inherited.check_execution_prefix(jobs, [row['job'] for row in rows], receipts)
    prior = prior_receipts(root, config)
    bymodel = {model['name']: model for model in models}
    for job in jobs:
        folder = root / 'runs' / job['job']
        if (folder / 'cell.json').exists():
            saved = json.loads((folder / 'cell.json').read_text())
            if saved != cell_record(config, job, folder, base.inherited.terminal_receipt(ledger, job['job'])):
                raise RuntimeError('Prior cell changed')
            continue
        if folder.exists() or any(value.get('job') == job['job'] for value in base._events(ledger)):
            raise RuntimeError('Prior attempted cell is never rerun')
        live_identity(config)
        base.inherited.verify_input(base._relocated(bymodel[job['model']], root))
        charged = sum(value['wall_s'] for value in prior + base.checks.receipts(ledger))
        if charged + 22 > 1200:
            atomic_json(root / 'BUDGET_STOP.json', dict(status='INCOMPLETE', charged_s=charged, next_job=job['job'])); return 2
        folder.mkdir(parents=True)
        sup = supervisor(config, job)
        atomic_json(folder / 'launch.json', dict(job=job, command=command(config, job), supervisor=sup,
            environment={key: environment(config)[key] for key in ('PYTHONPATH', 'PYTHONHASHSEED', 'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')}))
        with (folder / 'supervisor.log').open('xb') as stream:
            subprocess.run(sup, cwd=config['roots']['harness']['path'], env=environment(config), stdout=stream, stderr=stream, check=False)
        live_identity(config)
        base.inherited.verify_input(base._relocated(bymodel[job['model']], root))
        record = cell_record(config, job, folder, base.inherited.terminal_receipt(ledger, job['job']))
        atomic_json(folder / 'cell.json', record)
        print(json.dumps({key: record[key] for key in ('job', 'outcome', 'wall_s', 'result_status')}), flush=True)
    return 0


def cell_record(config, job, folder, receipt):
    result = json.loads((folder / 'result.json').read_text()) if (folder / 'result.json').exists() else None
    return dict(job=job['job'], binding=job, outcome=receipt['outcome'], returncode=receipt['returncode'], receipt_jid=receipt['jid'],
        wall_s=receipt['wall_s'], peak_tree_rss_bytes=receipt['peak_tree_rss_bytes'], result_status=result.get('status') if result else None,
        within_contract=bool(receipt['outcome'] == 'COMPLETED' and receipt['returncode'] == 0 and receipt['wall_s'] <= 20
            and receipt.get('cleanup_unresolved') is False and receipt.get('group_empty_at_receipt') is True and receipt.get('nested_groups_live_at_receipt') == 0),
        artifact_sha256={name: sha(folder / name) for name in ('launch.json', 'result.json', 'EVENTS.jsonl', 'stdout.log', 'stderr.log', 'supervisor.log') if (folder / name).is_file()})


def archived_sources(config, issues):
    records = {}
    for key, record in config['roots'].items():
        paths = sorted(record['sources'])
        if any(not base._safe_relative(path) for path in paths): raise ValueError('Unsafe source manifest')
        request = ''.join(record['commit'] + ':' + path + '\n' for path in paths).encode()
        value = subprocess.run(['git', '-C', str(REPO), 'cat-file', '--batch'], input=request, capture_output=True, timeout=90)
        if value.returncode: raise ValueError('Frozen Git source objects unavailable')
        offset, checked = 0, 0
        for path in paths:
            end = value.stdout.find(b'\n', offset); header = value.stdout[offset:end].split(); offset = end + 1
            if len(header) != 3 or header[1] != b'blob': raise ValueError('Invalid Git source object')
            size = int(header[2]); payload = value.stdout[offset:offset + size]
            if value.stdout[offset + size:offset + size + 1] != b'\n': raise ValueError('Truncated Git source object')
            offset += size + 1
            if hashlib.sha256(payload).hexdigest() != record['sources'][path]: issues.append('Frozen source differs:' + key + ':' + path)
            checked += 1
        if offset != len(value.stdout): raise ValueError('Unexpected source bytes')
        records[key] = dict(commit=record['commit'], checked_files=checked)
    for relative in (SELF, NOTE, *('benchmarks/external/' + name for name in base.HARNESS_NAMES)):
        expected = config['roots']['harness']['sources'].get(relative)
        if expected is None or sha(REPO / relative) != expected: issues.append('Analyzer dependency differs:' + relative)
    original = subprocess.check_output(['git', '-C', str(REPO), 'show', base.ROUND13 + ':' + SPECTRAL_SOURCE])
    expected = hashlib.sha256(original).hexdigest()
    if config.get('legacy_spectral_source_sha256') != expected or any(record['sources'].get(SPECTRAL_SOURCE) != expected for record in config['roots'].values()):
        issues.append('Legacy logarithms, builder or spectral proof changed')
    return records


def analyze(args):
    root = args.run_dir; config, models, jobs = load(root); issues = []; sources = archived_sources(config, issues)
    receipts = base.checks.receipts(root / 'RECEIPTS.jsonl'); events = base._events(root / 'RECEIPTS.jsonl')
    issues += base.validation.validate_execution_order(jobs, events)
    prior = prior_receipts(root, config); seen = set(); charged = 0.0
    for receipt in prior + receipts:
        if receipt.get('jid') in seen: issues.append('Duplicate charged receipt')
        seen.add(receipt.get('jid'))
        wall = receipt.get('wall_s'); timeout = receipt.get('timeout_s')
        if type(wall) not in (int, float) or not math.isfinite(wall) or wall < 0: raise ValueError('Invalid charge')
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or charged + timeout + 2 > 1200: issues.append('Prospective phase admission exceeded')
        if receipt.get('cleanup_unresolved') is not False or receipt.get('group_empty_at_receipt') is not True or receipt.get('nested_groups_live_at_receipt') != 0: issues.append('Unresolved process cleanup')
        charged += wall
    starts, terminals = defaultdict(list), defaultdict(list)
    for event in events:
        if event.get('kind') == 'START': starts[event.get('job')].append(event)
    for receipt in receipts: terminals[receipt.get('job')].append(receipt)
    expected = {job['job']: job for job in jobs}; results, rows = {}, []
    for path in sorted((root / 'runs').glob('*/cell.json')):
        row = json.loads(path.read_text()); name = row.get('job'); rows.append(row)
        if name not in expected or path.parent.name != name or len(terminals[name]) != 1 or len(starts[name]) != 1:
            issues.append('Unbound/duplicate recorded cell:' + str(name)); continue
        job, receipt, start = expected[name], terminals[name][0], starts[name][0]
        if cell_record(config, job, path.parent, receipt) != row: issues.append('Raw artifact/receipt differs:' + name)
        launch = json.loads((path.parent / 'launch.json').read_text())
        env = environment(config); fields = ('PYTHONPATH', 'PYTHONHASHSEED', 'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')
        if launch != dict(job=job, command=command(config, job), supervisor=supervisor(config, job), environment={key: env[key] for key in fields}): issues.append('Launch binding differs:' + name)
        if start.get('cmd') != command(config, job) or start.get('cwd') != config['roots']['source']['path'] or start.get('jid') != receipt.get('jid'): issues.append('Start binding differs:' + name)
        if any(record.get('scope') != 'spectral_construction14' or record.get('timeout_s') != 20 or record.get('mem_cap_gib') != 3 for record in (start, receipt)): issues.append('Resource contract differs:' + name)
        if type(receipt.get('peak_tree_rss_bytes')) not in (int, float) or not math.isfinite(receipt['peak_tree_rss_bytes']) or receipt['peak_tree_rss_bytes'] < 0:
            issues.append('Invalid process memory metric:' + name)
        if receipt['outcome'] not in ('COMPLETED', 'TIMEOUT_KILL', 'MEMORY_KILL') or receipt['outcome'] == 'COMPLETED' and receipt['returncode'] != 0: issues.append('Unexpected child failure:' + name)
        if receipt['outcome'] != 'COMPLETED': continue
        resultpath = path.parent / 'result.json'
        if not resultpath.is_file(): issues.append('Completed process lacks result:' + name); continue
        result = json.loads(resultpath.read_text()); results[name] = result
        stage_events = base._events(path.parent / 'EVENTS.jsonl')
        if (not stage_events or len(stage_events) > 12 or stage_events[0].get('stage') != 'WORKER_ENTRY'
                or stage_events[-1].get('stage') != 'CLEANUP_FINISHED'
                or [event.get('index') for event in stage_events] != list(range(len(stage_events)))
                or any(type(event.get('worker_s')) not in (int, float) or not math.isfinite(event['worker_s']) or event['worker_s'] < 0 for event in stage_events)
                or any(a['worker_s'] > b['worker_s'] for a, b in zip(stage_events, stage_events[1:]))
                or result.get('observer', {}).get('events') != len(stage_events)):
            issues.append('Bounded observer stages differ:' + name)
        model = next(model for model in models if model['name'] == job['model'])
        if result.get('schema') != 'PGM_SPECTRAL_CELL_14' or result.get('job') != job or result.get('input_binding') != {key: model[key] for key in ('model_sha256', 'evidence_sha256')}: issues.append('Result binding differs:' + name)
        if result.get('status') not in ('RETURNED', 'REFUSED') or result['memory'].get('final_live') != 0 or result['memory'].get('witness_cleanup_identity') is False: issues.append('Result or ledger cleanup failed:' + name)
        if result['runtime'].get('source_commit') != config['roots']['source']['commit'] or result['runtime'].get('python') != config['runtime']['python_version'] or result['runtime'].get('numpy') != config['runtime']['numpy_version']: issues.append('Runtime binding differs:' + name)
        capture = result.get('captured', {})
        if 'witness_record' in capture and arithmetic(capture['witness_record']) != capture.get('witness_arithmetic'):
            issues.append('Witness arithmetic projection differs:' + name)
        if result.get('status') == 'RETURNED' and any(key not in capture for key in ('arithmetic', 'witness_record', 'witness_arithmetic')):
            issues.append('Returned witness lacks full arithmetic:' + name)
        if 'arithmetic' in capture:
            matrix = capture['arithmetic']
            fields = {'A_lo', 'A_hi', 'h', 'offsets', 'D', 'n', 'cards', 'pairs', 'blocks', 'log_width_max', 'matrix_width_max', 'cache', 'exact_accumulation'}
            if set(matrix) != fields or matrix.get('exact_accumulation') is not True:
                issues.append('Builder arithmetic inventory differs:' + name)
            else:
                dimension = matrix['D']
                for key in ('A_lo', 'A_hi', 'h'):
                    value = matrix[key]
                    expected_shape = [dimension] if key == 'h' else [dimension, dimension]
                    digest = value.get('sha256', '') if isinstance(value, dict) else ''
                    if (not isinstance(value, dict) or value.get('shape') != expected_shape or value.get('dtype') not in ('<f8', '>f8')
                            or len(digest) != 64 or any(char not in '0123456789abcdef' for char in digest)):
                        issues.append('Matrix/vector byte identity malformed:' + name + ':' + key)
    if len({row['job'] for row in rows}) != len(rows): issues.append('Duplicate recorded cells')
    pairs = []
    bykey = {(job['model'], job['arm'], job['replicate']): job for job in jobs}
    byrow = {row['job']: row for row in rows}
    for model in models:
        for repeat in (1, 2):
            selected = [bykey[model['name'], arm, repeat]['job'] for arm in ARMS]
            values = [results.get(name) for name in selected]
            captured = [value.get('captured', {}) if value else {} for value in values]
            matrix_known = all('arithmetic' in value for value in captured)
            witness_known = all('witness_arithmetic' in value for value in captured)
            matrix_equal = captured[0].get('arithmetic') == captured[1].get('arithmetic') if matrix_known else None
            witness_equal = captured[0].get('witness_arithmetic') == captured[1].get('witness_arithmetic') if witness_known else None
            canonical_known = all(value is not None and value.get('canonical') is not None for value in values)
            canonical_equal = values[0]['canonical'] == values[1]['canonical'] if canonical_known else None
            if matrix_equal is False or witness_equal is False or canonical_equal is False: issues.append('Paired arithmetic differs:' + model['name'] + ':r' + str(repeat))
            complete = all(name in byrow and byrow[name]['within_contract'] is True for name in selected)
            comparable_cost = complete and witness_equal is True and all(value['status'] == 'RETURNED' for value in values)
            pair = dict(model=model['name'], replicate=repeat, jobs=selected, matrix_equal=matrix_equal,
                witness_equal=witness_equal, canonical_equal=canonical_equal, both_within_contract=complete,
                statuses=[value.get('status') if value else None for value in values],
                wall_s=[byrow[name]['wall_s'] if name in byrow else None for name in selected],
                integer_over_legacy_wall_ratio=byrow[selected[1]]['wall_s']/byrow[selected[0]]['wall_s'] if comparable_cost else None,
                cost_ratio_requires_identical_returned_witness=True,
                arithmetic_missing_is_unknown=True)
            pairs.append(pair)
        for arm in ARMS:
            names = [bykey[model['name'], arm, repeat]['job'] for repeat in (1, 2)]
            for field in ('arithmetic', 'witness_arithmetic'):
                values = [results.get(name, {}).get('captured', {}).get(field) for name in names]
                if all(value is not None for value in values) and values[0] != values[1]: issues.append('Same-arm repeat arithmetic differs:' + model['name'] + ':' + arm + ':' + field)
    complete = len(rows) == len(receipts) == 48
    if charged > 1200: issues.append('Phase ceiling exceeded')
    report = dict(schema='PGM_SPECTRAL_ANALYSIS_14', validity='FAIL' if issues else 'PASS' if complete else 'INCOMPLETE',
        completeness='PASS' if complete else 'INCOMPLETE', recorded_cells=len(rows), expected_cells=48,
        within_contract_cells=sum(row['within_contract'] is True for row in rows),
        issues=sorted(set(issues)), source_objects=sources, freeze_sha256=sha(root / 'FREEZE.json'),
        charged_s=charged, ceiling_s=1200, pairs=pairs, completed_matrix_pairs=sum(pair['matrix_equal'] is True for pair in pairs),
        completed_witness_pairs=sum(pair['witness_equal'] is True for pair in pairs),
        arithmetic_equivalence=('FAIL' if any(pair['matrix_equal'] is False or pair['witness_equal'] is False or pair['canonical_equal'] is False for pair in pairs)
            else 'PASS' if all(pair['matrix_equal'] is True and pair['witness_equal'] is True and pair['canonical_equal'] is True for pair in pairs) else 'INCOMPLETE'),
        results=[dict(job=name, status=value['status'], error=value['error'], canonical=value['canonical'],
            timings=value['timings'], memory=value['memory'], captured=value['captured']) for name, value in sorted(results.items())],
        nonreturned_or_censored_cells=[dict(job=job['job'], outcome=byrow.get(job['job'], {}).get('outcome', 'UNRECORDED'),
            result_status=byrow.get(job['job'], {}).get('result_status'), wall_s=byrow.get(job['job'], {}).get('wall_s'),
            missing_payload_means_unknown=True) for job in jobs if job['job'] not in byrow
            or byrow[job['job']].get('result_status') != 'RETURNED' or not byrow[job['job']].get('within_contract')],
        note='Exposed same-source construction diagnostic. Missing arithmetic remains unknown; proof and model class unchanged. Timing ratios include observation/setup and do not promote production.')
    atomic_json(root / 'ANALYSIS.json', report)
    lines = ['# Spectral construction diagnostic', '', 'Validity: '+report['validity']+'. Inventory: '+report['completeness']+'. Arithmetic: '+report['arithmetic_equivalence']+'.', '',
        '| Model | Repeat | Matrix equal | Full witness equal | Legacy wall | Integer wall |', '|---|---:|---|---|---:|---:|']
    for pair in pairs:
        lines.append('| '+pair['model']+' | '+str(pair['replicate'])+' | '+str(pair['matrix_equal'])+' | '+str(pair['witness_equal'])+' | '+str(pair['wall_s'][0])+' | '+str(pair['wall_s'][1])+' |')
    lines += ['', report['note'], '', 'Actual phase charge: '+str(charged)+' /1200 seconds.']
    (root / 'REPORT.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({key: report[key] for key in ('validity', 'recorded_cells', 'completed_matrix_pairs', 'completed_witness_pairs', 'charged_s')}), flush=True)
    return 0 if report['validity'] == 'PASS' else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('freeze', 'run', 'cell', 'analyze', 'verify'))
    parser.add_argument('--run-dir', required=True, type=Path)
    parser.add_argument('--source-root', type=Path); parser.add_argument('--source-commit')
    parser.add_argument('--round13-dense', type=Path); parser.add_argument('--job')
    parser.add_argument('--prior-charge-ledger', action='append', default=[], help='Closed receipts in this construction phase only.')
    parser.add_argument('--continue-run', action='store_true')
    args = parser.parse_args(argv); args.run_dir = args.run_dir.expanduser().resolve()
    if args.action == 'freeze' and any(getattr(args, name) is None for name in ('source_root', 'source_commit', 'round13_dense')):
        parser.error('freeze requires one clean full source commit/root and original round13 dense evidence')
    if args.action == 'cell':
        if not args.job: parser.error('cell requires a frozen job')
        return cell(args)
    with base.inherited.exclusive_run(args.run_dir):
        if args.action == 'verify':
            config, _, _ = load(args.run_dir); live_identity(config); return 0
        return globals()[args.action](args)


if __name__ == '__main__':
    raise SystemExit(main())
