#!/usr/bin/env python3
"""Frozen synthetic dense panel; checked model properties, public inference only."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from fractions import Fraction as F
import itertools
import json
import math
from pathlib import Path
import statistics
import sys

if __package__:
    from . import return_boundaries12 as run12
else:
    import return_boundaries12 as run12

inherited, validation = run12.inherited, run12.validation
common, checks = run12.common, run12.checks
sha, atomic_json, git = run12.sha, run12.atomic_json, run12.git
HERE, REPO = Path(__file__).resolve().parent, Path(__file__).resolve().parents[2]
PLAN = HERE/'query_properties13_dense_plan.json'
NOTE = HERE/'query_properties13_dense_plan.md'
HELD = 'd1d6520aff5a3a7e59e799f3e0c7734f784df814'
PGM_ARMS = ('HELD_AUTOMATIC', 'PGM_AUTOMATIC')
ARMS = PGM_ARMS + run12.COMPARATORS
COHORTS = ('all_marginal', 'query')
PANELS = {'generic': 12, 'tiny': 8, 'structural': 4}
EXTRA_SOURCES = ('benchmarks/external/query_properties13_dense.py',
    'benchmarks/external/query_properties13_dense_plan.json',
    'benchmarks/external/query_properties13_dense_plan.md',
    'research/campaigns/hp/dense_gen.py', 'research/bootstrap.py', 'research/paths.py')


def protocol():
    p = json.loads(PLAN.read_text())
    required = dict(schema='PGM_QUERY_PROPERTIES_DENSE_PLAN_13', held_commit=HELD,
        generator_tag='PGM-QUERY-PROPERTIES13-DENSE-v1', tiny_tag='PGM-QUERY-PROPERTIES13-TINY-v1',
        cohorts=dict(all_marginal=24, query=24), panels=PANELS, arms=list(ARMS), replicates=[1, 2],
        comparator_replicates=[1], expected_cells=288, generic_seconds=20, control_seconds=4,
        per_cell_cleanup_reserve_s=2, total_ceiling_s=5000, memory_mib=3072,
        epsilon='1/200', delta='1/1000000')
    if any(p.get(k) != v for k, v in required.items()):
        raise ValueError('Dense protocol differs from executable recipe')
    if p['policy_versions'] != {a: 'structural-portfolio-8' for a in PGM_ARMS}:
        raise ValueError('Policy provenance differs')
    if p['output_validation'] != run12.protocol()['output_validation']:
        raise ValueError('Output rules differ from established validator')
    return p


def decimal(value):
    """Exact terminating decimal for a dyadic; never round through binary64."""
    value = F(value)
    if value < 0:
        raise ValueError('Negative potential')
    denominator = value.denominator
    if denominator & (denominator - 1):
        raise ValueError('Non-dyadic source value')
    bits = denominator.bit_length() - 1
    if not bits:
        return str(value.numerator)
    digits = str(value.numerator * 5**bits).zfill(bits + 1)
    return (digits[:-bits] + '.' + digits[-bits:]).rstrip('0').rstrip('.')


def write_model(path, model):
    lines = ['MARKOV', str(len(model['cards'])), ' '.join(map(str, model['cards'])), str(len(model['factors']))]
    lines += [str(len(f['scope'])) + (' ' + ' '.join(map(str, f['scope'])) if f['scope'] else '') for f in model['factors']]
    for factor in model['factors']:
        lines += [str(len(factor['values'])), ' '.join(decimal(v) for v in factor['values'])]
    evidence = sorted(model.get('evidence', {}).items())
    with path.open('x') as stream:
        stream.write('\n'.join(lines) + '\n')
    with Path(str(path) + '.evid').open('x') as stream:
        stream.write(str(len(evidence)) + ''.join(f' {v} {a}' for v, a in evidence) + '\n')


def read_model(path):
    """Independent standard UAI parser for oracle work; no production imports."""
    tokens = iter(Path(path).read_text().split())
    try:
        if next(tokens) != 'MARKOV':
            raise ValueError('Expected MARKOV')
        n = int(next(tokens)); cards = [int(next(tokens)) for _ in range(n)]
        if n <= 0 or any(c <= 0 for c in cards):
            raise ValueError('Invalid cardinalities')
        nf = int(next(tokens)); scopes = []
        if nf < 0: raise ValueError('Negative factor count')
        for _ in range(nf):
            arity = int(next(tokens))
            if arity < 0: raise ValueError('Negative scope arity')
            scopes.append(tuple([int(next(tokens)) for _ in range(arity)]))
        factors = []
        for scope in scopes:
            if len(set(scope)) != len(scope) or any(v < 0 or v >= n for v in scope):
                raise ValueError('Invalid scope')
            size = int(next(tokens))
            if size != math.prod(cards[v] for v in scope):
                raise ValueError('Wrong table size')
            values = [F(next(tokens)) for _ in range(size)]
            if any(v < 0 for v in values):
                raise ValueError('Negative potential')
            factors.append(dict(scope=scope, values=values))
        if next(tokens, None) is not None:
            raise ValueError('Trailing source tokens')
        ev = iter(Path(str(path) + '.evid').read_text().split())
        count = int(next(ev))
        if count < 0: raise ValueError('Negative evidence count')
        pairs = [(int(next(ev)), int(next(ev))) for _ in range(count)]
        evidence = dict(pairs)
        if len(evidence) != count or next(ev, None) is not None or any(v < 0 or v >= n or a < 0 or a >= cards[v] for v, a in pairs):
            raise ValueError('Invalid evidence')
    except (StopIteration, IndexError) as error:
        raise ValueError('Truncated input') from error
    return dict(cards=cards, factors=factors, evidence=evidence)


def exact_truth(model, limit=1024):
    cards, evidence = model['cards'], model['evidence']
    free = [v for v in range(len(cards)) if v not in evidence]
    size = math.prod(cards[v] for v in free)
    if size > limit:
        raise ValueError('Independent enumeration exceeds frozen state cap')
    sums = {f'{v}:{a}': F(0) for v in free for a in range(cards[v])}; z = F(0)
    for assignment in itertools.product(*(range(cards[v]) for v in free)):
        x = dict(evidence); x.update(zip(free, assignment)); weight = F(1)
        for factor in model['factors']:
            index = 0
            for v in factor['scope']:
                index = index * cards[v] + x[v]
            weight *= factor['values'][index]
        z += weight
        for v in free:
            sums[f'{v}:{x[v]}'] += weight
    return dict(positive_mass=z > 0, normalizer=str(z), enumerated_states=size,
        rows={key: str(value / z) for key, value in sums.items()} if z else {})


def properties(model):
    pairs = [f for f in model['factors'] if len(f['scope']) == 2]
    rank1 = 0
    for f in pairs:
        a, b = (model['cards'][v] for v in f['scope']); t = f['values']
        # Exact vanishing of every 2x2 minor, with a nonzero entry: ordinary rank one.
        rank1 += bool(any(t)) and all(t[i*b+j]*t[k*b+l] == t[i*b+l]*t[k*b+j]
            for i in range(a) for k in range(i+1, a) for j in range(b) for l in range(j+1, b))
    return dict(source='exact serialized model', source_zero_entries=sum(v == 0 for f in model['factors'] for v in f['values']),
        pair_factor_occurrences=len(pairs), rank_one_pair_factors=rank1,
        rank_definition='ordinary matrix rank for each ordered pair-factor table; exact 2x2 minors',
        evidence_variables=len(model['evidence']), population_claim=False)


def structural_models(generator, tag):
    def make(cards, factors, evidence=None):
        return dict(cards=cards, factors=factors, evidence=evidence or {})
    unary = [dict(scope=(i,), values=[F(i+2), F(i+3)]) for i in range(8)]
    edges = list(itertools.combinations(range(8), 2))
    rank1 = unary + [dict(scope=e, values=list(map(F, (2, 3, 4, 6)))) for e in edges]
    equality = unary + [dict(scope=e, values=list(map(F, (1, 0, 0, 2)))) for e in edges]
    conditioned, _ = generator.build(tag + '-evidence', 8, 4, 'clique', F(2))
    conditioned['evidence'] = {v: v % 4 for v in range(6)}
    bipartite = unary + [dict(scope=(i, j), values=list(map(F, (9, 7, 5, 11)))) for i in range(4) for j in range(4, 8)]
    return [('rank1_clique', make([2]*8, rank1)), ('support_clique', make([2]*8, equality)),
        ('conditioned_clique', conditioned), ('binary_bipartite', make([2]*8, bipartite))]


def prepare(args):
    """Run only under the setup supervisor; creates new frozen inputs and exact truth."""
    sys.path.insert(0, str(REPO))
    from research.campaigns.hp import dense_gen as generator
    plan = protocol(); target = args.run_dir/'inputs'
    target.mkdir(parents=True, exist_ok=False)
    models = []
    for panel, sizes, tag in [('generic', ((32, 4), (64, 2), (64, 4)), plan['generator_tag']),
                              ('tiny', ((8, 2), (5, 4)), plan['tiny_tag'])]:
        for (n, card), topology, coupling in itertools.product(sizes, ('er50', 'clique'), (F(1, 2), F(2))):
            model, metadata = generator.build(tag, n, card, topology, coupling)
            name = f'{panel}_n{n}_c{card}_{topology}_' + ('half' if coupling == F(1, 2) else 'two')
            models.append((name, panel, model, dict(metadata, generator_tag=tag,
                generator_seed=generator.seed_of(tag, n, card, topology, coupling))))
    models += [('structural_' + name, 'structural', model, dict(construction=name))
        for name, model in structural_models(generator, plan['tiny_tag'])]
    records = []
    for name, panel, model, metadata in models:
        path = target/(name + '.uai'); write_model(path, model); parsed = read_model(path)
        if parsed != model:
            raise ValueError('Exact serialization changed model:' + name)
        free = [v for v in range(len(parsed['cards'])) if v not in parsed['evidence']]
        selected = min(free, key=lambda v: inherited.digest(['dense13-query-v1', sha(path), v]))
        truth = exact_truth(parsed) if panel != 'generic' else None
        records.append(dict(name=name, panel=panel, model=str(path), evidence=str(path)+'.evid',
            model_relative=str(path.relative_to(args.run_dir)), evidence_relative=str(path.relative_to(args.run_dir))+'.evid',
            model_sha256=sha(path), evidence_sha256=sha(str(path)+'.evid'), selected_variable=selected,
            cards=parsed['cards'], evidence_assignments=sorted(map(list, parsed['evidence'].items())),
            metadata=metadata, properties=properties(parsed), truth=truth))
    if Counter(r['panel'] for r in records) != PANELS:
        raise ValueError('Wrong generated panel')
    atomic_json(args.run_dir/'INPUTS.json', dict(schema='PGM_DENSE_INPUTS_13', models=records))
    return 0


def tasks_from_models(models):
    tasks = {c: [] for c in COHORTS}
    if len({r['name'] for r in models}) != len(models): raise ValueError('Duplicate model name')
    for record in models:
        evidence = dict(record['evidence_assignments'])
        free = [v for v in range(len(record['cards'])) if v not in evidence]
        selected = min(free, key=lambda v: inherited.digest(['dense13-query-v1', record['model_sha256'], v]))
        if selected != record['selected_variable']: raise ValueError('Query variable differs from frozen hash rule')
        full = [[v, a] for v, card in enumerate(record['cards']) if v not in evidence for a in range(card)]
        for cohort in COHORTS:
            coordinates = full if cohort == 'all_marginal' else [[record['selected_variable'], a] for a in range(record['cards'][record['selected_variable']])]
            tasks[cohort].append(dict(record, name=record['name']+('_all' if cohort == 'all_marginal' else '_single'),
                queries=None if cohort == 'all_marginal' else coordinates, requested_coordinates=coordinates,
                requested_variables=sorted({v for v, _ in coordinates}),
                query_sha256=inherited.coordinate_hash(coordinates),
                profile=('all' if cohort == 'all_marginal' else 'single') + ('20' if record['panel'] == 'generic' else '4'),
                outer_seconds=20 if record['panel'] == 'generic' else 4, epsilon='1/200', delta='1/1000000', mode='auto',
                split='synthetic_' + record['panel'], exposure_status='fresh_synthetic_at_freeze'))
    return tasks


def build_jobs(tasks):
    jobs = []
    if set(tasks) != set(COHORTS) or any(len(tasks[c]) != 24 for c in COHORTS):
        raise ValueError('Wrong question inventory')
    for cohort in COHORTS:
        for repeat in (1, 2):
            ordered = sorted(tasks[cohort], key=lambda t: inherited.digest(['dense13-order', cohort, repeat, inherited.input_binding(t)]))
            for task in ordered:
                arms = sorted(PGM_ARMS, key=lambda a: inherited.digest(['dense13-pair', cohort, inherited.input_binding(task), a]))
                if repeat == 2: arms.reverse()
                if repeat == 1: arms += sorted(run12.COMPARATORS, key=lambda a: inherited.digest(['dense13-comparator', task['name'], a]))
                seed = int(inherited.digest(['dense13-seed', task['model_sha256'], task['evidence_sha256'], task['query_sha256'], repeat])[:16], 16) & ((1 << 63)-1)
                for position, arm in enumerate(arms):
                    jobs.append(dict(job=inherited.job_name(task, arm, repeat, cohort), phase='primary', cohort=cohort,
                        task=task['name'], arm=arm, replicate=repeat, seed=seed, pair_id=cohort+'--'+task['name']+'--r'+str(repeat),
                        pair_position=position, schedule_index=len(jobs)))
    if len(jobs) != 288 or len({j['job'] for j in jobs}) != 288:
        raise ValueError('Wrong job matrix')
    return jobs


def source_manifest(root):
    result = run12.source_manifest(root)
    for relative in EXTRA_SOURCES:
        path = Path(root)/relative
        if path.is_file(): result[relative] = sha(path)
    return dict(sorted(result.items()))


def verify_identity(config):
    for key, root in config['roots'].items():
        common.clean_tree(root['path'])
        if git(root['path'], 'rev-parse', 'HEAD') != root['commit'] or source_manifest(root['path']) != root['sources']:
            raise RuntimeError('Source changed:' + key)
        for path, digest in root['natives'].items():
            if sha(path) != digest: raise RuntimeError('Native changed:' + path)
    for key, digest in config['harness_files'].items():
        if sha(HERE/key) != digest: raise RuntimeError('Harness changed:' + key)
    for key, digest in config['normative_documents'].items():
        if sha(REPO/key) != digest: raise RuntimeError('Protocol changed:' + key)
    for pathkey, hashkey in [('runtime_python', 'python_sha256'), ('libdai_binary', 'libdai_sha256'),
                             ('libdai_qualification_path', 'libdai_qualification_sha256')]:
        if sha(config[pathkey]) != config[hashkey]: raise RuntimeError('Runtime changed:' + pathkey)
    for key in ('CC', 'CXX'):
        if sha(config['compilers'][key]) != config['compilers'][key+'_sha256']:
            raise RuntimeError('Compiler changed:' + key)


def config_from_args(args):
    paths = dict(held=Path(args.held_root).resolve(), candidate=Path(args.candidate_root).resolve(), harness=REPO)
    for path in paths.values(): common.clean_tree(path)
    if git(paths['held'], 'rev-parse', 'HEAD') != HELD or git(paths['candidate'], 'rev-parse', 'HEAD') != args.candidate_commit:
        raise ValueError('Wrong held/candidate commit')
    git(paths['candidate'], 'merge-base', '--is-ancestor', HELD, args.candidate_commit)
    roots = {key: dict(path=str(path), commit=git(path, 'rev-parse', 'HEAD'), sources=source_manifest(path),
        native_cache=str(args.run_dir/'setup/native'/key), natives={}) for key, path in paths.items()}
    roots['baseline'] = dict(roots['held'])  # Inherited comparator environment; no extra scored arm.
    binary, qualification = Path(args.libdai).resolve(), Path(args.qualification).resolve()
    record = json.loads(qualification.read_text())
    if record.get('all_ok') is not True or record.get('binary_sha256') != sha(binary):
        raise ValueError('Comparator provenance does not bind binary')
    p = protocol()
    names = set(run12.HARNESS_NAMES) | {Path(x).name for x in EXTRA_SOURCES[:3]}
    return dict(schema='PGM_QUERY_PROPERTIES_DENSE_13', roots=roots, protocol=p,
        runtime_python=str(Path(sys.executable).absolute()), python_sha256=sha(Path(sys.executable).resolve()),
        libdai_binary=str(binary), libdai_sha256=sha(binary), libdai_qualification_path=str(qualification),
        libdai_qualification_sha256=sha(qualification), compilers=checks.resolve_compilers(),
        harness_files={name: sha(HERE/name) for name in names if (HERE/name).is_file()}, input_manifests={},
        normative_documents={str(path.relative_to(REPO)): sha(path) for path in (PLAN, NOTE)},
        budget_s=20, pgm_allowance_s=19.5, memory_mib=3072, epsilon=p['epsilon'], delta=p['delta'], total_ceiling_s=5000)


def setup(args):
    target = args.run_dir/'setup'; state = target/'STATE.json'; finished = target/'SETUP.json'
    if target.exists():
        if not args.continue_run or not state.is_file(): raise RuntimeError('Existing setup requires explicit completed-step continuation')
        config = json.loads(state.read_text())
        if config['roots']['candidate']['commit'] != args.candidate_commit: raise RuntimeError('Setup candidate changed')
        verify_identity(config)
        if finished.exists():
            if json.loads(finished.read_text()).get('smoke_all_valid') is not True: raise RuntimeError('Prior setup failed; never retry')
            return 0
    else:
        config = config_from_args(args); target.mkdir(parents=True); atomic_json(state, config)
    ledger = target/'RECEIPTS.jsonl'
    for key in ('held', 'candidate'):
        folder = target/(key+'_build'); manifest = folder/'NATIVE.json'; job = 'dense13-build-'+key
        if folder.exists():
            receipt = inherited.terminal_receipt(ledger, job)
            if not manifest.is_file() or receipt['outcome'] != 'COMPLETED' or receipt['returncode'] != 0:
                raise RuntimeError('Incomplete/failed prior native step; never retry:' + key)
            config['roots'][key]['natives'] = json.loads(manifest.read_text())
        else:
            if inherited.charged_seconds([ledger]) + 602 > 5000: raise RuntimeError('Setup ceiling')
            folder.mkdir(); verify_identity(config)
            script = ('import pgm.algorithms.structural.cex_executor as C,pgm.algorithms.structural.stream_float as S,'
                'pgm.algorithms.response.heatbath_native as H; p=C.build(); C.load(p); q=S.build(); S._load_verified(q); H.build(); print("built")')
            inherited.supervise_command(config, [config['runtime_python'], '-c', script], job, folder, ledger, 'dense13_setup', 600, key)
            receipt = inherited.terminal_receipt(ledger, job)
            if receipt['outcome'] != 'COMPLETED' or receipt['returncode'] != 0 or receipt.get('cleanup_unresolved') is not False:
                raise RuntimeError('Native build failed:' + key)
            config['roots'][key]['natives'] = common.native_manifest(config, key)
            atomic_json(manifest, config['roots'][key]['natives'])
        if key == 'held': config['roots']['baseline'] = dict(config['roots']['held'])
        verify_identity(config); atomic_json(state, config)
    taskfile = target/'SMOKE_TASK.json'
    if not taskfile.exists(): atomic_json(taskfile, inherited.prepare_setup_task(target))
    task = json.loads(taskfile.read_text()); rows = []
    for arm in ARMS:
        folder = target/(task['name']+'_'+arm)
        job = dict(job=inherited.job_name(task, arm, 1, 'setup'), phase='setup', cohort='setup', task=task['name'], arm=arm,
            replicate=1, seed=inherited.derived_seed(task, 'setup', 1), pair_id='setup', pair_position=len(rows), schedule_index=len(rows))
        if folder.exists():
            if not (folder/'cell.json').is_file(): raise RuntimeError('Unfinished smoke step; never retry')
            row = json.loads((folder/'cell.json').read_text())
            validation.old.check_cell_artifacts(folder, row, faults := [])
            receipt = inherited.terminal_receipt(ledger, job['job'])
            checked = run12.read_cell(config, task, job, folder, receipt, True)
            if faults or checked != row or not checked.get('complete_within_contract'): raise RuntimeError('Prior smoke failed or changed')
        else:
            if inherited.charged_seconds([ledger]) + 22 > 5000: raise RuntimeError('Setup ceiling')
            folder.mkdir(); verify_identity(config); inherited.verify_input(task)
            run12.supervised(config, task, arm, 1, folder, ledger, 'return_boundaries12_setup', job)
            verify_identity(config); inherited.verify_input(task)
            row = run12.read_cell(config, task, job, folder, inherited.terminal_receipt(ledger, job['job']), True)
            atomic_json(folder/'cell.json', row)
        rows.append(row)
    config.update(smoke=rows, smoke_all_valid=all(row['complete_within_contract'] for row in rows))
    atomic_json(finished, config)
    if not config['smoke_all_valid']: raise RuntimeError('Setup smoke failed')
    return 0


def freeze(args):
    root = args.run_dir
    if (root/'FREEZE.json').exists():
        if not args.continue_run: raise RuntimeError('Freeze is immutable')
        config = json.loads((root/'FREEZE.json').read_text()); verify_identity(config); load_jobs(root, config); return 0
    config = json.loads((root/'setup/SETUP.json').read_text()); verify_identity(config)
    if config.get('smoke_all_valid') is not True: raise RuntimeError('Setup not qualified')
    folder, ledger = root/'setup/prepare', root/'setup/RECEIPTS.jsonl'
    if folder.exists():
        if not args.continue_run: raise RuntimeError('Preparation already attempted')
    else:
        if inherited.charged_seconds([ledger]) + 182 > 5000: raise RuntimeError('Preparation ceiling')
        folder.mkdir()
        inherited.supervise_command(config, [config['runtime_python'], str(Path(__file__).resolve()), 'prepare', '--run-dir', str(root)],
            'dense13-prepare', folder, ledger, 'dense13_prepare', 180, 'candidate')
    receipt = inherited.terminal_receipt(ledger, 'dense13-prepare')
    if receipt['outcome'] != 'COMPLETED' or receipt['returncode'] != 0 or receipt.get('cleanup_unresolved') is not False:
        raise RuntimeError('Preparation failed or incomplete; never retry')
    models = json.loads((root/'INPUTS.json').read_text())['models']; tasks = tasks_from_models(models)
    for values in tasks.values():
        for task in values: inherited.verify_input(task)
    jobs = build_jobs(tasks)
    config.update(tasks_by_cohort=tasks, expected_cells=288, arms=list(ARMS), replicates=[1, 2], comparator_replicates=[1],
        inputs_sha256=sha(root/'INPUTS.json'), setup_sha256=sha(root/'setup/SETUP.json'),
        setup_receipts=dict(path='setup/RECEIPTS.jsonl', sha256=sha(ledger)),
        pre_scoring_charged_s=inherited.charged_seconds([ledger]))
    if (root/'JOBS.json').exists():
        if json.loads((root/'JOBS.json').read_text()) != dict(schema='PGM_DENSE_JOBS_13', jobs=jobs): raise RuntimeError('Existing jobs differ')
    else: atomic_json(root/'JOBS.json', dict(schema='PGM_DENSE_JOBS_13', jobs=jobs))
    config['jobs_sha256'] = sha(root/'JOBS.json')
    if (root/'artifacts').exists(): raise RuntimeError('Interrupted archive freeze requires adjudication')
    common.archive_native_artifacts(config, root); verify_identity(config)
    atomic_json(root/'FREEZE.json', config)
    print(json.dumps(dict(frozen=True, cells=288, models=24, pre_scoring_s=config['pre_scoring_charged_s'])), flush=True)
    return 0


def load_jobs(root, config):
    if config.get('protocol') != protocol() or config.get('schema') != 'PGM_QUERY_PROPERTIES_DENSE_13': raise ValueError('Wrong dense freeze')
    if sha(root/'JOBS.json') != config['jobs_sha256'] or sha(root/'INPUTS.json') != config['inputs_sha256']: raise ValueError('Frozen matrix/input manifest changed')
    models = json.loads((root/'INPUTS.json').read_text())
    if models.get('schema') != 'PGM_DENSE_INPUTS_13' or Counter(m['panel'] for m in models['models']) != PANELS:
        raise ValueError('Wrong frozen model inventory')
    if tasks_from_models(models['models']) != config['tasks_by_cohort']:
        raise ValueError('Frozen questions differ from model manifest and query recipe')
    payload = json.loads((root/'JOBS.json').read_text()); expected = build_jobs(config['tasks_by_cohort'])
    if payload != dict(schema='PGM_DENSE_JOBS_13', jobs=expected): raise ValueError('Jobs differ from frozen recipe')
    return expected


def run(args):
    root = args.run_dir; config = json.loads((root/'FREEZE.json').read_text()); verify_identity(config); jobs = load_jobs(root, config)
    if str(Path(sys.executable).absolute()) != config['runtime_python']: raise RuntimeError('Wrong runtime interpreter')
    ledger = root/'RECEIPTS.jsonl'; existing = [json.loads(p.read_text()) for p in (root/'runs').glob('*/cell.json')]
    receipts = checks.receipts(ledger)
    if (existing or receipts) and not args.continue_run: raise RuntimeError('Existing run requires explicit continuation')
    inherited.check_execution_prefix(jobs, [r['job'] for r in existing], receipts)
    tasks = {(c, t['name']): t for c, values in config['tasks_by_cohort'].items() for t in values}; count = 0
    for job in jobs:
        folder = root/'runs'/job['job']; task = tasks[job['cohort'], job['task']]
        if (folder/'cell.json').exists():
            row = json.loads((folder/'cell.json').read_text()); receipt = inherited.terminal_receipt(ledger, job['job'])
            validation.old.check_cell_artifacts(folder, row, faults := [])
            if faults or inherited.check_job_inventory(config, [job], [row]) or row.get('receipt_jid') != receipt['jid'] or not row.get('identity_ok'):
                raise RuntimeError('Prior cell changed:' + job['job'])
            continue
        if folder.exists() or any(r.get('job') == job['job'] for r in checks.receipts(ledger)):
            raise RuntimeError('Unfinished prior launch; never retry:' + job['job'])
        verify_identity(config); inherited.verify_input(task)
        charged = inherited.charged_seconds([ledger, root/'setup/RECEIPTS.jsonl'])
        if charged + task['outer_seconds'] + 2 > 5000:
            atomic_json(root/'BUDGET_STOP.json', dict(status='INCOMPLETE', charged_s=charged, next_job=job['job'])); return 2
        folder.mkdir(parents=True)
        run12.supervised(config, task, job['arm'], job['replicate'], folder, ledger, 'return_boundaries12_'+job['cohort'], job)
        receipt = inherited.terminal_receipt(ledger, job['job']); error = None
        try: verify_identity(config); inherited.verify_input(task)
        except (OSError, ValueError, RuntimeError) as exc: error = repr(exc)
        row = run12.read_cell(config, task, job, folder, receipt, error is None)
        row.update(panel=task['panel'], split='synthetic_'+task['panel'])
        if error: row['identity_error'] = error
        atomic_json(folder/'cell.json', row)
        print(json.dumps({k: row.get(k) for k in ('job', 'complete_within_contract', 'published', 'wall_s', 'validation_error')}), flush=True)
        if error: raise RuntimeError('Identity changed; stopping')
        count += 1
        if args.max_cells and count >= args.max_cells: return 0
    return 0


def relocated(task, root):
    result = dict(task)
    for key in ('model', 'evidence'):
        relative = task[key+'_relative']
        if not validation._safe_relative(relative): raise ValueError('Unsafe input path')
        path = (root/relative).resolve()
        if not path.is_relative_to(root.resolve()): raise ValueError('Input escapes evidence directory')
        result[key] = str(path)
    return result


def charge_audit(receipts, ceiling=5000):
    """Check every prospective reservation in ledger order, including setup."""
    total, faults = 0., []
    for receipt in receipts:
        wall, outer = receipt.get('wall_s'), receipt.get('timeout_s')
        if type(wall) not in (int, float) or not math.isfinite(wall) or wall < 0:
            faults.append('Invalid receipt charge'); continue
        if type(outer) not in (int, float) or not math.isfinite(outer) or outer <= 0:
            faults.append('Invalid receipt allowance')
        elif total + outer + 2 > ceiling:
            faults.append('Prospective compute admission exceeded:' + str(receipt.get('job')))
        total += wall
    if total > ceiling: faults.append('Compute ceiling exceeded')
    return total, faults


def analyze(args):
    root = args.run_dir; config = json.loads((root/'FREEZE.json').read_text()); jobs = load_jobs(root, config); issues = []
    archive = run12.identity.archived_identity(root, config, issues)
    for name, digest in config['harness_files'].items():
        if sha(HERE/name) != digest: issues.append('Analyzer/harness changed:' + name)
    for name, digest in config['normative_documents'].items():
        if sha(REPO/name) != digest: issues.append('Normative document changed:' + name)
    if config['roots']['held']['commit'] != HELD or config['roots']['baseline']['commit'] != HELD: issues.append('Held identity changed')
    if sha(root/'setup/SETUP.json') != config['setup_sha256'] or sha(root/'setup/RECEIPTS.jsonl') != config['setup_receipts']['sha256']: issues.append('Setup changed')
    rows = [json.loads(p.read_text()) for p in sorted((root/'runs').glob('*/cell.json'))]
    inventory_faults = inherited.check_job_inventory(config, jobs, rows)
    missing_cells = [value.removeprefix('Missing cell:') for value in inventory_faults if value.startswith('Missing cell:')]
    issues += [value for value in inventory_faults if not value.startswith('Missing cell:')]
    events = [json.loads(line) for line in (root/'RECEIPTS.jsonl').read_text().splitlines() if line.strip()] if (root/'RECEIPTS.jsonl').exists() else []
    issues += validation.validate_execution_order(jobs, events)
    receipts = checks.receipts(root/'RECEIPTS.jsonl'); byreceipt = defaultdict(list); starts = defaultdict(list)
    for event in events:
        if event.get('kind') == 'START': starts[event.get('job')].append(event)
    for receipt in receipts: byreceipt[receipt['job']].append(receipt)
    all_receipts = checks.receipts(root/'setup/RECEIPTS.jsonl') + receipts
    if len({r.get('jid') for r in all_receipts}) != len(all_receipts): issues.append('Duplicate receipt identity')
    total, charge_faults = charge_audit(all_receipts); issues += charge_faults
    if config['total_ceiling_s'] != 5000: issues.append('Compute ceiling changed')
    byjob = {j['job']: j for j in jobs}; tasks = {(c, t['name']): t for c, ts in config['tasks_by_cohort'].items() for t in ts}
    metrics, recomputed, pubs_all, refs, truths = {}, [], {}, {}, {}
    checked_models = set()
    for task in tasks.values():
        local = relocated(task, root); inherited.verify_input(local)
        if task['model_sha256'] in checked_models: continue
        checked_models.add(task['model_sha256']); parsed = read_model(local['model'])
        if properties(parsed) != task['properties']: issues.append('Exact model property disclosure differs:' + task['name'])
        if task['panel'] != 'generic':
            truth = exact_truth(parsed)
            if truth != task['truth']: issues.append('Independent truth differs:' + task['name'])
            truths[task['model_sha256']] = truth['rows']
    for row in rows:
        job = byjob.get(row.get('job'))
        if job is None or len(byreceipt[job['job']]) != 1 or len(starts[job['job']]) != 1:
            issues.append('Unplanned/duplicate/missing receipt:' + str(row.get('job'))); continue
        receipt = byreceipt[job['job']][0]; original = tasks[job['cohort'], job['task']]; task = relocated(original, root)
        folder = root/'runs'/job['job']; launch = json.loads((folder/'launch.json').read_text())
        issues += [x+':'+job['job'] for x in run12.receipt_binding_faults(config, original, job, receipt, starts[job['job']][0], launch)]
        fault = validation.receipt_outcome_fault(receipt, job['arm'])
        if fault: issues.append(fault+':'+job['job'])
        if receipt.get('cleanup_unresolved') is not False or receipt.get('group_empty_at_receipt') is not True or receipt.get('nested_groups_live_at_receipt') != 0:
            issues.append('Unresolved cleanup:' + job['job'])
        validation.old.check_cell_artifacts(folder, row, issues)
        if any(row.get(k) is not True for k in ('identity_before_ok', 'identity_after_ok', 'identity_ok')): issues.append('Identity failure:' + job['job'])
        checked = run12.read_cell(config, task, job, folder, receipt, row.get('identity_ok') is True)
        for key in ('output_valid', 'contract_valid', 'all_queries_returned', 'complete_within_contract', 'published', 'K', 'wall_s', 'artifact_sha256', 'computation_records'):
            if checked.get(key) != row.get(key): issues.append('Recomputed cell differs:' + job['job']+':'+key)
        if (not checked.get('output_valid') or not checked.get('contract_valid')) and not checked.get('censored_output'):
            issues.append('Invalid output:' + job['job']+':'+str(checked.get('validation_error') or checked.get('contract_faults')))
        checked['panel'] = original['panel']; recomputed.append(checked)
        if job['arm'] in PGM_ARMS:
            pubs = checked.get('published_rows') or {}; cards, evidence = checks.metadata(task)
            if validation.prior.partial_simplex_faults(pubs, cards, evidence): issues.append('Partial simplex fault:' + job['job'])
            pubs_all[(task['model_sha256']+':'+task['evidence_sha256'], job['cohort']+':'+job['task']+':'+job['arm'], job['replicate'])] = pubs
            metrics[job['job']] = validation.metric_record(task, checked, pubs, receipt['wall_s'])
            truth = truths.get(task['model_sha256'])
            if truth:
                for key, value in pubs.items():
                    if not F(value['lo']) <= F(truth[key]) <= F(value['hi']): issues.append('Exact oracle conflict:' + job['job']+':'+key)
        elif checked.get('complete_within_contract'):
            refs[job['cohort'], job['task'], job['arm']] = checks.read_mar(folder/'output.MAR', task)
    deterministic, pac = validation.prior.interval_conflicts(pubs_all)
    if deterministic or pac: issues.append('Cross-run interval conflict')
    jt_compared, jt_outside, point_errors = 0, 0, []
    for row in recomputed:
        reference = refs.get((row['cohort'], row['task'], 'LIBDAI_JT'))
        task = relocated(tasks[row['cohort'], row['task']], root)
        if row['arm'] in PGM_ARMS and reference:
            for key, value in (row.get('published_rows') or {}).items():
                coordinate = tuple(map(int, key.split(':')))
                if coordinate in reference:
                    jt_compared += 1; p = F(str(reference[coordinate]))
                    jt_outside += max(F(value['lo'])-p, p-F(value['hi']), F(0)) > validation.prior.ALLOWANCE
        elif row['arm'] in run12.COMPARATORS and row.get('complete_within_contract'):
            points = refs[row['cohort'], row['task'], row['arm']]; truth = truths.get(task['model_sha256'])
            reference_truth = {tuple(map(int, k.split(':'))): F(v) for k, v in truth.items()} if truth else reference
            if reference_truth:
                requested = inherited.requested_coordinates(task)
                error = max((abs(F(str(points[k]))-F(str(v))) for k, v in reference_truth.items() if k in points and k in requested), default=F(0))
                point_errors.append(dict(job=row['job'], reference='exact rational truth' if truth else 'JT floating comparator',
                    requested_coordinates=len(requested), max_absolute_error=str(error), converged=row.get('converged_within_contract')))
                if truth and row['arm'] == 'LIBDAI_JT' and error > validation.prior.ALLOWANCE: issues.append('JT exact-oracle disagreement:' + row['job'])
    if jt_outside: issues.append('PGM/JT disagreement')
    summaries, paired = {}, {}
    for cohort in COHORTS:
        paired[cohort] = validation.paired_metrics(jobs, metrics, cohort, baseline='HELD_AUTOMATIC')
        for panel in PANELS:
            selected = [r for r in recomputed if r['cohort'] == cohort and r['panel'] == panel]
            pairs = [p for p in paired[cohort] if tasks[cohort, p['task']]['panel'] == panel]
            arms = {arm: dict(cells=sum(r['arm'] == arm for r in selected), complete=sum(r['arm'] == arm and r.get('complete_within_contract') for r in selected),
                published=sum(r.get('published', 0) or 0 for r in selected if r['arm'] == arm)) for arm in ARMS}
            ratios = []
            for reference_arm in ('HELD_AUTOMATIC', *run12.COMPARATORS):
                index = {(r['task'], r['replicate']): r for r in selected if r['arm'] == reference_arm}
                values = [r['wall_s']/index[r['task'], r['replicate']]['wall_s'] for r in selected if r['arm'] == 'PGM_AUTOMATIC' and r.get('complete_within_contract')
                    and (r['task'], r['replicate']) in index and index[r['task'], r['replicate']].get('complete_within_contract') and index[r['task'], r['replicate']]['wall_s'] > 0]
                ratios.append(dict(reference=reference_arm, mutual_completions=len(values), median_wall_ratio=statistics.median(values) if values else None))
            summaries[cohort+'/'+panel] = dict(arms=arms, paired_contracts=len(pairs),
                coordinate_gains=sum(len(p['coordinate_gains']) for p in pairs), coordinate_losses=sum(len(p['coordinate_losses']) for p in pairs),
                variable_gains=sum(len(p['variable_gains']) for p in pairs), variable_losses=sum(len(p['variable_losses']) for p in pairs), costs=ratios)
    complete = len(rows) == len(receipts) == len(jobs) == 288
    result = dict(schema='PGM_DENSE_ANALYSIS_13', validity='FAIL' if issues else 'PASS' if complete else 'INCOMPLETE',
        completeness='PASS' if complete else 'INCOMPLETE', recorded_cells=len(rows), expected_cells=288, issues=sorted(set(issues)),
        missing_cells=missing_cells,
        freeze_sha256=sha(root/'FREEZE.json'), archive_identity=archive, charged_s=total, ceiling_s=5000, panels=summaries,
        pairs=paired, exact_oracle_models=len(truths), jt_coordinates_compared=jt_compared, jt_outside_allowance=jt_outside,
        comparator_point_errors=point_errors, deterministic_conflicts=deterministic, pac_conflicts=pac,
        computation_execution=[dict(job=r['job'], programs=r['computation_records']) for r in recomputed if r.get('computation_records')],
        return_diagnostics=[dict(job=r['job'], **r['return_diagnostic']) for r in recomputed if r.get('return_diagnostic')],
        censored=[dict(job=r['job'], outcome=r['receipt_outcome']) for r in recomputed if r.get('censored_output') or r.get('resource_nonanswer')],
        note=protocol()['interpretation'], statistical_decision=None, release='REVIEW_REQUIRED')
    atomic_json(root/'ANALYSIS.json', result)
    lines = ['# Dense query/property panel', '', 'Validity: '+result['validity']+'. Inventory: '+result['completeness']+'.', '',
        '| Questions / panel | Held complete | Candidate complete | JT complete | BP point outputs | Coordinate gains / losses |', '|---|---:|---:|---:|---:|---:|']
    for key, summary in summaries.items():
        lines.append('| '+key+' | '+' | '.join(str(summary['arms'][a]['complete'])+'/'+str(summary['arms'][a]['cells']) for a in ARMS)+
            ' | '+str(summary['coordinate_gains'])+' / '+str(summary['coordinate_losses'])+' |')
    lines += ['', 'Independent exact-oracle models: '+str(len(truths))+'. Charged setup/preparation/inference: '+format(total, '.3f')+' seconds.',
        '', result['note'], 'JT/BP perform full MAR before query cropping. BP points/convergence are not certified answers.',
        'All failures remain counted. Matched successful runtimes and every partial loss are retained in ANALYSIS.json.']
    (root/'REPORT.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(validity=result['validity'], cells=len(rows), issues=len(result['issues']), charged_s=total)), flush=True)
    return 0 if result['validity'] == 'PASS' else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('setup', 'prepare', 'freeze', 'run', 'analyze', 'verify'))
    parser.add_argument('--run-dir', required=True, type=Path)
    for name in ('held-root', 'candidate-root', 'candidate-commit', 'libdai', 'qualification'): parser.add_argument('--'+name)
    parser.add_argument('--continue-run', action='store_true'); parser.add_argument('--max-cells', type=int)
    args = parser.parse_args(argv); args.run_dir = args.run_dir.expanduser().resolve()
    if args.max_cells is not None and args.max_cells <= 0: parser.error('--max-cells must be positive')
    if args.action == 'setup' and any(getattr(args, k) is None for k in ('held_root', 'candidate_root', 'candidate_commit', 'libdai', 'qualification')):
        parser.error('setup requires roots, candidate commit and comparator paths')
    if args.action == 'prepare': return prepare(args)  # Parent freeze owns the exclusive lock.
    with inherited.exclusive_run(args.run_dir):
        if args.action == 'verify':
            config = json.loads((args.run_dir/'FREEZE.json').read_text()); verify_identity(config); load_jobs(args.run_dir, config)
            for values in config['tasks_by_cohort'].values():
                for task in values: inherited.verify_input(task)
            return 0
        return globals()[args.action](args)


if __name__ == '__main__':
    raise SystemExit(main())
