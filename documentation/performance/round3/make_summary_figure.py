#!/usr/bin/env python3
"""Render the frozen round-3 analysis; no inference or new statistical analysis.

Usage: python make_summary_figure.py [ANALYSIS.json] [output_directory]
"""
from time import perf_counter
STARTED = perf_counter()
import argparse
import hashlib
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('analysis', nargs='?', type=Path, default=HERE.parent/'performance_run_3'/'ANALYSIS.json')
ap.add_argument('output_directory', nargs='?', type=Path, default=HERE)
args = ap.parse_args()
raw = args.analysis.read_bytes()
data = json.loads(raw)
gains = data['material_gain']['pairs']['automatic_vs_automatic']
comparison = data['pairs']['automatic_vs_jt']
assert gains['count'] == 11 and len(gains['tasks']) == 11
assert len(comparison['per_task']) == len(comparison['mutual_both']) == 31
assert len(data['complete_both']['PGM_AUTOMATIC']) == 52
assert len(data['complete_both']['LIBDAI_JT']) == 31
assert data['release']['decision'] == 'HOLD'
assert data['previous_candidate_preservation']['lost'] == ['BN_13']
assert data['expected_cells'] == data['recorded_cells'] == 732

NAVY = '#17324d'
BLUE = '#2563a6'
GREEN = '#138066'
ORANGE = '#b66b22'
GRAY = '#788491'
GRID = '#e4e8ed'
plt.rcParams.update({
    'font.family': 'DejaVu Sans', 'font.size': 11,
    'text.color': NAVY, 'axes.labelcolor': NAVY, 'xtick.color': NAVY,
    'ytick.color': NAVY, 'axes.edgecolor': '#bdc7d1',
    'svg.hashsalt': 'pgm-round3-frozen-summary',
})
fig = plt.figure(figsize=(16, 13), dpi=100, facecolor='white')
gs = fig.add_gridspec(2, 1, height_ratios=[1, 2.4], left=.245, right=.96,
                      top=.865, bottom=.125, hspace=.43)
a = fig.add_subplot(gs[0])
b = fig.add_subplot(gs[1])

fig.text(.055, .966, 'Round 3 · end-to-end external benchmark',
         fontsize=23, fontweight='bold', ha='left', va='top')
fig.text(.055, .932, 'Incremental addressing  |  All 61 inputs are exposed  |  Two repeats  |  Lower ratios are better',
         fontsize=12.2, color='#526578', ha='left', va='top')


def style_axis(ax, entries, color_for):
    for y, row in enumerate(entries):
        r1, r2 = row['ratios_per_repeat']
        color = color_for(row)
        ax.plot([r1, r2], [y, y], color=color, alpha=.65, linewidth=1.6, zorder=2)
        ax.scatter([r1], [y-.10], s=35, color=color, edgecolors='white', linewidths=.55, zorder=4)
        ax.scatter([r2], [y+.10], s=35, facecolors='white', edgecolors=color, linewidths=1.5, zorder=4)
    ax.set_yticks(range(len(entries)), [r['task'] for r in entries], fontsize=10)
    ax.set_ylim(len(entries)-.40, -.65)
    ax.grid(axis='x', color=GRID, linewidth=.8, zorder=0)
    ax.tick_params(axis='y', length=0, pad=9)
    ax.tick_params(axis='x', length=3, pad=6)
    for edge in ['top', 'left', 'right']:
        ax.spines[edge].set_visible(False)
    ax.axvline(1, color=NAVY, linestyle='--', linewidth=1.35, zorder=1)


first = sorted(gains['tasks'], key=lambda r: sum(r['ratios_per_repeat'])/2)
style_axis(a, first, lambda _: BLUE)
a.set_xlim(0, 1.055)
a.set_xticks([0, .2, .4, .6, .8, 1], ['0', '0.2', '0.4', '0.6', '0.8', '1.0'])
a.set_xlabel('PGM automatic / same-round baseline automatic wall time', labelpad=9)
a.set_title('A  ·  11 confirmed material gains over the previous implementation',
            loc='left', fontsize=14, fontweight='bold', pad=31)
a.text(0, 1.075, 'Selected by the frozen gate: ratio ≤ 0.8 and ≥ 0.1 s saved in both repeats.',
       transform=a.transAxes, fontsize=10.5, color='#526578', ha='left')
