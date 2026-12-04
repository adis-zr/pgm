"""Round-24 complete-plan qualification on the unchanged, exposed query ladder."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import zipfile

from benchmarks.external import closeout22 as base
from benchmarks.external import run_query_performance9 as reader
from pgm.model.uai import read_uai

PGM = ('MAIN', 'REVIEW', 'CANDIDATE', 'FORCED_BLOCK', 'FORCED_STRUCTURAL')
DEVELOPMENT = {'Promedus_'+str(i) for i in (12, 14, 18, 19, 24, 33, 36, 37)}
ARCHIVE_SHA = '3a05117fe976289aab9d6c04cae8385f57908ff6ca91b65ac970348fa19b619f'
URL = 'https://www.ics.uci.edu/~dechter/uaicompetition/2022/TuningBenchmarks/MAR.zip'
sha, digest, save = base.sha, base.digest, base.save


def prepare(a):
    if sha(a.archive) != ARCHIVE_SHA: raise ValueError('source archive changed')
    a.out.mkdir(parents=True, exist_ok=False)
    source = zipfile.ZipFile(a.archive)
    models = sorted(n for n in source.namelist() if Path(n).name.startswith('Promedus_') and n.endswith('.uai'))
    if len(models) != 28: raise ValueError('unexpected family inventory')
    tasks = []; audit = []
    for name in models:
        p = a.out/Path(name).name; p.write_bytes(source.read(name))
        ep = Path(str(p)+'.evid'); ep.write_bytes(source.read(name+'.evid'))
        model, binding = read_uai(p)
        variables = [v for v in range(len(model['cards'])) if v not in model['evidence']]
        ordered = sorted(variables, key=lambda v: digest(['promedas23-query', binding['model_sha256'], v]))
        exposures = 'development' if p.stem in DEVELOPMENT else 'transfer'
        item = dict(model_name=p.stem, model=str(p.resolve()), evidence=str(ep.resolve()),
            **binding, source_url=URL, source_member=name, source_archive_sha256=ARCHIVE_SHA,
            panel=exposures, family='Promedas', outer_seconds=8, epsilon='1/200', delta='1/1000000', mode='auto')
        for scope, queries in [('single', [(ordered[0], 1)]),
                               ('eight', [(v, s) for v in ordered[:8] for s in (0, 1)]),
                               ('all', None)]:
            tasks.append(dict(item, name=p.stem+'--'+scope, cohort=scope, queries=queries))
        audit.append(dict(name=p.stem, **binding, variables=len(variables), evidence=len(model['evidence']),
                          panel=exposures, query_order=ordered[:8]))
    # A fixed subset of development models, chosen without inference outcomes.
    contrast_names = sorted(DEVELOPMENT, key=lambda n: digest(['promedas23-contracts', n]))[:4]
    for task in tuple(tasks):
        if task['model_name'] not in contrast_names or task['cohort'] != 'single': continue
        for label, mode, eps, delta in [('exact', 'exact', '1/200', '1/1000000'),
                                      ('tight', 'deterministic', '1/1000', '1/1000000'),
                                      ('loose', 'auto', '1/20', '1/1000000')]:
            tasks.append(dict(task, name=task['name']+'--'+label, cohort='contract-'+label,
                              mode=mode, epsilon=eps, delta=delta))
    save(a.out/'INVENTORY.json', dict(schema='pgm.promedas23-inventory/1', tasks=tasks,
        archive_sha256=ARCHIVE_SHA, source_url=URL, audit=audit,
        exposure='all previously inventoried; transfer means no solver outcome found in recovered reports, not globally unseen',
        evidence_scope='archived conditioned cases; no original full network or clinical evidence reversal'))
    print(json.dumps(dict(models=len(models), tasks=len(tasks), development=sorted(DEVELOPMENT), contracts=contrast_names)))


def freeze(a):
    a.out.mkdir(parents=True, exist_ok=False)
    inv = json.loads(a.inventory.read_text())
    tasks = [t for t in inv['tasks'] if a.panel == 'all' or t['panel'] == a.panel]
    if a.tasks:
        wanted = set(a.tasks.split(',')); tasks = [t for t in tasks if t['name'] in wanted]
        if {t['name'] for t in tasks} != wanted: raise ValueError('unknown task')
    tasks.sort(key=lambda t: digest(['promedas23-order', t['name']]))
    roots = {k: dict(base.source(root), cache=str(cache), natives=base.natives(cache))
             for k, root, cache in [('MAIN', a.main, a.main_cache), ('REVIEW', a.review, a.review_cache),
                                     ('CANDIDATE', a.candidate, a.candidate_cache)]}
    main_sha = '8effacbba4db06de5fc7314fec25067b2b32d274'
    if roots['MAIN']['commit'] != main_sha:
        # The same observational CPU-receipt patch qualified in round 22.
        patch = subprocess.check_output(['git', 'diff', '--binary', main_sha, 'HEAD'], cwd=a.main)
        if hashlib.sha256(patch).hexdigest() != '9f7296fb5679be49a6d5f485ef6173ac17ba26cc0f242bd7a081069615ab47ef':
            raise ValueError('not actual main plus the qualified CPU-only patch')
        roots['MAIN']['logical_main'] = main_sha
        roots['MAIN']['observational_patch_sha256'] = hashlib.sha256(patch).hexdigest()
    if roots['REVIEW']['commit'] != '45dd69cd41a67345e1f4f66208da7379f8cedc42': raise ValueError('wrong review parent')
    qualification = json.loads(a.libdai_qualification.read_text())
    if not qualification['all_ok'] or qualification['binary_sha256'] != sha(a.libdai): raise ValueError('unqualified libDAI')
    jobs = []
    for rep in (1, 2):
        for i, task in enumerate(tasks):
            arms = ['MAIN', 'REVIEW', 'CANDIDATE']
            if (i + rep) % 2: arms.reverse()
            if rep == 1:
                arms += ['FORCED_BLOCK', 'FORCED_STRUCTURAL']
                if not task['cohort'].startswith('contract'): arms += ['LIBDAI_JT', 'LIBDAI_BP']
            seed = int(digest(['promedas23-seed', task['model_sha256'], rep])[:15], 16)
            for arm in arms: jobs.append(dict(id=f'{i:03d}-{arm}-r{rep}', task=i, arm=arm, seed=seed, replicate=rep))
    prior = json.loads(a.prior.read_text())
    cfg = dict(schema='pgm.promedas24-campaign/1', tasks=tasks, jobs=jobs, roots=roots,
        panel=a.panel, inventory=str(a.inventory), inventory_sha256=sha(a.inventory),
        runtime_python=sys.executable, python_sha256=sha(Path(sys.executable).resolve()),
        libdai_binary=str(a.libdai), libdai_sha256=sha(a.libdai), libdai_qualification=qualification,
        budget_s=8, epsilon='1/200', delta='1/1000000', memory_mib=3072,
        protocol=dict(output_validation=prior['protocol']['output_validation'],
            policy_versions={k: 'structural-portfolio-8' if k == 'MAIN' else 'structural-portfolio-13' if k == 'REVIEW' else 'complete-plans-24' for k in PGM}),
        supervisor=str(a.candidate/'benchmarks/external/strict_supervisor.py'), harness_sha256=sha(__file__),
        request_cap_sum_s=sum(tasks[j['task']]['outer_seconds'] for j in jobs))
    save(a.out/'FREEZE.json', cfg)
    print(json.dumps(dict(panel=a.panel, tasks=len(tasks), jobs=len(jobs), maximum_seconds=cfg['request_cap_sum_s'])))


def run(a):
    cfg = json.loads((a.out/'FREEZE.json').read_text()); base.PGM = PGM
    if sha(__file__) != cfg['harness_sha256']: raise ValueError('harness changed')
    for r in cfg['roots'].values():
        if base.source(Path(r['path'])) != {k:r[k] for k in ('path', 'commit', 'tree')}: raise ValueError('source changed')
        if base.natives(Path(r['cache'])) != r['natives']: raise ValueError('native cache changed')
    if sha(cfg['libdai_binary']) != cfg['libdai_sha256']: raise ValueError('libDAI changed')
    ledger = a.out/'CELLS.jsonl'
    if ledger.exists(): raise ValueError('campaign already started; preserve first run')
    ledger.touch()
    for index, job in enumerate(cfg['jobs']):
        task = cfg['tasks'][job['task']]; arm = job['arm']
        for k in ('model', 'evidence'):
            if sha(task[k]) != task[k+'_sha256']: raise ValueError('input changed')
        if sha(task['model']+'.evid') != task['evidence_sha256']: raise ValueError('sidecar changed')
        root = cfg['roots'][arm if arm in ('MAIN', 'REVIEW') else 'CANDIDATE']
        folder = a.out/'cells'/job['id']; folder.mkdir(parents=True)
        env = dict(os.environ, PYTHONPATH=root['path']+'/src:'+root['path'], PGM_NATIVE_CACHE=root['cache'],
                   OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1', NUMEXPR_NUM_THREADS='1')
        cmd = reader.command(cfg, task, 'MAIN_AUTOMATIC' if arm in PGM else arm, job['replicate'], folder, seed=job['seed'])
        if arm.startswith('FORCED_'):
            cmd = [cmd[0], '-m', 'benchmarks.external.force_complete24', '--force-backend', arm[7:].lower(), *cmd[3:]]
        receipts = folder/'RECEIPTS.jsonl'
        sup = [sys.executable, cfg['supervisor'], '--ledger', str(receipts), '--scope', 'promedas24',
               '--job', job['id'], '--timeout', str(task['outer_seconds']), '--mem-gib', '3', '--interval', '.01',
               '--cwd', root['path'], '--stdout', str(folder/'stdout.log'), '--stderr', str(folder/'stderr.log'), '--', *cmd]
        save(folder/'launch.json', dict(command=cmd, supervisor=sup, source=root['commit'], job=job))
        with (folder/'supervisor.log').open('w') as log: subprocess.run(sup, cwd=root['path'], env=env, stdout=log, stderr=log)
        receipt = [json.loads(line) for line in receipts.read_text().splitlines() if json.loads(line).get('kind') == 'RECEIPT'][-1]
        row = base.validate(cfg, task, job, folder, receipt)
        row.update(model_name=task['model_name'], panel=task['panel'])
        with ledger.open('a') as f: f.write(json.dumps(row, allow_nan=False)+'\n'); f.flush(); os.fsync(f.fileno())
        print(json.dumps(dict(done=index+1, total=len(cfg['jobs']), task=task['name'], arm=arm,
            complete=row['complete'], published=row.get('published'), wall_s=row['wall_s'], error=row.get('validation_error'))), flush=True)
    for r in cfg['roots'].values():
        if base.source(Path(r['path'])) != {k:r[k] for k in ('path', 'commit', 'tree')}: raise ValueError('source changed during run')
        if base.natives(Path(r['cache'])) != r['natives']: raise ValueError('native cache changed during run')
    save(a.out/'COMPLETE.json', dict(cells=len(cfg['jobs']), identity_verified=True))
    analyze(a)


def analyze(a):
    cfg = json.loads((a.out/'FREEZE.json').read_text())
    rows = [json.loads(x) for x in (a.out/'CELLS.jsonl').read_text().splitlines()]
    index = {(r['task'], r['replicate'], r['arm']): r for r in rows}
    def coordinates(r):
        p = a.out/'cells'/r['job']/'result.json'
        if not p.exists() or r.get('censored') or r.get('output_valid') is not True: return set()
        d = json.loads(p.read_text())
        return {(x.get('variable', x.get('var')), x['state']) for x in d.get('answers', []) if x.get('lo') is not None}
    groups = {}
    for arm in PGM + ('LIBDAI_JT', 'LIBDAI_BP'):
        selected = [r for r in rows if r['arm'] == arm]
        groups[arm] = dict(cells=len(selected), complete=sum(r['complete'] for r in selected),
            published=sum(r.get('published', 0) for r in selected), wall_s=sum(r['wall_s'] for r in selected),
            faults=sum(r.get('contract_valid') is False or r.get('output_valid') is False for r in selected))
    comparisons = {}
    for arm in ('MAIN', 'REVIEW'):
        gains = []; losses = []; coordinate_losses = []; slow = []; ratios = []
        for (task, rep, which), b in index.items():
            if which != arm: continue
            c = index.get((task, rep, 'CANDIDATE'))
            if c is None: continue
            if c['complete'] and not b['complete']: gains.append([task, rep])
            if b['complete'] and not c['complete']: losses.append([task, rep])
            missing = coordinates(b)-coordinates(c)
            if missing: coordinate_losses.append(dict(task=task, rep=rep, coordinates=sorted(missing)))
            if c['complete'] and b['complete']:
                ratio = c['wall_s']/b['wall_s']; ratios.append(ratio)
                if ratio > 1.25 and c['wall_s']-b['wall_s'] > .1:
                    slow.append(dict(task=task, rep=rep, ratio=ratio, extra_s=c['wall_s']-b['wall_s']))
        comparisons[arm] = dict(gains=gains, losses=losses, coordinate_losses=coordinate_losses, slow_pairs=slow,
            common_complete=len(ratios), median_ratio=statistics.median(ratios) if ratios else None)
    forced = []
    for (task, rep, arm), c in index.items():
        if arm != 'CANDIDATE' or rep != 1: continue
        competitors = [index[task, rep, k] for k in ('FORCED_BLOCK', 'FORCED_STRUCTURAL') if (task, rep, k) in index and index[task, rep, k]['complete']]
        if competitors:
            best = min(competitors, key=lambda r:r['wall_s'])
            forced.append(dict(task=task, auto_complete=c['complete'], best=best['arm'], best_s=best['wall_s'],
                auto_s=c['wall_s'], ratio=c['wall_s']/best['wall_s'] if c['complete'] else None))
    summary = dict(expected_cells=len(cfg['jobs']), recorded_cells=len(rows), groups=groups,
                   comparisons=comparisons, forced_comparisons=forced)
    save(a.out/'SUMMARY.json', summary)
    print(json.dumps({k:v for k,v in summary.items() if k not in ('forced_comparisons', 'comparisons')}))


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('action', choices=('prepare', 'freeze', 'run', 'analyze'))
    p.add_argument('--out', type=Path, required=True)
    for flag in ('archive', 'inventory', 'main', 'review', 'candidate', 'main-cache', 'review-cache',
                 'candidate-cache', 'libdai', 'libdai-qualification', 'prior'):
        p.add_argument('--'+flag, type=Path)
    p.add_argument('--panel', choices=('development', 'transfer', 'all')); p.add_argument('--tasks')
    args = p.parse_args(); globals()[args.action](args)
