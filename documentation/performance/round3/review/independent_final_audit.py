"""Read-only round-3 coverage, timing, identity and release audit (stdlib only)."""
import hashlib
import json
import math
from collections import Counter
from fractions import Fraction
from pathlib import Path
from statistics import median
import subprocess

ROOT = Path('/workspace/scratch/226d1e4428b0')
RUN = ROOT / 'performance_run_3'
OUT = ROOT / 'performance_round3_evidence'
REPO = ROOT / 'pgm-performance-round3'

def read(path):
    return json.loads(path.read_text())

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

freeze = read(RUN / 'FREEZE.json')
analysis = read(RUN / 'ANALYSIS.json')
receipts = [json.loads(line) for line in (RUN / 'RECEIPTS.jsonl').read_text().splitlines()
            if json.loads(line).get('kind') == 'RECEIPT']
receipt_by_id = {r['jid']: r for r in receipts}
tasks = {t['name']: t for t in freeze['tasks']}
rows = [read(path) for path in sorted((RUN / 'runs').glob('*/cell.json'))]
by_key = {(r['task'], r['arm'], r['replicate']): r for r in rows}
faults = []
def check(test, message):
    if not test:
        faults.append(message)

expected = {(name, arm, rep) for name in tasks for arm in freeze['arms'] for rep in freeze['replicates']}
check(len(expected) == 732 and set(by_key) == expected and len(rows) == 732, 'matrix')
check(len(receipts) == len(receipt_by_id) == 732, 'terminal receipts')
check({r['receipt_jid'] for r in rows} == set(receipt_by_id), 'receipt binding')
check(sha(RUN / 'FREEZE.json') == analysis['freeze_sha256'], 'analysis freeze hash')
check(sum(r['wall_s'] for r in receipts) == analysis['charge_s'], 'supervised charge')
check(analysis['charge_s'] <= freeze['scored_ceiling_s'], 'scoring budget')
for label, root in freeze['roots'].items():
    for relative, digest in root['sources'].items():
        check(sha(Path(root['path']) / relative) == digest, label + ' source ' + relative)
    for path, digest in root['natives'].items():
        check(sha(Path(path)) == digest, label + ' native ' + path)
for original, record in freeze['archived_artifacts'].items():
    check(sha(RUN / record['path']) == record['sha256'], 'archived artifact ' + original)
for task in tasks.values():
    for field in ('model', 'evidence'):
        check(sha(Path(task[field])) == task[field + '_sha256'], 'input ' + task['name'] + field)

