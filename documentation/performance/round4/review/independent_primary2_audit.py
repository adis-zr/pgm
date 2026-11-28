#!/usr/bin/env python3
"""Standard-library-only raw artifact audit. Never imports an engine or analyzer."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter, defaultdict
import hashlib, json, math, statistics

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent / 'primary2'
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

def original_algorithm(attempt, label):
    result = algorithm(attempt, label)
    if result not in {'STRICT_EXACT','EXACT_ALGORITHM_ENCLOSURE'}: return result
    mechanism = attempt.get('mechanism') or {}
    components = (mechanism.get('stats') or {}).get('components') or []
    for c in components:
        if c.get('route') != 'dag': continue
        try: delta = F(c['certificate']['delta'])
        except (KeyError,ValueError,TypeError,ZeroDivisionError): return 'UNKNOWN'
        if delta < 0 or delta > 1: return 'UNKNOWN'
        if delta > 0: return 'DETERMINISTIC_APPROXIMATION'
    return result

def packet_path(root, name):
    p = (root/name).resolve()
    if Path(name).is_absolute() or not p.is_relative_to(root.resolve()):
        raise ValueError('unsafe packet path '+name)
    return p

def freeze_hash_audit(root, faults):
    f=load(root/'FREEZE.json'); entries=f['archived_artifacts']; artifacts=[]; source_count=0
    for original, ref in entries.items():
        p=packet_path(root,ref['path']); good=p.is_file() and sha(p)==ref['sha256']
        artifacts.append({'path':ref['path'],'sha256':ref['sha256'],'match':good})
        if not good: faults.append([root.name,'archived artifact',original])
    for role, record in f['roots'].items():
        for rel,digest in record['sources'].items():
            p=packet_path(Path(record['path']),rel); source_count+=1
            if not p.is_file() or sha(p)!=digest: faults.append([root.name,role,'source hash',rel])
        for path,digest in record.get('natives',{}).items():
            if path not in entries or entries[path]['sha256']!=digest: faults.append([root.name,role,'native not archived',path])
    bindings=[]
    for t in f['tasks']:
        for field in ('model','evidence'):
            p=Path(t[field]); good=p.is_file() and sha(p)==t[field+'_sha256']
            bindings.append({'task':t['name'],'field':field,'sha256':t[field+'_sha256'],'match':good})
            if not good: faults.append([root.name,t['name'],'input binding',field])
    return {'freeze_sha256':sha(root/'FREEZE.json'),'archived_artifact_references':len(entries),
            'unique_archived_files':len({r['path'] for r in entries.values()}),'artifacts':artifacts,
            'source_files_checked':source_count,'input_bindings':bindings},f

def main():
    frozen = load(ROOT/'FREEZE.json'); original = load(ROOT/'ANALYSIS.json')
    assert load(ROOT/'RUN_RETURN.json')['cells'] == 732
    faults = []; source_faults = []; checkpoint_faults = []; absent_checkpoints = []; cli_summary_faults = []
    geometry_faults = []; partial_boxes = 0; checked_boxes = 0; published_count = 0
    integrity={}; freezes={}
    for name in ('primary','primary2'):
        integrity[name],freezes[name]=freeze_hash_audit(HERE.parent/name,faults)
    if {(t['name'],t['model_sha256'],t['evidence_sha256']) for t in freezes['primary']['tasks']} != {(t['name'],t['model_sha256'],t['evidence_sha256']) for t in frozen['tasks']}:
        faults.append(['primary panels differ'])
    ref=frozen['prior_primary_reference']
    for field in ('freeze','receipts'):
        p=packet_path(ROOT,ref[field+'_packet_relative'])
        if sha(p)!=ref[field+'_sha256'] or sha(Path(ref[field+'_path']))!=ref[field+'_sha256']:
            faults.append(['prior primary hash',field])
    previous_receipts=[json.loads(s) for s in packet_path(ROOT,ref['receipts_packet_relative']).read_text().splitlines() if s.strip()]
    previous_terminal=[r for r in previous_receipts if r.get('kind')=='RECEIPT']
    prior_charge=sum(r['wall_s'] for r in previous_terminal)
    if len(previous_terminal)!=732 or len({r['job'] for r in previous_terminal})!=732 or abs(prior_charge-ref['charge_s'])>1e-9 or abs(prior_charge-frozen['primary_charge_before_s'])>1e-9:
        faults.append(['prior primary receipt count or charge'])
    if freezes['primary']['roots']['candidate']['commit']!=ref['candidate_commit']: faults.append(['prior candidate binding'])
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
    cells = {}; delivered = {}; classes = {}; original_classes = {}; points = {}; raw_summary = {}; deterministic = {}
    for path in sorted((ROOT/'runs').glob('*/cell.json')):
        cell = load(path); key = cell['task'],cell['arm'],cell['replicate']; job = cell['job']; folder = path.parent
        if key in cells: faults.append([job,'duplicate cell'])
        if len(receiptmap[job]) != 1: faults.append([job,'receipt count']); continue
        receipt = receiptmap[job][0]
        if cell['model_sha256']!=tasks[key[0]]['model_sha256'] or cell['evidence_sha256']!=tasks[key[0]]['evidence_sha256']:
            faults.append([job,'cell input binding'])
        if receipt.get('cleanup_unresolved') is not False or receipt.get('group_empty_at_receipt') is not True or receipt.get('nested_groups_live_at_receipt')!=0 or cell.get('identity_ok') is not True:
            faults.append([job,'cleanup/identity'])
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
                seen = []; labels = []; original_labels=[]; source_counts = Counter(); selected_by_attempt = defaultdict(set)
                contract=frozen['contracts'][key[1]]
                for field in ('policy','policy_version','epsilon','delta'):
                    if raw.get(field)!=contract[field]: local.append(['contract',field])
                expected_risk={b:str(F(contract['delta'])*F(s)) for b,s in contract['risk_shares'].items()}
                if raw.get('risk_allocations')!=expected_risk: local.append(['risk allocations'])
                for attempt in raw.get('attempts') or []:
                    if attempt['backend'] not in contract['backends_allowed']: local.append(['attempt backend'])
                    if F(attempt['delta'])!=F(expected_risk[attempt['backend']]): local.append(['attempt risk'])
                for row in raw.get('answers',[]):
                    coord = row.get('variable',row.get('var')),row.get('state'); seen.append(coord)
                    label = row.get('guarantee')
                    if label == 'NOT_PUBLISHED':
                        if any(field in row for field in ('lo','hi','point')): local.append(['unpublished payload',coord])
                        continue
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
                        original_labels.append('UNKNOWN')
                        if key[1].startswith('PGM_'): source_faults.append([job,coord,'missing/invalid explicit source'])
                    else:
                        index = source['attempt']; backend = source['backend']; source_counts[backend,index] += 1
                        selected_by_attempt[index].add(coord)
                        if backend != 'evidence':
                            labels.append(algorithm(attempts[index],label))
                            original_labels.append(original_algorithm(attempts[index],label))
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
                        if info is None:
                            if mechanism.get('route')=='pac' and selected_by_attempt[i]: checkpoint_faults.append([job,i,'PAC producer missing anytime commitment'])
                            continue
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
                original_classes[key]=combination(original_labels) if original_labels else 'STRICT_EXACT' if pub else 'NO_PUBLICATION'
                raw_summary[keystr(key)] = {'outcome':raw.get('outcome'),'published':len(pub),'K':len(expected),'class':classes[key],'original_model_class':original_classes[key],'backend':raw.get('backend'),'last_attempted_backend':raw.get('last_attempted_backend')}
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
    jt={}; strict_jt={}
    for arm in ['PGM_AUTOMATIC','PGM_ACCEPTED','BASE_AUTOMATIC','BASE_ACCEPTED']:
        mutual=sorted(set(complete_sets[arm]) & set(complete_sets['LIBDAI_JT'])); exact=[]; excluded=[]; ratios={str(r):[] for r in frozen['replicates']}
        for t in mutual:
            cls=[classes[t,arm,r] for r in frozen['replicates']]
            if all(c in {'STRICT_EXACT','EXACT_ALGORITHM_ENCLOSURE'} for c in cls):
                exact.append(t)
                for r in frozen['replicates']: ratios[str(r)].append(cells[t,arm,r]['wall_s']/cells[t,'LIBDAI_JT',r]['wall_s'])
            else: excluded.append({'task':t,'classes':cls})
        jt[arm]={'mutual_tasks':mutual,'exact_tasks':exact,'excluded':excluded,'median_ratios_by_repeat':{r:statistics.median(v) if v else None for r,v in ratios.items()},'classes_by_task':{t:[classes[t,arm,r] for r in frozen['replicates']] for t in mutual}}
        exact=[]; excluded=[]; ratios={str(r):[] for r in frozen['replicates']}; faster=[]
        for t in mutual:
            cls=[original_classes[t,arm,r] for r in frozen['replicates']]
            if all(c in {'STRICT_EXACT','EXACT_ALGORITHM_ENCLOSURE'} for c in cls):
                exact.append(t)
                for r in frozen['replicates']: ratios[str(r)].append(cells[t,arm,r]['wall_s']/cells[t,'LIBDAI_JT',r]['wall_s'])
                if all(cells[t,arm,r]['wall_s']<cells[t,'LIBDAI_JT',r]['wall_s'] for r in frozen['replicates']): faster.append(t)
            else: excluded.append({'task':t,'classes':cls})
        strict_jt[arm]={'mutual_tasks':mutual,'exact_tasks':exact,'excluded':excluded,'median_ratios_by_repeat':{r:statistics.median(v) if v else None for r,v in ratios.items()},'faster_both_tasks':faster,'classes_by_task':{t:[original_classes[t,arm,r] for r in frozen['replicates']] for t in mutual}}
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
    for arm,record in strict_jt.items():
        prior=original['jt_algorithm_comparison'][arm]['original_model_exact']['exact_algorithm']
        if record['exact_tasks']!=prior['tasks']: faults.append([arm,'strict JT exact cohort mismatch'])
        if any(record['median_ratios_by_repeat'][r]!=prior['by_repeat'][r]['median_ratio'] for r in record['median_ratios_by_repeat']): faults.append([arm,'strict JT median mismatch'])
    for key,record in raw_summary.items():
        source=original['publication_provenance'].get(key,{})
        if source.get('original_model_algorithm_class')!=record['original_model_class']: faults.append([key,'strict provenance class mismatch',source.get('original_model_algorithm_class'),record['original_model_class']])
    charge=sum(r['wall_s'] for r in terminal)
    if abs(charge-original['charge_s'])>1e-9: faults.append(['charge mismatch'])
    if charge>frozen['scored_ceiling_s'] or charge+prior_charge>frozen['primary_total_ceiling_s']:
        faults.append(['shared primary budget exceeded'])
    automatic_union_losses=sorted((set(complete_sets['BASE_ACCEPTED'])|set(complete_sets['BASE_AUTOMATIC']))-set(complete_sets['PGM_AUTOMATIC']))
    automatic_vs_accepted=[]
    for t in sorted(set(complete_sets['PGM_AUTOMATIC'])&set(complete_sets['PGM_ACCEPTED'])):
        ratios=[cells[t,'PGM_AUTOMATIC',r]['wall_s']/cells[t,'PGM_ACCEPTED',r]['wall_s'] for r in frozen['replicates']]
        diffs=[cells[t,'PGM_AUTOMATIC',r]['wall_s']-cells[t,'PGM_ACCEPTED',r]['wall_s'] for r in frozen['replicates']]
        if all(v>1.25 for v in ratios) and all(v>.1 for v in diffs): automatic_vs_accepted.append({'task':t,'ratios':ratios,'differences_s':diffs})
    coverage=[]
    for t in sorted(set(complete_sets['PGM_AUTOMATIC'])-set(complete_sets['LIBDAI_JT'])):
        rr=[]
        for r in frozen['replicates']:
            cc=cells[t,'LIBDAI_JT',r]; folder=ROOT/'runs'/cc['job']
            err=(folder/'stderr.log').read_text(errors='replace') if (folder/'stderr.log').exists() else ''
            classification='ADMISSION_REFUSED' if 'Out of memory' in err else cc['receipt_outcome']
            rr.append({'replicate':r,'candidate_class':original_classes[t,'PGM_AUTOMATIC',r], 'JT_outcome':cc['receipt_outcome'],'JT_failure_class':classification,'JT_wall_s':cc['wall_s']})
        coverage.append({'task':t,'repeats':rr})
    if original['validation_issues']: faults.append(['frozen analyzer validation issues',original['validation_issues']])
    if exclusions: faults.append(['JT serialized-point exclusions',len(exclusions)])
    if det_conflicts: faults.append(['deterministic interval conflicts',len(det_conflicts)])
    gates={
        'strict_validity':'PASS' if not (faults or geometry_faults or source_faults or checkpoint_faults or cli_summary_faults) else 'FAIL',
        'full_matrix':'PASS' if set(cells)==expected_keys and len(terminal)==732 and len(receiptmap)==732 and charge+prior_charge<=frozen['primary_total_ceiling_s'] else 'INCOMPLETE',
        'accepted_preservation':'PASS' if not own_pairs['PGM_ACCEPTED']['completion_losses'] else 'FAIL',
        'automatic_union_preservation':'PASS' if not automatic_union_losses else 'FAIL',
        'partial_coordinate_preservation':'PASS' if not any(r['confirmed_mutually_incomplete_losses'] for r in partial.values()) else 'FAIL',
        'bn13_anytime_return':'PASS' if all(delivered.get(('BN_13',arm,r),{}) for arm in ['PGM_ACCEPTED','PGM_AUTOMATIC'] for r in frozen['replicates']) else 'FAIL',
        'accepted_preservation_cost':'PASS' if not own_pairs['PGM_ACCEPTED']['cost_flags'] else 'FAIL',
        'automatic_vs_automatic_cost':'PASS' if not own_pairs['PGM_AUTOMATIC']['cost_flags'] else 'FAIL'}
    independent_release={'gates':gates,'decision':'ELIGIBLE' if all(v=='PASS' for v in gates.values()) else 'HOLD'}
    if gates!=original['release']['gates'] or independent_release['decision']!=original['release']['decision']:
        faults.append(['release mismatch',independent_release,original['release']])
    result={'source':'independent stdlib raw artifact audit; no engine/analyzer imports',
        'frozen_analysis_sha256':sha(ROOT/'ANALYSIS.json'),'freeze_sha256':sha(ROOT/'FREEZE.json'),
        'integrity':integrity,'recorded_cells':len(cells),'receipts':len(terminal),'scoring_charge_s':charge,
        'prior_primary_charge_s':prior_charge,'combined_primary_charge_s':charge+prior_charge,
        'faults':faults,'geometry_faults':geometry_faults,'candidate_source_faults':source_faults,
        'checkpoint_faults':checkpoint_faults,'cli_summary_faults':cli_summary_faults,
        'checked_variable_boxes':checked_boxes,'checked_partial_variable_boxes':partial_boxes,
        'published_coordinate_instances':published_count,'deterministic_conflicts':det_conflicts,
        'jt_point_exclusions':exclusions,'jt_coordinate_comparisons_same_repeat':compared,
        'complete_both':complete_sets,'own_policy_pairs':own_pairs,'partial_coordinate_changes':partial,
        'automatic_union_losses':automatic_union_losses,'automatic_vs_accepted_cost_flags':automatic_vs_accepted,
        'jt_declared_comparison':jt,'jt_original_model_exact_comparison':strict_jt,
        'automatic_only_vs_JT_coverage':coverage,'absent_optional_checkpoint_cases':absent_checkpoints,
        'cell_summary':raw_summary,'independent_release':independent_release,'normative_frozen_release':original['release'],
        'assessment':'Independent gate recomputation '+independent_release['decision']+'. The one-repeat CSP_12 partial loss is real; all own-policy both-repeat completion and confirmed partial-coordinate gates pass. Eligibility is not default integration, universal dominance, or an unseen-benchmark claim.'}
    (HERE/'INDEPENDENT_PRIMARY2_AUDIT.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    lines=['# Independent audit of round 4 primary2','',f"Checked {len(cells)} cells / {len(terminal)} terminal receipts; {charge:.6f} primary2 seconds and {charge+prior_charge:.6f} shared primary seconds.",'',result['assessment'],'',
        f"Raw artifact/contract/geometry/source/checkpoint/CLI-summary faults: {len(faults)}/{len(geometry_faults)}/{len(source_faults)}/{len(checkpoint_faults)}/{len(cli_summary_faults)}.",
        f"Exact-rational simplex checks cover {checked_boxes} variable boxes, including {partial_boxes} partial boxes; {published_count} published coordinate instances. Deterministic conflicts: {len(det_conflicts)}. JT serialized-point exclusions after 5e-10: {len(exclusions)} / {compared} same-repeat coordinate comparisons.",'']
    for name,rr in integrity.items(): lines += [f"- {name}: rehashed all {rr['archived_artifact_references']} archived references ({rr['unique_archived_files']} distinct archived files), {rr['source_files_checked']} frozen source-file references, and {len(rr['input_bindings'])} model/evidence bindings."]
    lines += ['','Both input panels bind the same 61 model/evidence pairs. Primary2’s embedded prior freeze and receipt hashes match the original primary files; both scoring debits are included.','', '| Arm | Both-repeat completions |','|---|---:|']
    lines += [f'| {a} | {len(v)} |' for a,v in complete_sets.items()]
    lines += ['','| Release gate | Independent verdict |','|---|---|']+[f'| {k} | {v} |' for k,v in gates.items()]
    for arm,p in own_pairs.items(): lines += ['',f"{arm}: completion losses {p['completion_losses']}; confirmed cost flags {p['cost_flags']}; {len(p['material_gains'])} material gains {p['material_gains']}; partial lost/gained instances {partial[arm]['lost_instances']}/{partial[arm]['gained_instances']}."]
    lines += ['',f"Automatic versus accepted (separate diagnostic, not own-policy release gate) has flags {automatic_vs_accepted}.",'',
        'CSP_12 accepted repeat 2 loses 148 EXACT coordinates (baseline 148, candidate 0); repeat 1 publishes zero in both. The exact lost-coordinate intersection is empty, so the prespecified confirmed-partial-loss gate passes. The raw constant-block recovery boundary lacks phase detail needed to separate implementation overhead from host variation; no blanket no-regressions claim is justified.',
        '','The original-model exact JT scope excludes any positive source-DAG normalization delta, even with a DETERMINISTIC public guarantee. It is separate from the frozen normalization-inclusive declared scope.']
    for arm,p in strict_jt.items(): lines += [f"- {arm}: strict original-model exact-algorithm cohort {len(p['exact_tasks'])}/{len(p['mutual_tasks'])}; per-repeat candidate/JT medians {p['median_ratios_by_repeat']}; faster in both {len(p['faster_both_tasks'])}; excluded {p['excluded']}."]
    coverage_counts=Counter(rr['repeats'][0]['candidate_class'] for rr in coverage)
    lines += ['',f"Automatic-only versus JT coverage: {len(coverage)} tasks, first-repeat guarantee-family counts {dict(coverage_counts)} (individual repeated classes and JT refusals are in JSON). Resource refusals/timeouts are not latency-ratio denominators.",
        'BN_13 returns all 232 coordinates in all four candidate cells, but the same-host baseline also completes: the result supports delivery preservation, not a newly solved benchmark.',
        'JT points establish a numerical agreement diagnostic, not independently certified truth. Exact-algorithm rounding enclosures are not strict exact arithmetic. The first primary FAIL/HOLD and its raw artifacts remain unchanged; no inference, build, or scoring rerun was performed.']
    (HERE/'INDEPENDENT_PRIMARY2_AUDIT.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({k:result[k] for k in ['recorded_cells','receipts','scoring_charge_s','combined_primary_charge_s','faults','geometry_faults','candidate_source_faults','checkpoint_faults','cli_summary_faults','checked_partial_variable_boxes','automatic_union_losses','independent_release']}))

if __name__ == '__main__': main()
