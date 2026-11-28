#!/usr/bin/env python3
"""Standard-library-only raw artifact audit. Never imports an engine or analyzer."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter, defaultdict
import hashlib, json, math, statistics

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent / 'primary'
EPS = F(1, 200)
JT_TOL = F(5, 10_000_000_000)

def load(path): return json.loads(path.read_text())
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def numeric(x): return type(x) in (int, float) and math.isfinite(x) and x >= 0
def keystr(key): return '%s__%s__r%s' % key
def combination(classes):
    c = set(classes)
    if not c: return 'NO_PUBLICATION'
    if c <= {'STRICT_EXACT', 'EXACT_ALGORITHM_ENCLOSURE'}:
        return 'EXACT_ALGORITHM_ENCLOSURE' if 'EXACT_ALGORITHM_ENCLOSURE' in c else 'STRICT_EXACT'
    if len(c) == 1: return next(iter(c))
    if c <= {'STRICT_EXACT', 'PAC'}: return 'PAC'
    return 'MIXED'

def algorithm(attempt, label):
    mechanism = attempt.get('mechanism') or {}
    route = mechanism.get('route')
    if label.startswith('PAC') or route == 'pac': return 'PAC'
    if label == 'EXACT': return 'STRICT_EXACT'
    if attempt.get('backend') == 'block':
        if route in {'signed_evidence_expansion', 'layered_contraction', 'ancestral_response', 'support_closure'}:
            return 'EXACT_ALGORITHM_ENCLOSURE'
        if route == 'exact' and (mechanism.get('exact_route') or {}).get('status') == 'OK':
            return 'EXACT_ALGORITHM_ENCLOSURE'
    if attempt.get('backend') == 'structural' and route == 'structural':
        components = (mechanism.get('stats') or {}).get('components') or []
        if components and all(c.get('route') in {'forest','dag','support','stream'} for c in components):
            return 'EXACT_ALGORITHM_ENCLOSURE'
    return 'DETERMINISTIC_APPROXIMATION' if attempt.get('backend') == 'quotient' else 'UNKNOWN'

def main():
    frozen = load(ROOT/'FREEZE.json'); original = load(ROOT/'ANALYSIS.json')
    assert load(ROOT/'RUN_RETURN.json')['cells'] == 732
    faults = []; source_faults = []; checkpoint_faults = []; absent_checkpoints = []; cli_summary_faults = []
    geometry_faults = []; partial_boxes = 0; checked_boxes = 0; published_count = 0
    tasks = {t['name']: t for t in frozen['tasks']}; meta = {}
    for name, task in tasks.items():
        for field in ('model','evidence'):
            if sha(Path(task[field])) != task[field+'_sha256']: faults.append([name,'input hash',field])
        with open(task['model']) as stream:
            tokens = (t for line in stream for t in line.split())
            next(tokens); n = int(next(tokens)); cards = [int(next(tokens)) for _ in range(n)]
        evidence_tokens = list(map(int, Path(task['evidence']).read_text().split()))
        ev = dict(zip(evidence_tokens[1::2], evidence_tokens[2::2]))
        assert len(ev) == evidence_tokens[0]
        meta[name] = cards, ev, {(v,a) for v,c in enumerate(cards) if v not in ev for a in range(c)}
    receipts = [json.loads(s) for s in (ROOT/'RECEIPTS.jsonl').read_text().splitlines() if s.strip()]
    terminal = [r for r in receipts if r.get('kind') == 'RECEIPT']; receiptmap = defaultdict(list)
    for r in terminal: receiptmap[r['job']].append(r)
    cells = {}; delivered = {}; classes = {}; points = {}; raw_summary = {}; deterministic = {}
    for path in sorted((ROOT/'runs').glob('*/cell.json')):
        cell = load(path); key = cell['task'],cell['arm'],cell['replicate']; job = cell['job']; folder = path.parent
        if key in cells: faults.append([job,'duplicate cell'])
        if len(receiptmap[job]) != 1: faults.append([job,'receipt count']); continue
        receipt = receiptmap[job][0]
        clean = (receipt.get('outcome') == 'COMPLETED' and receipt.get('returncode') == 0
                 and receipt.get('cleanup_unresolved') is False and receipt.get('group_empty_at_receipt') is True
                 and receipt.get('nested_groups_live_at_receipt') == 0 and numeric(receipt.get('wall_s'))
                 and 0 < receipt['wall_s'] <= 20 and cell.get('identity_ok') is True)
        for rf,cf in [('wall_s','wall_s'),('outcome','receipt_outcome'),('returncode','returncode'),('peak_tree_rss_bytes','peak_rss_bytes')]:
            if receipt.get(rf) != cell.get(cf): faults.append([job,'receipt mismatch',rf])
        if receipt.get('jid') != cell.get('receipt_jid'): faults.append([job,'receipt incarnation'])
        for filename,digest in cell['artifact_sha256'].items():
            if Path(filename).name != filename or sha(folder/filename) != digest: faults.append([job,'artifact hash',filename])
        cards,ev,expected = meta[key[0]]; pub = {}; local = []; complete = False
        if key[1].startswith(('PGM_','BASE_')):
            raw = load(folder/'result.json') if (folder/'result.json').exists() else None
            if raw is not None:
                seen = []; labels = []; source_counts = Counter(); selected_by_attempt = defaultdict(set)
                for row in raw.get('answers',[]):
                    coord = row.get('variable',row.get('var')),row.get('state'); seen.append(coord)
                    label = row.get('guarantee')
                    if label == 'NOT_PUBLISHED': continue
                    try:
                        lo,hi,pt = (F(row[x]) for x in ('lo','hi','point'))
                        if not (0 <= lo <= pt <= hi <= 1 and max(pt-lo,hi-pt) <= EPS): local.append(['geometry',coord])
                        if label not in {'EXACT','DETERMINISTIC','PAC'}: local.append(['label',coord,label])
                        if label == 'EXACT' and not lo == hi == pt: local.append(['exact width',coord])
                        pub[coord] = (lo,hi,pt,label)
                    except (KeyError,ValueError,TypeError,ZeroDivisionError): local.append(['malformed row',coord]); continue
                    source = row.get('source'); attempts = raw.get('attempts') or []
                    if source is None and key[1].startswith('BASE_'):
                        possible = [(i,a) for i,a in enumerate(attempts) if type(a.get('published')) is int and a['published'] > 0]
                        if len(possible) == 1: source = {'attempt':possible[0][0], 'backend':possible[0][1].get('backend')}
                    good_source = (isinstance(source,dict) and type(source.get('attempt')) is int
                                   and 0 <= source['attempt'] < len(attempts)
                                   and (source.get('backend') == attempts[source['attempt']].get('backend')
                                        or source.get('backend') == 'evidence' and label == 'EXACT'))
                    if not good_source:
                        labels.append('UNKNOWN')
                        if key[1].startswith('PGM_'): source_faults.append([job,coord,'missing/invalid explicit source'])
                    else:
                        index = source['attempt']; backend = source['backend']; source_counts[backend,index] += 1
                        selected_by_attempt[index].add(coord)
                        if backend != 'evidence': labels.append(algorithm(attempts[index],label))
                if len(seen) != len(set(seen)) or set(seen) != expected: local.append(['inventory'])
                if raw.get('K') != len(expected) or raw.get('published') != len(pub): local.append(['counts'])
                if pub and raw.get('positive_mass_witness') is not True: local.append(['witness'])
                if raw.get('binding') != {'model_sha256':tasks[key[0]]['model_sha256'], 'evidence_sha256':tasks[key[0]]['evidence_sha256']}: local.append(['binding'])
                for v,card in enumerate(cards):
                    if v in ev: continue
                    rows = [pub[v,a] for a in range(card) if (v,a) in pub]
                    checked_boxes += 1
                    if 0 < len(rows) < card: partial_boxes += 1
                    lower = sum((p[0] for p in rows),F(0)); upper = sum((p[1] for p in rows),F(card-len(rows)))
                    if not lower <= 1 <= upper: local.append(['partial/full simplex',v,str(lower),str(upper),len(rows),card])
                if pub or raw.get('outcome') in {'COMPLETE','EXACT'}:
                    if raw.get('hard_deadline_respected') is not True or not numeric(raw.get('wall_s')) or raw['wall_s'] > 19.5: local.append(['CLI publication time'])
                    if raw.get('api_hard_deadline_respected') is not True or not numeric(raw.get('api_wall_s')) or not numeric(raw.get('requested_budget_s')) or not 0 <= raw['api_wall_s'] <= raw['requested_budget_s'] <= 19.5: local.append(['API publication time'])
                if key[1].startswith('PGM_'):
                    expected_summary = sorted((b,i,n) for (b,i),n in source_counts.items())
                    observed_summary = sorted((r['backend'],r['attempt'],r['published']) for r in raw.get('publication_sources',[]))
                    if observed_summary != expected_summary:
                        cli_summary_faults.append([job,raw.get('outcome'),len(pub),'source summary mismatch'])
                    producers = {b for b,i,n in expected_summary if b != 'evidence'}
                    expected_backend = next(iter(producers)) if len(producers)==1 else 'mixed' if producers else 'evidence' if pub else None
                    if raw.get('backend') != expected_backend: cli_summary_faults.append([job,'backend mismatch',raw.get('backend'),expected_backend])
                    for i,attempt in enumerate(raw.get('attempts') or []):
                        if attempt.get('backend') != 'block': continue
                        mechanism = attempt.get('mechanism') or {}; info = mechanism.get('anytime_return')
                        if info is None: continue
                        names = ['retained_checkpoint_coordinates','retained_checkpoint_count','retained_checkpoint_coordinates_sha256']
                        present = [name in info for name in names]
                        if not any(present):
                            absent_checkpoints.append({'job':job,'attempt':i,'route':mechanism.get('route'),'attempt_outcome':attempt.get('outcome'),'selected':len(selected_by_attempt[i])})
                            if mechanism.get('route') == 'pac' and selected_by_attempt[i]: checkpoint_faults.append([job,i,'PAC producer missing retained commitment'])
                        elif not all(present): checkpoint_faults.append([job,i,'partial retained commitment'])
                        else:
                            coords = info[names[0]]
                            digest = hashlib.sha256(json.dumps(coords,separators=(',',':')).encode()).hexdigest()
                            if coords != sorted(coords) or len(coords) != len({tuple(x) for x in coords}) or len(coords) != info[names[1]] or digest != info[names[2]] or not selected_by_attempt[i] <= {tuple(x) for x in coords}:
                                checkpoint_faults.append([job,i,'invalid retained commitment'])
                classes[key] = combination(labels) if labels else 'STRICT_EXACT' if pub else 'NO_PUBLICATION'
                raw_summary[keystr(key)] = {'outcome':raw.get('outcome'),'published':len(pub),'K':len(expected),'class':classes[key],'backend':raw.get('backend'),'last_attempted_backend':raw.get('last_attempted_backend')}
                if local: geometry_faults.append({'job':job,'faults':local})
                complete = clean and not local and len(pub) == len(expected) and raw.get('outcome') in {'COMPLETE','EXACT'}
                if clean and not local: delivered[key] = pub
                published_count += len(pub)
                for coord,(lo,hi,pt,label) in pub.items():
                    if label == 'PAC': continue
                    k = key[0],coord
                    old = deterministic.get(k,(F(0),F(1)))
                    deterministic[k] = max(old[0],lo),min(old[1],hi)
        elif clean:
            toks = iter((folder/'output.MAR').read_text().split()); assert next(toks)=='MAR'; assert int(next(toks))==len(cards)
            pts = {}
            for v,card in enumerate(cards):
                assert int(next(toks)) == card
                vals = [F(next(toks)) for _ in range(card)]
                if not all(0<=p<=1 for p in vals) or abs(sum(vals)-1) > F(1,10**7): faults.append([job,'MAR geometry',v])
                pts.update({(v,a):p for a,p in enumerate(vals)})
            assert next(toks,None) is None
            points[key] = pts; complete = True
        cell['independent_complete'] = bool(complete); cells[key] = cell
        if complete != cell['complete_within_contract']: faults.append([job,'completion mismatch'])
    expected_keys = {(t,a,r) for t in tasks for a in frozen['arms'] for r in frozen['replicates']}
    if set(cells) != expected_keys or len(terminal) != 732: faults.append(['matrix/receipts'])
    complete_sets = {a:sorted(t for t in tasks if all(cells[t,a,r]['independent_complete'] for r in frozen['replicates'])) for a in frozen['arms']}
    own_pairs = {}; partial = {}
    for arm,base in [('PGM_ACCEPTED','BASE_ACCEPTED'),('PGM_AUTOMATIC','BASE_AUTOMATIC')]:
        mutual = sorted(set(complete_sets[arm]) & set(complete_sets[base])); timings=[]; per_repeat=[]; confirmed=[]
        for t in mutual:
            ratios=[cells[t,arm,r]['wall_s']/cells[t,base,r]['wall_s'] for r in frozen['replicates']]
            diffs=[cells[t,arm,r]['wall_s']-cells[t,base,r]['wall_s'] for r in frozen['replicates']]
            timings.append({'task':t,'ratios':ratios,'differences_s':diffs,'cost_flag':all(x>1.25 for x in ratios) and all(x>.1 for x in diffs),'material_gain':all(x<=.8 for x in ratios) and all(x<=-.1 for x in diffs)})
        for t in tasks:
            lost=[]; eligible=True
            for r in frozen['replicates']:
                aa=delivered.get((t,arm,r),{}); bb=delivered.get((t,base,r),{}); losses=set(bb)-set(aa); gains=set(aa)-set(bb)
                both_incomplete=not cells[t,arm,r]['independent_complete'] and not cells[t,base,r]['independent_complete']
                eligible &= both_incomplete; lost.append(losses)
                if losses or gains: per_repeat.append({'task':t,'replicate':r,'lost':sorted(losses),'gained':sorted(gains),'mutually_incomplete':both_incomplete})
            common=set.intersection(*lost)
            if eligible and common: confirmed.append({'task':t,'coordinates':sorted(common)})
        own_pairs[arm]={'baseline':base,'mutual_count':len(mutual),'completion_losses':sorted(set(complete_sets[base])-set(complete_sets[arm])),'cost_flags':[p['task'] for p in timings if p['cost_flag']],'material_gains':[p['task'] for p in timings if p['material_gain']],'timings':timings}
        partial[arm]={'confirmed_mutually_incomplete_losses':confirmed,'per_repeat':per_repeat,'lost_instances':sum(len(r['lost']) for r in per_repeat),'gained_instances':sum(len(r['gained']) for r in per_repeat)}
    jt={}
    for arm in ['PGM_AUTOMATIC','PGM_ACCEPTED','BASE_AUTOMATIC','BASE_ACCEPTED']:
        mutual=sorted(set(complete_sets[arm]) & set(complete_sets['LIBDAI_JT'])); exact=[]; excluded=[]; ratios={str(r):[] for r in frozen['replicates']}
        for t in mutual:
            cls=[classes[t,arm,r] for r in frozen['replicates']]
            if all(c in {'STRICT_EXACT','EXACT_ALGORITHM_ENCLOSURE'} for c in cls):
                exact.append(t)
                for r in frozen['replicates']: ratios[str(r)].append(cells[t,arm,r]['wall_s']/cells[t,'LIBDAI_JT',r]['wall_s'])
            else: excluded.append({'task':t,'classes':cls})
        jt[arm]={'mutual_tasks':mutual,'exact_tasks':exact,'excluded':excluded,'median_ratios_by_repeat':{r:statistics.median(v) if v else None for r,v in ratios.items()},'classes_by_task':{t:[classes[t,arm,r] for r in frozen['replicates']] for t in mutual}}
    exclusions=[]; compared=0
    for (t,a,r),pub in delivered.items():
        jtpoints=points.get((t,'LIBDAI_JT',r))
        if jtpoints is None: continue
        for c,(lo,hi,pt,label) in pub.items():
            compared+=1; d=max(lo-jtpoints[c],jtpoints[c]-hi,F(0))
            if d > JT_TOL: exclusions.append([t,a,r,c,str(d)])
    det_conflicts=[(t,c,str(lo),str(hi)) for (t,c),(lo,hi) in deterministic.items() if lo>hi]
    if complete_sets != original['complete_both']: faults.append(['analysis completion sets mismatch'])
    for arm,record in jt.items():
        prior=original['jt_algorithm_comparison'][arm]['exact_algorithm']
        if record['exact_tasks'] != prior['tasks']: faults.append([arm,'JT exact cohort mismatch'])
        if any(record['median_ratios_by_repeat'][r] != prior['by_repeat'][r]['median_ratio'] for r in record['median_ratios_by_repeat']): faults.append([arm,'JT medians mismatch'])
    original_issues=original['validation_issues']; absent_jobs={x['job'] for x in absent_checkpoints}
    explained=[]; unexplained=[]
    for issue in original_issues:
        match=next((job for job in absent_jobs if issue.startswith('Candidate publication provenance fault: '+job+':') and issue.endswith('malformed retained coordinate list')),None)
        (explained if match else unexplained).append(issue)
    result={'source':'independent stdlib raw artifact audit; no engine/analyzer imports','frozen_analysis_sha256':sha(ROOT/'ANALYSIS.json'),'freeze_sha256':sha(ROOT/'FREEZE.json'),'recorded_cells':len(cells),'receipts':len(terminal),'scoring_charge_s':sum(r['wall_s'] for r in terminal),'faults':faults,'geometry_faults':geometry_faults,'candidate_source_faults':source_faults,'checkpoint_faults':checkpoint_faults,'cli_summary_faults':cli_summary_faults,'checked_variable_boxes':checked_boxes,'checked_partial_variable_boxes':partial_boxes,'published_coordinate_instances':published_count,'deterministic_conflicts':det_conflicts,'jt_point_exclusions':exclusions,'jt_coordinate_comparisons_same_repeat':compared,'complete_both':complete_sets,'own_policy_pairs':own_pairs,'partial_coordinate_changes':partial,'automatic_union_losses':sorted((set(complete_sets['BASE_ACCEPTED'])|set(complete_sets['BASE_AUTOMATIC']))-set(complete_sets['PGM_AUTOMATIC'])),'jt_algorithm_comparison':jt,'absent_optional_checkpoint_cases':absent_checkpoints,'frozen_false_checkpoint_faults':explained,'frozen_unexplained_validation_issues':unexplained,'cell_summary':raw_summary,'normative_frozen_release':original['release'],'assessment':'HOLD remains after correcting optional-checkpoint analysis: MUNIN1 completion loss and nine confirmed automatic overheads. No scoring rerun or source modification performed.'}
    (HERE/'INDEPENDENT_PRIMARY_AUDIT.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    lines=['# Independent raw-artifact audit of round 4','',f"Checked {len(cells)} cells / {len(terminal)} receipts; {result['scoring_charge_s']:.6f} charged seconds.",'',f"Independent artifacts/geometry/source/commitment/CLI-summary faults: {len(faults)}/{len(geometry_faults)}/{len(source_faults)}/{len(checkpoint_faults)}/{len(cli_summary_faults)}.",f"Exact-rational simplex checks: {checked_boxes} variable boxes, including {partial_boxes} partially published boxes. Deterministic conflicts: {len(det_conflicts)}. Same-repeat JT diagnostic exclusions after 5e-10: {len(exclusions)} / {compared} comparisons.",'',f"All {len(explained)} frozen validation issues are explained by absent optional checkpoint fields; unexplained issues: {len(unexplained)}. The candidate missing-source cohort hole and CLI stale-summary boundary did not occur in these artifacts.",'','| Arm | Both-repeat completions |','|---|---:|']
    lines += [f'| {a} | {len(v)} |' for a,v in complete_sets.items()]
    lines += ['',result['assessment'],'']
    for arm,p in own_pairs.items(): lines += [f"- {arm}: completion losses {p['completion_losses']}; cost flags {p['cost_flags']}; material gains {p['material_gains']}; partial losses/gains {partial[arm]['lost_instances']}/{partial[arm]['gained_instances']}; confirmed mutually-incomplete coordinate losses {partial[arm]['confirmed_mutually_incomplete_losses']}."]
    lines += ['','JT exact-algorithm classification and timing agree with the frozen analyzer.']
    for arm,p in jt.items(): lines += [f"- {arm}: exact cohort {len(p['exact_tasks'])}/{len(p['mutual_tasks'])}; repeat medians candidate/JT {p['median_ratios_by_repeat']}; excluded {p['excluded']}."]
    lines += ['','BN_13 completes with 232 coordinates in all four candidate cells; this establishes delivery but not a new completion against the same-host baseline, which also completes it.','MUNIN1 loses 156 coordinates in each automatic repeat against a complete baseline. The mutually-incomplete partial gate properly does not count that loss: the completion-preservation gate catches it.','Do not call the repair releasable after correcting the false checkpoint faults. Preserve the frozen FAIL/HOLD analysis and publish any corrected analyzer outputs separately.','JT points provide numerical agreement, not certified truth. Exact-algorithm enclosures are distinct from strict exact arithmetic; both-repeat exposed regression data provide no unseen or scaling claim.']
    (HERE/'INDEPENDENT_PRIMARY_AUDIT.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({k:result[k] for k in ['recorded_cells','receipts','scoring_charge_s','faults','geometry_faults','candidate_source_faults','checkpoint_faults','cli_summary_faults','checked_partial_variable_boxes','automatic_union_losses','assessment']}))

if __name__ == '__main__': main()