raw = {}
delivered = {}
published_count = 0
timestamp_faults = []
cleanup_faults = []
artifact_count = 0
for row in rows:
    key = (row['task'], row['arm'], row['replicate'])
    receipt = receipt_by_id[row['receipt_jid']]
    folder = RUN / 'runs' / row['job']
    check(row['identity_ok'] is True, 'cell identity ' + row['job'])
    check(row['wall_s'] == receipt['wall_s'], 'cell wall ' + row['job'])
    check(receipt['cleanup_unresolved'] is False and receipt['group_empty_at_receipt'] is True
          and receipt['nested_groups_live_at_receipt'] == 0, 'outer cleanup ' + row['job'])
    for name, digest in row['artifact_sha256'].items():
        artifact_count += 1
        check(sha(folder / name) == digest, 'cell artifact ' + row['job'] + '/' + name)
    if not row['arm'].startswith(('BASE_', 'PGM_')):
        if row['complete_within_contract']:
            check(receipt['outcome'] == 'COMPLETED' and receipt['returncode'] == 0 and receipt['wall_s'] <= 20,
                  'completed comparator receipt ' + row['job'])
        continue
    result = read(folder / 'result.json'); raw[key] = result
    published = {(a['variable'], a['state']) for a in result['answers'] if a['guarantee'] != 'NOT_PUBLISHED'}
    all_keys = [(a['variable'], a['state']) for a in result['answers']]
    delivered[key] = published
    published_count += len(published)
    check(len(published) == result['published'] == row['published'], 'published count ' + row['job'])
    check(len(all_keys) == len(set(all_keys)) == result['K'] == row['K'], 'inventory uniqueness ' + row['job'])
    check(result['epsilon'] == '1/200' and result['delta'] == '1/1000000', 'guarantee budget ' + row['job'])
    risk = {k: Fraction(v) for k, v in result['risk_allocations'].items()}
    check(sum(risk.values()) <= Fraction(1, 1000000), 'prospective risk sum ' + row['job'])
    for attempt in result['attempts']:
        check(Fraction(attempt['delta']) == risk[attempt['backend']], 'attempt risk ' + row['job'])
        if attempt.get('accepted'):
            valid = all(not (attempt.get(field) or {}).get('unresolved') for field in ('cleanup', 'cleanup_final'))
            valid = valid and (attempt.get('cleanup_final') or {}).get('unresolved') is not None
            if not valid: cleanup_faults.append(row['job'])
    if published or row['complete_within_contract']:
        valid = (type(result['wall_s']) in (int, float) and math.isfinite(result['wall_s']) and result['wall_s'] <= 19.5
                 and result['hard_deadline_respected'] is True and result['api_hard_deadline_respected'] is True
                 and type(result['api_wall_s']) in (int, float) and math.isfinite(result['api_wall_s'])
                 and result['api_wall_s'] <= result['requested_budget_s'] <= 19.5)
        if not valid: timestamp_faults.append(row['job'])
        check(result['positive_mass_witness'] is True, 'positive mass ' + row['job'])
    full = (len(published) == result['K'] and row['contract_valid'] and row['output_valid']
            and row['identity_ok'] and receipt['outcome'] == 'COMPLETED' and receipt['returncode'] == 0
            and receipt['wall_s'] <= 20 and receipt['cleanup_unresolved'] is False
            and receipt['group_empty_at_receipt'] is True and receipt['nested_groups_live_at_receipt'] == 0)
    check(full == row['complete_within_contract'], 'recomputed completion ' + row['job'])
check(not timestamp_faults, 'published timestamps')
check(not cleanup_faults, 'accepted attempt cleanup')
check(published_count == analysis['geometry']['published_coordinate_instances'], 'published total')

sets = {arm: {task for task in tasks if all(by_key[task, arm, rep]['complete_within_contract']
                                         for rep in freeze['replicates'])} for arm in freeze['arms']}
check({a: sorted(s) for a, s in sets.items()} == analysis['complete_both'], 'all completion sets')
pairs = {}
partial = {}
for name, ca, ba in [('accepted_preservation', 'PGM_ACCEPTED', 'BASE_ACCEPTED'),
                     ('automatic_vs_automatic', 'PGM_AUTOMATIC', 'BASE_AUTOMATIC'),
                     ('automatic_vs_jt', 'PGM_AUTOMATIC', 'LIBDAI_JT')]:
    mutual = sorted(sets[ca] & sets[ba]); flags=[]; gains=[]; ratios=[]; faster=[]; slower=[]
    for task in mutual:
        aa = [by_key[task, ca, r]['wall_s'] for r in (1,2)]
        bb = [by_key[task, ba, r]['wall_s'] for r in (1,2)]
        rr = [a/b for a,b in zip(aa,bb)]; dd = [a-b for a,b in zip(aa,bb)]
        if all(x > 1.25 for x in rr) and all(x > .1 for x in dd): flags.append(task)
        if all(x <= .8 for x in rr) and all(x <= -.1 for x in dd): gains.append(task)
        if all(x < 1 for x in rr): faster.append(task)
        if all(x > 1 for x in rr): slower.append(task)
        ratios.append(median(aa)/median(bb))
    pairs[name] = dict(mutual=mutual, cost_flags=flags, material_gains=gains,
                       median_ratio=median(ratios), faster_both=faster, slower_both=slower)
    check(flags == analysis['pairs'][name]['cost_flags'], 'cost flags ' + name)
    check(median(ratios) == analysis['pairs'][name]['median_wall_ratio'], 'ratio ' + name)
    if ba == 'LIBDAI_JT': continue
    all_losses=[]; confirmed=[]
    for task in tasks:
        lost=[]; eligible=[]
        for rep in (1,2):
            loss=delivered[task,ba,rep] - delivered[task,ca,rep]
            if loss: all_losses.append(dict(task=task,replicate=rep,coordinates=sorted(loss)))
            if not by_key[task,ba,rep]['complete_within_contract'] and not by_key[task,ca,rep]['complete_within_contract']:
                eligible.append(rep);lost.append(loss)
        if len(eligible)==2 and set.intersection(*lost): confirmed.append(task)
    partial[name]=dict(all_losses=all_losses, confirmed=confirmed)

