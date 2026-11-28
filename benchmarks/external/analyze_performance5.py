#!/usr/bin/env python3
"""Recompute round5 from hash-bound raw results and unique terminal receipts."""
from __future__ import annotations
import argparse
from collections import Counter,defaultdict
import csv
from fractions import Fraction as F
import html
import json
import math
from pathlib import Path
import statistics

if __package__:
    from . import run_performance5 as runner
    from . import analyze_performance4 as prior
else:
    import run_performance5 as runner
    import analyze_performance4 as prior
h=runner.checks
median=prior.median
_source_path=prior._source_path
_relocate_task=prior._relocate_task



def launch_environment(frozen,arm):
    root=frozen['roots'][runner.ROOT_KEYS.get(arm,'candidate')]
    return dict(PYTHONPATH=str(Path(root['path'])/'src'),PGM_NATIVE_CACHE=root['native_cache'],
        CC=frozen['compilers']['CC'],CXX=frozen['compilers']['CXX'],PYTHONHASHSEED='0',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')


def launch_supervisor(frozen,task,arm,repeat,folder,command):
    env=launch_environment(frozen,arm);candidate=Path(frozen['roots']['candidate']['path'])
    return [frozen['runtime_python'],str(candidate/'benchmarks/external/strict_supervisor.py'),
        '--ledger',str(folder.parent.parent/'RECEIPTS.jsonl'),'--scope','query_adaptivity5_'+frozen['cohort'],
        '--job',runner.job_name(task,arm,repeat),'--timeout',str(task.get('outer_seconds',frozen.get('budget_s',20))),
        '--mem-gib','3','--interval','.01','--cwd',str(candidate),'--stdout',str(folder/'stdout.log'),'--stderr',str(folder/'stderr.log'),
        '--env','PYTHONPATH='+env['PYTHONPATH'],'--env','PGM_NATIVE_CACHE='+env['PGM_NATIVE_CACHE'],'--',*command]


def query_coordinate_preservation(rows,delivered,tasks,reps,missing=()):
    """No completion label can hide a repeated loss of a requested coordinate."""
    bykey={(r['task'],r['arm'],r['replicate']):r for r in rows};losses=[];per_repeat=[]
    for name in sorted(tasks):
        lost=[]
        for repeat in reps:
            a=(name,'PGM_AUTOMATIC',repeat);b=(name,'BASE_AUTOMATIC',repeat)
            if a not in bykey or b not in bykey:continue
            keys=set(delivered.get(b,{}))-set(delivered.get(a,{}));lost.append(keys)
            if keys:per_repeat.append(dict(task=name,replicate=repeat,coordinates=sorted(keys)))
        confirmed=set.intersection(*lost) if len(lost)==len(reps) and lost else set()
        if confirmed:losses.append(dict(task=name,coordinates=sorted(confirmed),replicates=list(reps)))
    return dict(decision='INCOMPLETE' if missing else 'FAIL' if losses else 'PASS',confirmed_losses=losses,
        all_per_replicate_losses=per_repeat,definition='Same requested original coordinate absent from candidate delivery in both repeats, irrespective of completion labels.')

def checked_receipt(receipt,outer):
    wall=receipt.get('wall_s')
    return (type(wall) in (int,float) and math.isfinite(wall) and 0<=wall<=outer
            and receipt.get('outcome')=='COMPLETED' and receipt.get('returncode')==0
            and receipt.get('cleanup_unresolved') is False and receipt.get('group_empty_at_receipt') is True
            and receipt.get('nested_groups_live_at_receipt')==0)


def work_record(raw):
    """Retain measured counts and query diagnostics, never invent missing work."""
    counters=[];scopes=[];diagnostics=[];producers=Counter();mechanisms=[]
    for index,attempt in enumerate(raw.get('attempts') or []):
        mechanism=attempt.get('mechanism') or {}
        mechanisms.append(dict(attempt=index,backend=attempt.get('backend'),outcome=attempt.get('outcome'),configuration=attempt.get('configuration'),mechanism=mechanism))
        if mechanism.get('query_scope') is not None:scopes.append(dict(attempt=index,backend=attempt.get('backend'),**mechanism['query_scope']))
        scope=mechanism.get('query_scope') or {}
        diagnostic_source=scope if 'candidate_worst_radius_before_publication' in scope else mechanism
        if 'candidate_worst_radius_before_publication' in diagnostic_source:
            diagnostics.append(dict(attempt=index,backend=attempt.get('backend'),radius=diagnostic_source.get('candidate_worst_radius_before_publication'),note=diagnostic_source.get('candidate_radius_note'),scope=scope,published_answer=False))
        def visit(value,path):
            if isinstance(value,dict):
                if 'counters' in value and isinstance(value['counters'],dict):
                    counters.append(dict(attempt=index,path=path+['counters'],values=value['counters']))
                for key,sub in value.items():
                    if key!='counters':visit(sub,path+[str(key)])
            elif isinstance(value,list):
                for i,sub in enumerate(value):visit(sub,path+[str(i)])
        visit(mechanism,['mechanism'])
    for row in raw.get('answers') or []:
        if row.get('guarantee') in (None,'NONE','NOT_PUBLISHED'):continue
        source=row.get('source') or {};producers[source.get('backend','UNKNOWN')]+=1
    return dict(planning=raw.get('planning'),dispatch=raw.get('dispatch'),actual_producers=dict(producers),
        phase_timings=raw.get('phase_timings'),attempt_mechanisms=mechanisms,physical_counter_records=counters,query_scopes=scopes,
        nonpublishing_candidate_radii=diagnostics,
        interpretation='Counter paths are retained separately because discovery and executed plans may repeat records. Diagnostic radii are not published answers and are never counted as completions.')



def check_archived_identity(root,frozen,issues):
    """Authenticate executed bytes using packet copies; no creator path access."""
    root=Path(root).resolve();archives=frozen.get('archived_artifacts') or {}
    required={frozen['libdai_binary']:frozen['libdai_sha256'],frozen['libdai_qualification_path']:frozen['libdai_qualification_sha256']}
    for record in frozen['roots'].values():
        for original,digest in record['natives'].items():
            if original in required and required[original]!=digest:issues.append('Conflicting executed artifact identity:'+original)
            required[original]=digest
    missing=sorted(set(required)-set(archives));checked=[]
    for original in missing:issues.append('Executed artifact absent from packet:'+original)
    for original,record in sorted(archives.items()):
        relative=Path(record.get('path',''));path=(root/relative).resolve()
        if relative.is_absolute() or not path.is_relative_to(root) or not path.is_file():
            issues.append('Unsafe/missing archived artifact:'+original);continue
        digest=h.sha(path)
        if digest!=record.get('sha256') or (original in required and digest!=required[original]):issues.append('Archived artifact hash differs:'+original)
        checked.append(dict(path=str(relative),sha256=digest))
    sources=frozen['roots']['candidate'].get('sources') or {}
    if not sources:issues.append('Missing candidate source closure')
    for relative,digest in sources.items():
        path=(runner.REPO/relative).resolve()
        if Path(relative).is_absolute() or not path.is_relative_to(runner.REPO.resolve()) or not path.is_file() or h.sha(path)!=digest:issues.append('Restored candidate source differs:'+relative)
    for name,digest in frozen.get('input_manifests',{}).items():
        path=runner.HERE/name
        if Path(name).name!=name or not path.is_file() or h.sha(path)!=digest:issues.append('Input manifest differs:'+name)
    return dict(required_artifacts=len(required),archived_artifacts=len(archives),verified_packet_files=checked,
                candidate_source_files=len(sources),input_manifests=len(frozen.get('input_manifests',{})),
                scope='Packet binary/source/build/qualification hashes and restored candidate closure. Baseline source identity is recorded at launch and preserved in the Git bundle; no creator path is read.')

def analyze(root):
    root=Path(root);frozen=json.loads((root/'FREEZE.json').read_text())
    if frozen.get('schema')!='PGM_QUERY_ADAPTIVITY_5':raise ValueError('Not round5 freeze')
    issues=[];faults=[]
    archive_identity=check_archived_identity(root,frozen,issues)
    for name,digest in frozen['harness_files'].items():
        if h.sha(runner.HERE/name)!=digest:issues.append('Frozen harness differs:'+name)
    tasks={task['name']:_relocate_task(task,frozen) for task in frozen['tasks']}
    if len(tasks)!=len(frozen['tasks']):issues.append('Duplicate task names')
    arms=frozen['arms'];reps=frozen['replicates']
    expected={(name,arm,repeat) for name in tasks for arm in arms for repeat in reps}
    rows=[json.loads(path.read_text()) for path in sorted((root/'runs').glob('*/cell.json'))]
    keys=[(r['task'],r['arm'],r['replicate']) for r in rows]
    if len(keys)!=len(set(keys)):issues.append('Duplicate cell keys')
    missing=sorted(expected-set(keys));extra=sorted(set(keys)-expected)
    if extra:issues.append('Unexpected cells')
    receipts=h.receipts(root/'RECEIPTS.jsonl');byreceipt=defaultdict(list)
    for receipt in receipts:
        byreceipt[receipt.get('job')].append(receipt)
        for metric in ('wall_s','peak_tree_rss_bytes'):
            value=receipt.get(metric)
            if type(value) not in (int,float) or not math.isfinite(value) or value<0:issues.append('Invalid receipt metric:'+str(receipt.get('job'))+':'+metric)
    if len({r.get('jid') for r in receipts})!=len(receipts):issues.append('Duplicate receipt ids')
    extra_receipts=sorted(set(byreceipt)-{r['job'] for r in rows})
    if extra_receipts:issues.append('Receipt without scored cell')
    published={};delivered={};raw_results={};points={};work={};censored=[]
    for row in rows:
        key=(row['task'],row['arm'],row['replicate']);job=row['job']
        if key not in expected:continue
        task=tasks[row['task']];folder=root/'runs'/job
        if job!=runner.job_name(task,row['arm'],row['replicate']):issues.append('Unsafe or mismatching job:'+job);continue
        terminal=byreceipt.get(job,[])
        if len(terminal)!=1:issues.append('Not one terminal receipt:'+job);continue
        receipt=terminal[0]
        if any(row.get(ck)!=receipt.get(rk) for rk,ck in (('wall_s','wall_s'),('outcome','receipt_outcome'),('returncode','returncode'),('peak_tree_rss_bytes','peak_rss_bytes'),('jid','receipt_jid'))):issues.append('Cell/receipt mismatch:'+job)
        if row.get('identity_ok') is not True:issues.append('Recorded identity failed:'+job)
        if receipt.get('cleanup_unresolved') is not False or receipt.get('group_empty_at_receipt') is not True or receipt.get('nested_groups_live_at_receipt')!=0:issues.append('Unresolved cleanup:'+job)
        artifact_ok=True
        required_artifacts={'launch.json','stdout.log','stderr.log','supervisor.log'}
        if (folder/'result.json').is_file():required_artifacts.add('result.json')
        if not required_artifacts<=set(row.get('artifact_sha256',{})):
            issues.append('Missing artifact hash:'+job);artifact_ok=False
        for name,digest in row.get('artifact_sha256',{}).items():
            if Path(name).name!=name or not (folder/name).is_file() or h.sha(folder/name)!=digest:issues.append('Artifact changed:'+job+':'+name);artifact_ok=False
        try:
            input_ok=all(h.sha(task[k])==task[k+'_sha256']==row.get(k+'_sha256') for k in ('model','evidence'))
            if task.get('requested_coordinates') is not None and runner.coordinate_hash(task['requested_coordinates'])!=task.get('query_sha256'):input_ok=False
        except OSError:input_ok=False
        if not input_ok:issues.append('Input/query binding failed:'+job)
        try:
            launch=json.loads((folder/'launch.json').read_text())
            frozen_task=next(t for t in frozen['tasks'] if t['name']==task['name'])
            if launch.get('task')!=frozen_task or launch.get('arm')!=row['arm'] or launch.get('replicate')!=row['replicate']:raise ValueError('launch metadata differs')
            original_folder=Path(launch['command'][launch['command'].index('--output')+1]).parent if '--output' in launch['command'] else Path(launch['command'][3]).parent
            expected_command=runner.command(frozen,frozen_task,row['arm'],row['replicate'],original_folder)
            if launch.get('command')!=expected_command:raise ValueError('command differs from frozen contract')
            expected_environment=launch_environment(frozen,row['arm'])
            if launch.get('environment')!=expected_environment:raise ValueError('environment differs from arm source/native identity')
            expected_supervisor=launch_supervisor(frozen,frozen_task,row['arm'],row['replicate'],original_folder,expected_command)
            if launch.get('supervisor')!=expected_supervisor:raise ValueError('supervisor contract differs')
        except (ValueError,KeyError,StopIteration,OSError) as error:issues.append('Launch binding failed:'+job+':'+str(error))
        checked=runner.read_cell(frozen,task,row['arm'],row['replicate'],folder,receipt,row.get('identity_ok') is True)
        for field in ('output_valid','contract_valid','all_queries_returned','complete_within_contract','published','K'):
            if checked.get(field)!=row.get(field):issues.append('Recomputed '+field+' differs:'+job)
        outer=task.get('outer_seconds',20)
        if row['arm'] in runner.POLICIES and (folder/'result.json').is_file():
            raw=json.loads((folder/'result.json').read_text());raw_results[key]=raw;work[job]=work_record(raw)
            pubs=checked.get('published_rows') or {};published[key]=pubs
            cards,evidence=h.metadata(task)
            simplex=prior.partial_simplex_faults(pubs,cards,evidence)
            if simplex:issues.append('Partial simplex fault:'+job)
            if not checked.get('output_valid') or not checked.get('contract_valid'):faults.append(dict(job=job,validation_faults=checked.get('validation_faults'),contract_faults=checked.get('contract_faults'),error=checked.get('validation_error')))
            if input_ok and artifact_ok and row.get('identity_ok') is True and checked.get('output_valid') and checked.get('contract_valid') and checked_receipt(receipt,outer):delivered[key]=pubs
        elif row['arm'].startswith('LIBDAI'):
            if checked.get('censored_output'):censored.append(dict(job=job,reason=checked.get('censored_reason')))
            elif checked.get('output_valid'):points[key]=h.read_mar(folder/'output.MAR',task)
            elif receipt.get('outcome')=='COMPLETED':faults.append(dict(job=job,error=checked.get('validation_error')))
        elif receipt.get('outcome')=='COMPLETED':issues.append('Completed PGM cell lacks readable output:'+job)
        if not input_ok or not artifact_ok:row['complete_within_contract']=False
    if faults:issues.append('Raw output or contract faults')
    cross={}
    for (name,arm,rep),pubs in published.items():cross[(tasks[name].get('original_task',name),arm+':'+tasks[name].get('profile','all20'),rep)]=pubs
    det,pac=prior.interval_conflicts(cross)
    if det:issues.append('Conflicting deterministic intervals')
    # Candidate force arms receive the same provenance checks as normal candidate arms.
    alias=lambda key:(key[0],'PGM_'+key[1] if key[1].startswith('FORCE_') else key[1],key[2])
    provenance=prior.publication_provenance({alias(k):v for k,v in raw_results.items()},{alias(k):v for k,v in delivered.items()},issues)
    jt=[];bykey={(row['task'],row['arm'],row['replicate']):row for row in rows}
    for key,pubs in published.items():
        name,arm,rep=key;jtkey=(name,'LIBDAI_JT',rep)
        if not bykey.get(jtkey,{}).get('complete_within_contract'):continue
        point=points.get(jtkey,{});outside=0;count=0;maximum=F(0)
        for coord,row in pubs.items():
            c=tuple(map(int,coord.split(':')))
            if c not in point:continue
            d=max(F(row['lo'])-F(str(point[c])),F(str(point[c]))-F(row['hi']),F(0));maximum=max(maximum,d);outside+=d>prior.ALLOWANCE;count+=1
        jt.append(dict(task=name,arm=arm,replicate=rep,coordinates=count,outside_after_allowance=outside,max_distance=float(maximum)))
        if outside:issues.append('JT disagreement:'+runner.job_name(tasks[name],arm,rep))
    sets=prior.complete_sets(rows,tasks,arms,reps)
    pairs={name:prior.compare_pair(rows,tasks,reps,*pair) for name,pair in prior.PAIRS.items() if all(arm in arms for arm in pair)}
    full=(not missing and not extra and len(rows)==len(expected)==frozen['expected_cells'] and len(receipts)==len(expected))
    charge=sum(r['wall_s'] for r in receipts if type(r.get('wall_s')) in (int,float) and math.isfinite(r['wall_s']) and r['wall_s']>=0)
    if charge>frozen['scored_ceiling_s']:issues.append('Scoring ceiling exceeded')
    if frozen['cohort']=='all_marginal':
        preservation=prior.preservation_decisions(sets,missing)
        partial=prior.confirmed_partial_losses(rows,delivered,tasks,reps,missing)
        gates={'accepted_preservation':preservation['accepted']['decision'],'automatic_union_preservation':preservation['automatic']['decision'],'partial_preservation':partial['decision']}
        for pair in ('accepted_preservation','automatic_vs_automatic'):gates[pair+'_cost']='INCOMPLETE' if not full else 'FAIL' if pairs[pair]['cost_flags'] else 'PASS'
        anytime=prior.anytime_return_gate(frozen,rows,raw_results,delivered,missing)
        gates['bn13_anytime_return']=anytime['decision']
        query=None
    else:
        losses=sorted(set(sets.get('BASE_AUTOMATIC',[]))-set(sets.get('PGM_AUTOMATIC',[])))
        preservation=dict(automatic=dict(decision='INCOMPLETE' if missing else 'FAIL' if losses else 'PASS',losses=losses,gains=sorted(set(sets.get('PGM_AUTOMATIC',[]))-set(sets.get('BASE_AUTOMATIC',[])))))
        partial=query_coordinate_preservation(rows,delivered,tasks,reps,missing)
        gates={'query_preservation':preservation['automatic']['decision'],'query_partial_preservation':partial['decision'],'query_overhead':'INCOMPLETE' if not full else 'FAIL' if pairs['automatic_vs_automatic']['cost_flags'] else 'PASS'}
        query=query_analysis(rows,tasks,reps,sets,work,provenance)
        anytime=None
    gates.update(validity='FAIL' if issues else 'PASS' if full else 'INCOMPLETE',completeness='PASS' if full else 'INCOMPLETE')
    result=dict(schema='PGM_QUERY_ADAPTIVITY_ANALYSIS_5',cohort=frozen['cohort'],freeze_sha256=h.sha(root/'FREEZE.json'),
        expected_cells=len(expected),recorded_cells=len(rows),terminal_receipts=len(receipts),missing_cells=missing,extra_cells=extra,extra_receipts=extra_receipts,
        validity=gates['validity'],completeness=gates['completeness'],validation_issues=sorted(set(issues)),artifact_faults=faults,
        charge_s=charge,scored_ceiling_s=frozen['scored_ceiling_s'],complete_both=sets,
        one_replicate_only={arm:sorted(name for name in tasks if sum(bool(bykey.get((name,arm,rep),{}).get('complete_within_contract')) for rep in reps)==1) for arm in arms},
        same_host_preservation=preservation,partial_preservation=partial,pairs=pairs,anytime_return=anytime,
        material_gain=prior.material_end_to_end_gains(pairs,tasks),publication_provenance=provenance,
        query_analysis=query,work_and_decisions=work,censored_comparators=censored,deterministic_conflicts=det,pac_conflicts=pac,
        archived_identity=archive_identity,
        geometry=dict(published_coordinate_instances=sum(len(p) for p in published.values()),jt_coordinate_comparisons=sum(r['coordinates'] for r in jt),jt_outside=sum(r['outside_after_allowance'] for r in jt)),
        jt_agreement=jt,release=dict(decision='ELIGIBLE' if all(value=='PASS' for value in gates.values()) else 'HOLD',gates=gates),
        limitations=['All61 models are exposed; new query contracts are not unseen models.','Forced methods are hindsight comparators under the same contract/risk shares, not deployable routing.','libDAI latency comparisons use only full all-marginal requests; BP is point-only.','Independent budget requests are not checkpoints of one trajectory; no pathwise monotonicity.','Diagnostic CS radii are not additional answers.','No tested method succeeded means unresolved under the tested allowance, not intrinsic hardness.'])
    if frozen['cohort']=='all_marginal':result['jt_algorithm_comparison']=prior.jt_algorithm_comparison(rows,tasks,reps,provenance,missing)
    return frozen,rows,result


def query_analysis(rows,tasks,reps,sets,work,provenance):
    bykey={(row['task'],row['arm'],row['replicate']):row for row in rows};records=[]
    for name,task in sorted(tasks.items()):
        auto=name in sets.get('PGM_AUTOMATIC',[])
        winners=[arm for arm in runner.QUERY_ARMS if arm.startswith('FORCE_') and name in sets.get(arm,[])]
        eligible=[bykey[name,arm,rep] for arm in winners for rep in reps if (name,arm,rep) in bykey]
        auto_rows=[bykey.get((name,'PGM_AUTOMATIC',rep),{}) for rep in reps]
        fastest=min(winners,key=lambda arm:median([bykey[name,arm,rep]['wall_s'] for rep in reps])) if winners else None
        regrets=[bykey[name,'PGM_AUTOMATIC',rep]['wall_s']/bykey[name,fastest,rep]['wall_s'] for rep in reps] if auto and fastest else None
        failed_both = len(auto_rows)==len(reps) and all(row and row.get('complete_within_contract') is False for row in auto_rows)
        one_repeat = sum(bool(row.get('complete_within_contract')) for row in auto_rows)==1
        automatic=[dict(replicate=rep,complete=row.get('complete_within_contract',False),published=row.get('published',0),K=row.get('K'),wall_s=row.get('wall_s'),max_published_radius=row.get('max_published_radius'),backend=row.get('backend'),planning=row.get('planning'),dispatch=row.get('dispatch'),work=work.get(row.get('job'))) for rep,row in zip(reps,auto_rows)]
        records.append(dict(task=name,original_task=task['original_task'],family=task.get('family'),profile=task['profile'],requested_coordinates=len(task['requested_coordinates']),requested_variables=len(task['requested_variables']),outer_seconds=task['outer_seconds'],epsilon=task['epsilon'],delta=task['delta'],mode=task['mode'],automatic_complete_both=auto,
            forced_complete_both=winners,selection_miss=bool(failed_both and winners),one_repeat_selection_miss=bool(one_repeat and winners),no_tested_method_completed_both=bool(not auto and not winners),
            fastest_forced=fastest,automatic_over_fastest_forced_per_repeat=regrets,automatic=automatic))
    return dict(records=records,selection_misses=[r['task'] for r in records if r['selection_miss']],
        one_repeat_selection_misses=[r['task'] for r in records if r['one_repeat_selection_miss']],
        unresolved_tested_contracts=[r['task'] for r in records if r['no_tested_method_completed_both']],
        profiles={profile:dict(contracts=sum(r['profile']==profile for r in records),automatic_complete_both=sum(r['profile']==profile and r['automatic_complete_both'] for r in records),selection_misses=sum(r['profile']==profile and r['selection_miss'] for r in records)) for profile in sorted({r['profile'] for r in records})},
        interpretation='A forced success identifies an opportunity in the tested method set. Regret excludes failed cells and includes total process cost. No forced success is not a representational impossibility result.')


def write_contract_map(path,result):
    """Exact static chart of measured cells; no interpolation across sparse contracts."""
    records=(result.get('query_analysis') or {}).get('records',[])
    profiles=['single8','small8','all8','single2','single8_loose','single8_deterministic']
    names=sorted({r['original_task'] for r in records});lookup={(r['original_task'],r['profile']):r for r in records}
    width=1480;height=120+len(names)*74
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">', '<rect width="100%" height="100%" fill="white"/>','<style>text{font-family:Arial,sans-serif;font-size:12px}.title{font-size:20px;font-weight:bold}.small{font-size:10px}</style>', '<text x="20" y="28" class="title">One frozen policy across query and contract changes</text>', '<text x="20" y="50">Green: complete both repeats. Amber: incomplete and a forced method completed both. Gray: unresolved. Independent requests, all exposed models.</text>']
    for j,p in enumerate(profiles):svg.append(f'<text x="{300+j*190}" y="83">{html.escape(p)}</text>')
    for i,name in enumerate(names):
        y=100+i*74;svg.append(f'<text x="12" y="{y+22}">{html.escape(name)}</text>')
        for j,p in enumerate(profiles):
            r=lookup.get((name,p));x=290+j*190
            if not r:continue
            color='#ccebd5' if r['automatic_complete_both'] else '#ffe5ad' if r['selection_miss'] else '#e9ecef'
            svg.append(f'<rect x="{x}" y="{y}" width="182" height="66" rx="4" fill="{color}"/>')
            rr=r['automatic'];counts='/'.join(str(a.get('published',0)) for a in rr);walls=[a['wall_s'] for a in rr if a.get('wall_s') is not None]
            label=','.join(sorted({a.get('backend') or 'none' for a in rr}))
            svg.append(f'<text x="{x+6}" y="{y+17}">{html.escape(label[:27])}</text>')
            svg.append(f'<text x="{x+6}" y="{y+34}">rows {counts} of {r["requested_coordinates"]}; Q={r["requested_variables"]}</text>')
            svg.append(f'<text x="{x+6}" y="{y+51}" class="small">median {median(walls):.3f}s; eps={html.escape(r["epsilon"])}</text>' if walls else '')
    svg.append('</svg>');Path(path).write_text('\n'.join(svg)+'\n')


def write_report(root,result):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    (root/'ANALYSIS.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    fields=['pair','candidate','comparator','task','ratio_of_medians','speedup_of_medians','cost_flag']
    with (root/'PAIRS.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
        for name,pair in result['pairs'].items():
            for row in pair['per_task']:writer.writerow({key:dict(pair=name,candidate=pair['candidate'],comparator=pair['comparator'],**row).get(key) for key in fields})
    lines=['# Query and contract adaptivity — '+result['cohort'],'',f"Validity: **{result['validity']}**. Completeness: **{result['completeness']}**. {result['recorded_cells']}/{result['expected_cells']} cells, {result['charge_s']:.3f}s charged.",'','| Arm | Complete both repeats | One repeat only |','|---|---:|---:|']
    for arm,names in result['complete_both'].items():lines.append(f'|{arm}|{len(names)}|{len(result["one_replicate_only"][arm])}|')
    lines+=['','| Gate | Decision |','|---|---|']+[f'|{key}|{value}|' for key,value in result['release']['gates'].items()]
    lines+=['',f"Release: **{result['release']['decision']}**. Both cohorts and the local qualification must pass before integration.",'','| Pair | Mutual completions | Median wall ratio | Confirmed cost flags |','|---|---:|---:|---:|']
    for name,pair in result['pairs'].items():lines.append(f'|{name}|{len(pair["mutual_both"])}|{pair["median_wall_ratio"]}|{len(pair["cost_flags"])}|')
    if result.get('query_analysis'):
        query=result['query_analysis'];lines+=['',f"Selection misses: {len(query['selection_misses'])}. No tested method completed both repeats: {len(query['unresolved_tested_contracts'])}.",'','![Measured contract map](CONTRACT_MAP.svg)','','All planning facts, dispatch reasons, actual producing attempts, physical counter paths and nonpublishing candidate radii are retained in ANALYSIS.json. Missing counters are unknown, not zero.']
        write_contract_map(root/'CONTRACT_MAP.svg',result)
    lines+=['','Limitations:','']+['- '+s for s in result['limitations']]
    if result['validation_issues']:lines+=['','Validation issues:','']+['- '+s for s in result['validation_issues']]
    (root/'REPORT.md').write_text('\n'.join(lines)+'\n')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('run_dir',type=Path);parser.add_argument('--output-dir',type=Path)
    args=parser.parse_args(argv);_,_,result=analyze(args.run_dir);write_report(args.output_dir or args.run_dir,result)
    print(json.dumps({key:result[key] for key in ('cohort','validity','completeness','recorded_cells','charge_s','release')}))
    return 0 if result['validity']=='PASS' and result['release']['decision']=='ELIGIBLE' else 1

if __name__=='__main__':raise SystemExit(main())
