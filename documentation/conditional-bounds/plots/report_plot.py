#!/usr/bin/env python3
"""Descriptive plots for the completed conditional-envelope query campaign.

No inference runs, analyzer mutations, gates or thresholds are introduced.
Usage: python report_plot.py --query-run QUERY_DIR --output-dir REPORT_DIR
Requires the frozen query analysis to be complete and valid before reading cells.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys

ARMS = ('BASE_AUTOMATIC', 'PGM_AUTOMATIC', 'PGM_HULL')
TITLES = {'BASE_AUTOMATIC': 'Published automatic baseline',
          'PGM_AUTOMATIC': 'Automatic + conditional refinement',
          'PGM_HULL': 'Ablation: conditional hull only'}
PROFILES = ('single8', 'small8', 'all8', 'single2',
            'single8_loose', 'single8_deterministic')
PROFILE_LABELS = ('1 variable\n8 seconds', '5 variables\n8 seconds',
                  'All variables\n8 seconds', '1 variable\n2 seconds',
                  '1 variable\nloose error', '1 variable\nzero PAC risk')


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def producer_label(analysis, name, arm, repeat, delivered):
    if not delivered:
        return '—'
    job = f'{name}__{arm}__r{repeat}'
    provenance = analysis.get('publication_provenance', {}).get(job) or {}
    work = analysis.get('work_and_decisions', {}).get(job) or {}
    attempts = {item.get('attempt'): item for item in work.get('attempt_mechanisms', [])}
    labels = set()
    for source in provenance.get('producer_counts', []):
        if source.get('published', 0) <= 0:
            continue
        backend = source.get('backend')
        mechanism = (attempts.get(source.get('attempt')) or {}).get('mechanism') or {}
        if mechanism.get('route') == 'conditional_bounds':
            construction = mechanism.get('conditional_bounds') or {}
            updates = (construction.get('stats') or {}).get('conditional_neighbor_updates')
            if construction.get('max_passes') == 0:
                labels.add('hull')
            elif type(updates) is int and updates > 0:
                labels.add('refined')
            else:
                labels.add('bounds')
        elif backend == 'structural':
            labels.add('structural')
        elif backend in ('block', 'quotient', 'response', 'evidence'):
            labels.add(backend)
        else:
            labels.add('unclassified')
    if not labels:
        return 'unclassified'
    return next(iter(labels)) if len(labels) == 1 else 'mixed'


def load_plot_data(run):
    analysis_path = run / 'ANALYSIS.json'
    freeze_path = run / 'FREEZE.json'
    analysis = read_json(analysis_path)
    if (analysis.get('schema') != 'PGM_CONDITIONAL_BOUNDS_ANALYSIS_6'
            or analysis.get('cohort') != 'query'):
        raise ValueError('Expected conditional round-6 query analysis')
    if (analysis.get('completeness') != 'PASS' or analysis.get('validity') != 'PASS'
            or analysis.get('recorded_cells') != 360 or analysis.get('terminal_receipts') != 360
            or analysis.get('expected_cells') != 360):
        raise ValueError('Plot only after the 360-cell query cohort is complete and valid')
    if analysis.get('freeze_sha256') != digest(freeze_path):
        raise ValueError('Analysis is not bound to this frozen query campaign')
    freeze = read_json(freeze_path)
    if freeze.get('schema') != 'PGM_CONDITIONAL_BOUNDS_6' or freeze.get('arms') != list(ARMS):
        raise ValueError('Unexpected frozen query arms/schema')
    repeats = freeze['replicates']
    if repeats != [1, 2]:
        raise ValueError('Expected exactly the two frozen repetitions')
    tasks = {task['name']: task for task in freeze['tasks']}
    if len(tasks) != 60:
        raise ValueError('Expected all 60 frozen query contracts')
    by_contract = {}
    for task in tasks.values():
        key = (task['original_task'], task['profile'])
        if key in by_contract:
            raise ValueError('Duplicate model/profile')
        by_contract[key] = task
    models = sorted({task['original_task'] for task in tasks.values()})
    if len(models) != 10 or set(by_contract) != {(m, p) for m in models for p in PROFILES}:
        raise ValueError('Expected the full 10-model by 6-contract grid')

    # These are accepted/delivered counts from the independent frozen analyzer,
    # not unchecked raw worker counts or rows from expired/censored attempts.
    observations = {}
    progress = analysis['distribution_progress']
    for comparison_name in ('baseline_comparison', 'hull_comparison'):
        comparison = progress[comparison_name]
        for row in comparison['per_repeat']:
            for side in ('candidate', 'baseline'):
                arm = row[side]
                key = (row['task'], arm, row['replicate'])
                observed = dict(coordinates=row[side + '_coordinates'],
                                complete_variables=row[side + '_complete_variables'])
                if key in observations and observations[key] != observed:
                    raise ValueError('Two analyzer views disagree on delivered coverage')
                observations[key] = observed
    if set(observations) != {(name, arm, rep) for name in tasks for arm in ARMS for rep in repeats}:
        raise ValueError('Missing or extra analyzed coverage records')
    entries = []
    for model in models:
        for profile in PROFILES:
            task = by_contract[model, profile]
            requested = len(task['requested_coordinates'])
            if requested <= 0:
                raise ValueError('An empty query cannot enter this heatmap')
            for arm in ARMS:
                per_repeat = []
                for repeat in repeats:
                    obs = observations[task['name'], arm, repeat]
                    count = obs['coordinates']
                    if type(count) is not int or not 0 <= count <= requested:
                        raise ValueError('Invalid delivered coordinate count')
                    per_repeat.append(dict(replicate=repeat, delivered_coordinates=count,
                        complete_original_variables=obs['complete_variables'],
                        producer=producer_label(analysis, task['name'], arm, repeat, count)))
                labels = {item['producer'] for item in per_repeat}
                minimum = min(item['delivered_coordinates'] for item in per_repeat)
                complete = task['name'] in analysis['complete_both'][arm]
                if complete and minimum != requested:
                    raise ValueError('A claimed full-query completion has incomplete delivered coverage')
                entries.append(dict(model=model, profile=profile, task=task['name'], arm=arm,
                    requested_coordinates=requested, requested_variables=task['requested_variables'],
                    epsilon=task['epsilon'], delta=task['delta'], mode=task['mode'],
                    outer_seconds=task['outer_seconds'], model_sha256=task['model_sha256'],
                    evidence_sha256=task['evidence_sha256'], query_sha256=task['query_sha256'],
                    minimum_delivered_coordinates=minimum,
                    minimum_delivered_fraction=minimum / requested,
                    minimum_complete_variable_count=min(len(item['complete_original_variables']) for item in per_repeat),
                    complete_both_repeats=complete,
                    producer=next(iter(labels)) if len(labels) == 1 else 'varies',
                    repetitions=per_repeat))
    data = dict(schema='PGM_CONDITIONAL_QUERY_HEATMAP_6',
        analysis_sha256=digest(analysis_path), freeze_sha256=digest(freeze_path),
        script_sha256=digest(__file__), models=models, profiles=list(PROFILES), arms=list(ARMS),
        source_commits={key: value['commit'] for key, value in freeze['roots'].items()},
        validity=analysis['validity'], release=analysis['release'],
        mechanism=analysis.get('query_analysis'), entries=entries,
        definitions=dict(color='Minimum accepted/delivered coordinate fraction across the two repetitions; no interpolation.',
            marker='Black dot means full requested query completed within contract in both repetitions.',
            variables='A complete original variable requires all its states, counted separately from coordinates.',
            producer='Producing attempt from the frozen analyzer, never the last attempted backend; varies means repetitions differ.'),
        limitations=['All models and contracts are exposed; this is descriptive regression evidence.',
            'Minimum coordinate count does not assert that the same coordinate subset appeared in both repetitions; exact per-coordinate preservation is separately gated by the frozen analyzer.',
            'Independent requests are not checkpoints of one trajectory.',
            'A partial coordinate gain is not a complete-variable or complete-query gain.',
            'No libDAI query-latency comparison is made.'])
    return data, freeze


def plot(data, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.colors import LinearSegmentedColormap, Normalize
    from matplotlib.patches import Rectangle

    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                         'axes.titleweight': 'bold', 'savefig.facecolor': 'white'})
    models, profiles = data['models'], data['profiles']
    values = {(entry['model'], entry['profile'], entry['arm']): entry for entry in data['entries']}
    cmap = LinearSegmentedColormap.from_list('certified_coverage', ['#f2f4f7', '#97c7cd', '#1e756e'])
    norm = Normalize(vmin=0, vmax=1)
    fig, axes = plt.subplots(1, 3, figsize=(19.5, 10.1), sharey=True)
    fig.subplots_adjust(left=.17, right=.985, top=.78, bottom=.19, wspace=.12)
    for ax, arm in zip(axes, ARMS):
        matrix = np.array([[values[model, profile, arm]['minimum_delivered_fraction'] for profile in profiles]
                           for model in models])
        im = ax.imshow(matrix, cmap=cmap, norm=norm, aspect='auto', interpolation='none')
        total = sum(values[model, profile, arm]['complete_both_repeats'] for model in models for profile in profiles)
        ax.set_title(TITLES[arm] + f'\n{total}/60 queries complete in both repeats', fontsize=11, pad=18)
        ax.set_xticks(range(len(profiles)), PROFILE_LABELS, fontsize=8.5)
        ax.tick_params(top=True, labeltop=True, bottom=False, labelbottom=False, length=0, pad=8)
        ax.set_yticks(range(len(models)), models, fontsize=9)
        ax.tick_params(axis='y', pad=10)
        ax.set_xticks(np.arange(-.5, len(profiles), 1), minor=True)
        ax.set_yticks(np.arange(-.5, len(models), 1), minor=True)
        ax.grid(which='minor', color='white', linewidth=2)
        ax.tick_params(which='minor', bottom=False, left=False)
        for spine in ax.spines.values():
            spine.set_visible(False)
        for i, model in enumerate(models):
            for j, profile in enumerate(profiles):
                entry = values[model, profile, arm]
                fraction = entry['minimum_delivered_fraction']
                # Exact count retains the denominator where rounding would imply 0 or 100%.
                label = '100%' if fraction == 1 else '0%' if fraction == 0 else f'{100*fraction:.1f}%'
                if 0 < fraction < 1 and (label == '100.0%' or label == '0.0%'):
                    label = f"{entry['minimum_delivered_coordinates']}/{entry['requested_coordinates']}"
                text_color = 'white' if fraction >= .65 else '#24343e'
                ax.text(j, i-.10, label, ha='center', va='center', fontsize=10, color=text_color, fontweight='bold')
                if fraction:
                    ax.text(j, i+.19, entry['producer'], ha='center', va='center', fontsize=6.9, color=text_color)
                if entry['complete_both_repeats']:
                    ax.plot(j+.34, i-.33, 'o', color='#111827', markersize=3.7,
                            markeredgecolor='white', markeredgewidth=.5)
                if arm == 'PGM_AUTOMATIC':
                    base = values[model, profile, 'BASE_AUTOMATIC']
                    if entry['complete_both_repeats'] and not base['complete_both_repeats']:
                        ax.add_patch(Rectangle((j-.46, i-.46), .92, .92, fill=False, linewidth=1.8, edgecolor='#f6b44f'))
    fig.suptitle('What can the same automatic engine certify as the question changes?', x=.17, y=.965,
                 ha='left', fontsize=20, fontweight='bold', color='#172a35')
    fig.text(.17, .923, 'Same 60 exposed query contracts · same host · two repetitions · minimum certified coverage shown',
             ha='left', fontsize=11, color='#52616b')
    fig.text(.17, .891, 'The ablation keeps the public question, error target and prospective risk unchanged.',
             ha='left', fontsize=10, color='#52616b')
    bar_ax = fig.add_axes([.17, .118, .27, .019])
    colorbar = fig.colorbar(im, cax=bar_ax, orientation='horizontal', ticks=[0, .25, .5, .75, 1])
    colorbar.ax.set_xticklabels(['0%', '25%', '50%', '75%', '100%'])
    colorbar.outline.set_visible(False)
    fig.text(.17, .158, 'Minimum delivered coordinate coverage', fontsize=9.5, color='#344550')
    fig.text(.48, .132, '●  Full query completed in both repeats', fontsize=10, color='#24343e')
    fig.text(.48, .106, 'Gold outline: candidate completes both; baseline does not complete both.', fontsize=9.5, color='#52616b')
    fig.text(.17, .065, 'Default ε = 0.005; loose ε = 0.05. Default δ = 10⁻⁶; zero PAC risk uses δ = 0 and deterministic mode. All requests use 3 GiB.',
             fontsize=9, color='#52616b')
    fig.text(.17, .038, 'Partial coordinates are not complete marginal distributions. Counts use valid delivered rows; failed, expired and censored outputs contribute zero.',
             fontsize=9, color='#52616b')
    for extension in ('png', 'pdf'):
        options = dict(dpi=180, bbox_inches='tight')
        if extension == 'pdf':
            options['metadata'] = dict(Title='Conditional-envelope query coverage', Author='PGM experiment report',
                                       CreationDate=None, ModDate=None)
        fig.savefig(output / ('QUERY_COVERAGE.'+extension), **options)
    plt.close(fig)
    return matplotlib.__version__


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--query-run', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    args=parser.parse_args(argv)
    run=args.query_run.expanduser().resolve(); output=args.output_dir.expanduser().resolve()
    data,freeze=load_plot_data(run)
    forbidden=[Path(record['path']).resolve() for record in freeze['roots'].values()]
    if any(output.is_relative_to(root) for root in forbidden):
        raise ValueError('Descriptive artifacts must remain outside frozen source roots')
    if output==run or output.is_relative_to(run/'runs'):
        raise ValueError('Do not overwrite primary or raw evidence')
    output.mkdir(parents=True,exist_ok=True)
    targets=[output/name for name in ('QUERY_COVERAGE.png','QUERY_COVERAGE.pdf','QUERY_COVERAGE_DATA.json','PLOT_MANIFEST.json')]
    if any(path.exists() for path in targets):
        raise FileExistsError('Plot artifacts already exist; choose a new descriptive output directory')
    data['matplotlib_version']=plot(data,output)
    (output/'QUERY_COVERAGE_DATA.json').write_text(json.dumps(data,indent=2,sort_keys=True)+'\n')
    manifest=dict(schema='PGM_DESCRIPTIVE_PLOT_MANIFEST_6',analysis_sha256=data['analysis_sha256'],
                  freeze_sha256=data['freeze_sha256'],script_sha256=data['script_sha256'],
                  artifacts={path.name:digest(path) for path in targets[:-1]},changes_gates=False)
    (output/'PLOT_MANIFEST.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
    print(json.dumps(dict(output_dir=str(output),analysis_sha256=data['analysis_sha256'],artifacts=list(manifest['artifacts']))))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