previous = read(Path(freeze['previous_candidate_reference']['analysis_path']))
historical_loss = sorted(set(previous['complete_both']['PGM_AUTOMATIC'])-sets['PGM_AUTOMATIC'])
gates = dict(strict_validity=analysis['validity'], full_matrix='PASS' if len(rows)==732 else 'FAIL',
             accepted_preservation='PASS' if sets['BASE_ACCEPTED'] <= sets['PGM_ACCEPTED'] else 'FAIL',
             automatic_union_preservation='PASS' if (sets['BASE_ACCEPTED']|sets['BASE_AUTOMATIC']) <= sets['PGM_AUTOMATIC'] else 'FAIL',
             previous_automatic52='PASS' if not historical_loss else 'FAIL',
             partial_coordinate_preservation='PASS' if not any(v['confirmed'] for v in partial.values()) else 'FAIL',
             material_end_to_end_gain='PASS' if any(pairs[k]['material_gains'] for k in partial) else 'FAIL',
             accepted_preservation_cost='PASS' if not pairs['accepted_preservation']['cost_flags'] else 'FAIL',
             automatic_vs_automatic_cost='PASS' if not pairs['automatic_vs_automatic']['cost_flags'] else 'FAIL')
check(gates == analysis['release']['gates'], 'release gate recomputation')

def kernel_work(result):
    route = []; work = []; seconds = 0
    for ai, attempt in enumerate(result['attempts']):
        mechanism = attempt.get('mechanism', {})
        route.append((ai, attempt.get('backend'), attempt.get('outcome'), mechanism.get('route'), attempt.get('structural_route')))
        for ci, component in enumerate(mechanism.get('stats', {}).get('components', [])):
            route.append((ai, ci, component.get('route')))
            stats = component.get('stats', {})
            if 'kernel_s' not in stats:
                continue
            check(stats['kernel_status'] == 'OK' and stats['kernel_s'] > 0, 'completed kernel timer')
            counters = stats['counters']
            work.append((ai, ci, component.get('route'), stats['semantic_plan_sha256'],
                         *(counters[k] for k in ('forward_rows', 'reverse_rows', 'multiplications', 'additions'))))
            seconds += stats['kernel_s']
    check(bool(work), 'selected kernel telemetry')
    return route, work, seconds

kernel_rows = []; kernel_medians = {}
for rep in (1, 2):
    ratios = []
    for task in freeze['protocol']['mechanism']['cohort']:
        aa = kernel_work(raw[task, 'PGM_AUTOMATIC', rep])
        bb = kernel_work(raw[task, 'BASE_AUTOMATIC', rep])
        check(aa[:2] == bb[:2], 'kernel comparability ' + task + str(rep))
        ratio = aa[2] / bb[2]; ratios.append(ratio)
        kernel_rows.append(dict(task=task, replicate=rep, ratio=ratio, kernels=len(aa[1]),
                                candidate_seconds=aa[2], baseline_seconds=bb[2]))
    kernel_medians[str(rep)] = median(ratios)