a.text(1, -.60, 'Same speed', fontsize=9.5, color=NAVY, ha='right', va='bottom')
repeat_legend = [
    Line2D([0], [0], marker='o', color='none', markerfacecolor=BLUE, markeredgecolor='white', markersize=7, label='Repeat 1'),
    Line2D([0], [0], marker='o', color='none', markerfacecolor='white', markeredgecolor=BLUE, markersize=7, label='Repeat 2'),
]
a.legend(handles=repeat_legend, loc='lower right', frameon=False, fontsize=10,
         bbox_to_anchor=(1, .02), borderaxespad=0)

second = sorted(comparison['per_task'], key=lambda r: r['ratio_of_medians'])
def jt_color(row):
    if row['faster_every_repeat']:
        return GREEN
    if row['slower_every_repeat']:
        return ORANGE
    return GRAY
b.set_xscale('log')
style_axis(b, second, jt_color)
b.set_xlim(.14, 140)
ticks = [.2, .5, 1, 2, 5, 10, 20, 50, 100]
b.xaxis.set_major_locator(FixedLocator(ticks))
b.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:g}'))
b.xaxis.set_minor_locator(NullLocator())
b.set_xlabel('PGM automatic / libDAI junction-tree wall time  ·  logarithmic scale', labelpad=9)
b.set_title('B  ·  All 31 mutual completions against libDAI junction tree',
            loc='left', fontsize=14, fontweight='bold', pad=37)
b.text(0, 1.053, 'Both-repeat coverage: PGM 52/61 · JT 31/61.  Median ratio on mutual completions: 5.27.',
       transform=b.transAxes, fontsize=10.5, color='#526578', ha='left')
category_legend = [
    Line2D([0], [0], marker='o', color=GREEN, linewidth=1, markersize=5, label='PGM faster in both: 8'),
    Line2D([0], [0], marker='o', color=ORANGE, linewidth=1, markersize=5, label='JT faster in both: 22'),
    Line2D([0], [0], marker='o', color=GRAY, linewidth=1, markersize=5, label='Mixed: 1'),
]
b.legend(handles=category_legend, loc='upper right', frameon=True, facecolor='white',
         edgecolor='none', fontsize=10, borderpad=.7)

fig.text(.055, .066, 'Release: HOLD — historical BN_13 completion was not retained.',
         fontsize=12.5, fontweight='bold', color='#9a5521', ha='left')
fig.text(.055, .041, 'Latency ratios use mutual completions only; timeouts and missing answers have no speed ratio. '
         'Coverage counts are separate.', fontsize=10.5, color='#526578', ha='left')
fig.text(.055, .021, 'Source: frozen performance_run_3/ANALYSIS.json.  These data show internal gains and wider coverage, '
         'not broad speed dominance over libDAI.', fontsize=10.5, color='#526578', ha='left')

args.output_directory.mkdir(parents=True, exist_ok=True)
files = []
for ext in ['png', 'svg']:
    p = args.output_directory / f'performance_round3_summary.{ext}'
    metadata = {'Date': None} if ext == 'svg' else {'Software': 'PGM frozen-analysis summary'}
    fig.savefig(p, dpi=100, metadata=metadata)
    files.append(p)
plt.close(fig)
receipt = {
    'kind': 'ARTIFACT_GENERATION', 'scope': 'performance_round3_postprocessing',
    'command': [sys.executable, str(Path(__file__).resolve()), str(args.analysis.resolve()), str(args.output_directory.resolve())],
    'inference_runs': 0, 'analysis_sha256': hashlib.sha256(raw).hexdigest(),
    'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    'outputs': {p.name: {'sha256': hashlib.sha256(p.read_bytes()).hexdigest(), 'bytes': p.stat().st_size} for p in files},
    'dimensions_png': [1600, 1300], 'returncode': 0,
    'wall_s': perf_counter()-STARTED,
}
receipt_path = args.output_directory/'summary_figure_receipt.json'
receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True)+'\n')
with (args.output_directory/'summary_figure_generations.jsonl').open('a') as stream:
    stream.write(json.dumps(receipt, sort_keys=True)+'\n')
print(json.dumps(receipt, sort_keys=True))