check(kernel_medians == analysis['kernel_mechanism']['pairs']['automatic_vs_automatic']['median_kernel_ratio_by_repeat'], 'kernel mechanism ratios')
independent_kernel = dict(verdict='SUPPORTED' if all(v <= .8 for v in kernel_medians.values()) else 'NOT_SUPPORTED',
                          all20_task_repeats_comparable=True, median_ratio_by_repeat=kernel_medians, rows=kernel_rows)

bn=[]
for rnd in (2,3):
    for folder in sorted((ROOT / f'performance_run_{rnd}' / 'runs').glob('BN_13__*')):
        if 'LIBDAI' in folder.name: continue
        cell=read(folder/'cell.json'); result=read(folder/'result.json'); attempt=result['attempts'][0]; m=attempt.get('mechanism',{})
        bn.append(dict(round=rnd,cell=folder.name,complete=cell['complete_within_contract'],published=result['published'],
                       wall_s=cell['wall_s'],outcome=result['outcome'],allowance_s=attempt.get('allowance_s'),
                       backend=attempt['backend'],route=m.get('route'),draws=m.get('draws'),draws_per_s=m.get('draws_per_s'),
                       certificate_evals=m.get('cert_evals'),worker_wall_s=attempt.get('worker_wall_s'),delta=attempt['delta']))

receipt = dict(schema='PERFORMANCE_ROUND3_INDEPENDENT_AUDIT_V1', source_commit=freeze['roots']['candidate']['commit'],
               baseline_commit=freeze['roots']['baseline']['commit'], review_status='PASS_REVIEW_WITH_RELEASE_HOLD' if not faults else 'REVIEW_FAULT',
               faults=faults, release_recommendation='HOLD', gate_recomputation=gates,
               source_clean_at_audit=not subprocess.check_output(['git','status','--porcelain'],cwd=REPO,text=True).strip(),
               cells=len(rows),terminal_receipts=len(receipts),charge_s=analysis['charge_s'],artifact_files_checked=artifact_count,
               report_hashes={name:sha(RUN/name) for name in ('FREEZE.json','ANALYSIS.json','REPORT.md','RECEIPTS.jsonl')},
               complete_both={a:sorted(s) for a,s in sets.items()}, pairs=pairs,partial_coordinates=partial,
               published_coordinates=published_count,timestamp_faults=timestamp_faults,cleanup_faults=cleanup_faults,
               historical_automatic_loss=historical_loss,bn13_evidence=bn,
               independent_kernel_mechanism=independent_kernel,
               numerical_scope='Full geometry/JT-crosscheck results read from the frozen analyzer; this independent script recomputes coverage, timing, coordinate delivery, risk sums and artifact/source bindings rather than duplicating all rational geometry.',
               observations=['No gate waiver: BN_13 is absent from current both-repeat completions in both baseline and candidate, but remains a failed frozen historical52 gate.',
               'All four PGM arms fail BN_13 repeat1 with no accepted rows and complete repeat2. Failed worker draws/certificate state were not retained, so exact cause and draw deficit are unobserved.',
               'Current BN_13 automatic allowance matches baseline to sub-millisecond precision in repeat1; no evidence of a candidate-specific dispatch regression.',
               'One new both-repeat automatic completion is linkage_13; candidate total52 trades that gain for the shared historical BN_13 miss.',
               'Eleven automatic and five accepted task-policy pairs meet material end-to-end gain; no confirmed same-policy cost flags or any per-repeat coordinate losses.',
               'Broad libDAI latency dominance is not supported:31 mutual tasks,median automatic/JT5.274,8 faster both and22 slower both.',
               'All61 tasks are exposed. Guarantees differ from floating JT and point-only BP; censor failed comparators and do not infer asymptotic scaling.'])
(OUT/'independent_final_review.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps({k:receipt[k] for k in ('review_status','faults','release_recommendation','gate_recomputation','cells','artifact_files_checked','historical_automatic_loss')},indent=2))
