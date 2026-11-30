#!/usr/bin/env python3
"""Recompute PAC execution round8 from hash-bound raw results and unique terminal receipts."""
from __future__ import annotations
import argparse
from collections import Counter,defaultdict
import csv
from fractions import Fraction as F
import html
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess

if __package__:
    from . import run_pac_execution8 as runner
    from . import analyze_performance4 as prior
else:
    import run_pac_execution8 as runner
    import analyze_performance4 as prior
h=runner.checks
median=prior.median
_source_path=prior._source_path
_relocate_task=prior._relocate_task


_LEGACY_CLASSIFIER=prior._algorithm_class
PAIRS={
    'candidate_vs_main':('PGM_AUTOMATIC','MAIN_AUTOMATIC'),
    'candidate_vs_parent':('PGM_AUTOMATIC','PARENT_AUTOMATIC'),
    'parent_vs_main':('PARENT_AUTOMATIC','MAIN_AUTOMATIC'),
    'automatic_vs_jt':('PGM_AUTOMATIC','LIBDAI_JT'),
    'automatic_vs_bp_points':('PGM_AUTOMATIC','LIBDAI_BP'),
    'main_vs_jt':('MAIN_AUTOMATIC','LIBDAI_JT'),
    'parent_vs_jt':('PARENT_AUTOMATIC','LIBDAI_JT'),
}


def conditional_algorithm_class(attempt,label):
    if (attempt.get('mechanism') or {}).get('route')=='conditional_bounds' and not str(label).startswith('PAC'):
        return 'DETERMINISTIC_APPROXIMATION'
    return _LEGACY_CLASSIFIER(attempt,label)


def conditional_records(raw_results,issues):
    """Audit the declared constructor transaction on every returned fallback."""
    records=[]
    for key,raw in sorted(raw_results.items()):
        for index,attempt in enumerate(raw.get('attempts') or []):
            mechanism=attempt.get('mechanism') or {}
            record_key=prior._cell_key(key)+':'+str(index)
            if 'conditional_bounds' not in mechanism:
                if mechanism.get('route')=='conditional_bounds':issues.append('Conditional producer record missing:'+record_key)
                continue
            record=mechanism['conditional_bounds']
            if not isinstance(record,dict):
                issues.append('Malformed conditional mechanism:'+record_key);continue
            stats=record.get('stats') or {}
            if not isinstance(stats,dict):
                issues.append('Malformed conditional ledger:'+record_key);stats={}
            not_started=(record.get('status')=='NOT_STARTED' and record.get('produced_coordinates')==0
                and record.get('wall_s')==0 and type(record.get('allowance_s')) in (int,float)
                and math.isfinite(record['allowance_s']) and record['allowance_s']<=0)
            if not_started:
                # No constructor ran and no allocation ledger is claimed.
                stats=dict(ledger_identity=True,workspace_live_bytes=0,workspace_peak_bytes=0,retained_output_bytes=0)
            if stats.get('ledger_identity') is not True:issues.append('Conditional ledger identity failed or missing:'+record_key)
            if stats.get('workspace_live_bytes')!=0:issues.append('Conditional workspace not released:'+record_key)
            for name in ('workspace_peak_bytes','retained_output_bytes'):
                if type(stats.get(name)) is not int or stats[name]<0:issues.append('Invalid conditional byte charge:'+record_key+':'+name)
            if record.get('primary_outcome')!='NUMERIC_RANGE_REFUSED':issues.append('Unexpected conditional trigger:'+record_key)
            expected=1
            if record.get('max_passes')!=expected:issues.append('Conditional ablation/pass contract differs:'+record_key)
            produced=record.get('produced_coordinates')
            count_valid=type(produced) is int and produced>=0
            if not count_valid:issues.append('Invalid conditional produced count:'+record_key)
            elif produced>0 and mechanism.get('route')!='conditional_bounds':issues.append('Conditional producer route missing:'+record_key)
            if mechanism.get('route')=='conditional_bounds':
                # Attempt count precedes query cropping; public selected-row counts may be smaller.
                published=attempt.get('published')
                same_count=count_valid and produced>0 and type(published) is int and published==produced
                suppressed=(count_valid and produced>0 and type(published) is int and published==0
                    and attempt.get('outcome')=='DEADLINE'
                    and isinstance(mechanism.get('adapter_refusal'),dict)
                    and mechanism['adapter_refusal'].get('kind')=='DEADLINE'
                    and type(mechanism.get('suppressed_rows')) is int and mechanism['suppressed_rows']==produced)
                if not (same_count or suppressed):issues.append('Conditional produced/attempt count differs:'+record_key)
            records.append(dict(task=key[0],arm=key[1],replicate=key[2],attempt=index,mechanism=record))
    return records


def variable_coverage(task,published):
    """Require all states of an original variable, even for a subset query."""
    cards,evidence=h.metadata(task)
    requested=set(task.get('requested_variables') or [v for v in range(len(cards)) if v not in evidence])
    coordinates=set(published)
    return {v for v in requested if v not in evidence and all(f'{v}:{a}' in coordinates for a in range(cards[v]))}


def distribution_progress(rows,delivered,tasks,reps,missing=()):
    bykey={(r['task'],r['arm'],r['replicate']):r for r in rows}
    coverage={key:variable_coverage(tasks[key[0]],pubs) for key,pubs in delivered.items()}
    def comparison(candidate,baseline):
        per_repeat=[];cg=[];cl=[];vg=[];vl=[]
        for name in sorted(tasks):
            buckets=[[],[],[],[]]
            for repeat in reps:
                a=(name,candidate,repeat);b=(name,baseline,repeat)
                if a not in bykey or b not in bykey:continue
                aa=set(delivered.get(a,{}));bb=set(delivered.get(b,{}))
                av=coverage.get(a,set());bv=coverage.get(b,set())
                differences=[aa-bb,bb-aa,av-bv,bv-av]
                for bucket,difference in zip(buckets,differences):bucket.append(difference)
                per_repeat.append(dict(task=name,replicate=repeat,candidate=candidate,baseline=baseline,
                    candidate_coordinates=len(aa),baseline_coordinates=len(bb),candidate_complete_variables=sorted(av),baseline_complete_variables=sorted(bv),
                    coordinate_gains=sorted(differences[0]),coordinate_losses=sorted(differences[1]),variable_gains=sorted(differences[2]),variable_losses=sorted(differences[3])))
            for bucket,target in zip(buckets,[cg,cl,vg,vl]):
                confirmed=set.intersection(*bucket) if len(bucket)==len(reps) and bucket else set()
                if confirmed:target.append(dict(task=name,values=sorted(confirmed)))
        return dict(candidate=candidate,baseline=baseline,decision='INCOMPLETE' if missing else 'FAIL' if any(r['variable_losses'] for r in per_repeat) else 'PASS',
                    confirmed_coordinate_gains=cg,confirmed_coordinate_losses=cl,confirmed_variable_gains=vg,confirmed_variable_losses=vl,per_repeat=per_repeat)
    result=dict(main_comparison=comparison('PGM_AUTOMATIC','MAIN_AUTOMATIC'),
        parent_comparison=comparison('PGM_AUTOMATIC','PARENT_AUTOMATIC'),
        interpretation='All-state original-variable coverage, distinct from coordinate counts. Losses apply whether or not a whole task completed.')
    return result


def projection_certificate_audit(stats,certificate):
    """Recompute recovery work from completed component dimensions and target masks.

    This audits actual arithmetic. It does not claim cross-route equality of Z;
    unchanged denominator arithmetic is established by differential controls.
    """
    if not isinstance(certificate,dict) or not isinstance(certificate.get('components'),list):
        return dict(status='UNAVAILABLE')
    sums=dict(configurations=0,recovery_adds=0,numerator_mults=0,suffix_mults=0,
        full_recovery_adds=0,full_recovery_mults=0)
    try:
        for item in certificate['components']:
            aa=item['conditioned'];bb=item['independent'];recovered=item['recovered_variables']
            if (not all(isinstance(v,list) for v in (aa,bb,recovered)) or len(aa)>62
                or any(type(v) is not int or v<0 for v in aa+bb+recovered)
                or len(set(aa+bb))!=len(aa+bb) or len(set(recovered))!=len(recovered)
                or not set(recovered)<=set(aa+bb)):
                raise ValueError('component variable inventory')
            count=1<<len(aa);z=item['normalizer_float']
            if type(item['configurations']) is not int or item['configurations']!=count:
                raise ValueError('component configurations')
            if type(z) not in (float,int) or not math.isfinite(z) or z<=0:
                raise ValueError('nonpositive/nonfinite component mass')
            targets=set(recovered);sa=sum(v in targets for v in aa);positions=[j for j,v in enumerate(bb) if v in targets]
            if targets!=set(stats['query_variables'])&set(aa+bb):raise ValueError('component target mask')
            sums['configurations']+=count;sums['recovery_adds']+=sa*(count//2)+len(positions)*count
            sums['numerator_mults']+=2*len(positions)*count
            sums['suffix_mults']+=(len(bb)-1-min(positions))*count if positions else 0
            sums['full_recovery_adds']+=len(aa)*(count//2)+len(bb)*count
            sums['full_recovery_mults']+=3*len(bb)*count
        if any(type(stats.get(key)) is not int or stats[key]!=value for key,value in sums.items()):
            raise ValueError('native arithmetic versus completed component formula')
        return dict(status='CHECKED',components=len(certificate['components']),expected_counts=sums,
            denominator_interpretation='Every recorded component has positive mass and all2**m configurations. Same-denominator arithmetic follows from source/differential controls, not cross-route benchmark equality.')
    except (KeyError,TypeError,ValueError,OverflowError) as error:
        return dict(status='INVALID',error=str(error))


def projection_records(raw_results,issues):
    """Validate native completed-component accounting, without counting nested copies twice."""
    records=[]
    fields=('configurations','adds','mults','tree_updates','source_entries_validated',
        'source_conversions_checked','recovery_adds','numerator_mults','suffix_mults',
        'full_recovery_adds','full_recovery_mults','omitted_recovery_adds','omitted_recovery_mults')
    def walk(value,path,certificate=None,certificate_expected=False):
        if isinstance(value,dict):
            if value.get('query_projection') is True:
                yield path,value,certificate,certificate_expected
            for name,item in value.items():yield from walk(item,path+'.'+str(name),value.get('certificate') if name=='stats' else None,name=='stats' and 'certificate' in value)
        elif isinstance(value,list):
            for index,item in enumerate(value):yield from walk(item,path+'['+str(index)+']')
    for (name,arm,repeat),raw in raw_results.items():
        for index,attempt in enumerate(raw.get('attempts') or []):
            for path,stats,certificate,certificate_expected in walk(attempt.get('mechanism') or {},'mechanism'):
                if not all(field in stats for field in ('recovery_adds','full_recovery_adds','full_recovery_mults')):
                    continue # a planner/configuration flag is not a native arithmetic record
                label=f'{name}:{arm}:{repeat}:{index}:{path}'
                for field in fields:
                    if type(stats.get(field)) is not int or stats[field]<0:
                        issues.append('Invalid projection counter '+field+':'+label)
                if stats.get('recovery_counter_scope')!='completed components':
                    issues.append('Unknown projection counter scope:'+label)
                if all(type(stats.get(field)) is int for field in fields):
                    if stats['recovery_adds']+stats['omitted_recovery_adds']!=stats['full_recovery_adds']:
                        issues.append('Projection add accounting mismatch:'+label)
                    if stats['numerator_mults']+stats['suffix_mults']+stats['omitted_recovery_mults']!=stats['full_recovery_mults']:
                        issues.append('Projection multiply accounting mismatch:'+label)
                    if stats['recovery_adds']>stats['adds'] or stats['numerator_mults']+stats['suffix_mults']>stats['mults']:
                        issues.append('Projection counters exceed native work:'+label)
                for field in ('query_variables','recovered_variables'):
                    values=stats.get(field)
                    if not isinstance(values,list) or any(type(v) is not int or v<0 for v in values) or len(set(values))!=len(values):
                        issues.append('Invalid projection variable inventory '+field+':'+label)
                if all(isinstance(stats.get(field),list) and all(type(v) is int for v in stats[field]) for field in ('query_variables','recovered_variables')):
                    if not set(stats['recovered_variables'])<=set(stats['query_variables']):
                        issues.append('Unrequested projection recovery:'+label)
                audit=projection_certificate_audit(stats,certificate)
                if audit['status']=='INVALID':issues.append('Projection certificate/counter mismatch:'+label+':'+audit['error'])
                if certificate_expected and attempt.get('published',0)>0 and audit['status']=='UNAVAILABLE':
                    issues.append('Publishing projection lacks component certificate:'+label)
                records.append(dict(task=name,arm=arm,replicate=repeat,attempt=index,path=path,
                    published=attempt.get('published',0) if certificate_expected and audit['status']=='CHECKED' else 0,
                    attempt_published=attempt.get('published',0),outcome=attempt.get('outcome'),stats=stats,certificate_audit=audit))
    return records


def completion_preservation(rows,tasks,reps,missing=(),baseline_arm='MAIN_AUTOMATIC'):
    bykey={(r['task'],r['arm'],r['replicate']):r for r in rows};losses=[];gains=[]
    for name in sorted(tasks):
        for repeat in reps:
            baseline=bykey.get((name,baseline_arm,repeat),{}).get('complete_within_contract') is True
            candidate=bykey.get((name,'PGM_AUTOMATIC',repeat),{}).get('complete_within_contract') is True
            if baseline and not candidate:losses.append(dict(task=name,replicate=repeat))
            if candidate and not baseline:gains.append(dict(task=name,replicate=repeat))
    return dict(decision='INCOMPLETE' if missing else 'FAIL' if losses else 'PASS',per_repeat_losses=losses,per_repeat_gains=gains)


def launch_environment(frozen,arm):
    root=frozen['roots'][runner.ROOT_KEYS.get(arm,'candidate')]
    return dict(PYTHONPATH=str(Path(root['path'])/'src'),PGM_NATIVE_CACHE=root['native_cache'],
        CC=frozen['compilers']['CC'],CXX=frozen['compilers']['CXX'],PYTHONHASHSEED='0',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')


def launch_supervisor(frozen,task,arm,repeat,folder,command):
    env=launch_environment(frozen,arm);candidate=Path(frozen['roots']['candidate']['path'])
    return [frozen['runtime_python'],str(candidate/'benchmarks/external/strict_supervisor.py'),
        '--ledger',str(folder.parent.parent/'RECEIPTS.jsonl'),'--scope','pac_execution8_'+frozen['cohort'],
        '--job',runner.job_name(task,arm,repeat),'--timeout',str(task.get('outer_seconds',frozen.get('budget_s',20))),
        '--mem-gib','3','--interval','.01','--cwd',str(candidate),'--stdout',str(folder/'stdout.log'),'--stderr',str(folder/'stderr.log'),
        '--env','PYTHONPATH='+env['PYTHONPATH'],'--env','PGM_NATIVE_CACHE='+env['PGM_NATIVE_CACHE'],'--',*command]


def query_coordinate_preservation(rows,delivered,tasks,reps,missing=(),baseline_arm='MAIN_AUTOMATIC'):
    """No completion label can hide any same-repeat loss of a requested coordinate."""
    bykey={(r['task'],r['arm'],r['replicate']):r for r in rows};losses=[];per_repeat=[]
    for name in sorted(tasks):
        lost=[]
        for repeat in reps:
            a=(name,'PGM_AUTOMATIC',repeat);b=(name,baseline_arm,repeat)
            if a not in bykey or b not in bykey:continue
            keys=set(delivered.get(b,{}))-set(delivered.get(a,{}));lost.append(keys)
            if keys:per_repeat.append(dict(task=name,replicate=repeat,coordinates=sorted(keys)))
        confirmed=set.intersection(*lost) if len(lost)==len(reps) and lost else set()
        if confirmed:losses.append(dict(task=name,coordinates=sorted(confirmed),replicates=list(reps)))
    return dict(decision='INCOMPLETE' if missing else 'FAIL' if per_repeat else 'PASS',confirmed_losses=losses,
        all_per_replicate_losses=per_repeat,definition='Any requested original coordinate absent from candidate in a matched repeat is a hold; confirmed repeated losses are additionally summarized.')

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



def descriptive_comparisons(rows,tasks,reps,pairs,points):
    scaling={};families={};bykey={(r['task'],r['arm'],r['replicate']):r for r in rows};errors=[]
    for name,pair in pairs.items():
        sizes=defaultdict(list);groups=defaultdict(list)
        for record in pair['per_task']:
            task=tasks[record['task']];n=len(h.metadata(task)[0])
            sizes['1-100' if n<=100 else '101-1000' if n<=1000 else '1001+'].append(record)
            groups[task.get('family') or 'unknown'].append(record)
        def summary(group):
            return {key:dict(mutual_tasks=len(value),tasks=[r['task'] for r in value],
                median_wall_ratio=median([r['ratio_of_medians'] for r in value])) for key,value in sorted(group.items())}
        scaling[name]=summary(sizes);families[name]=summary(groups)
    for name in sorted(tasks):
        for repeat in reps:
            bpkey=(name,'LIBDAI_BP',repeat);jtkey=(name,'LIBDAI_JT',repeat)
            if not all(bykey.get(key,{}).get('complete_within_contract') for key in (bpkey,jtkey)):continue
            bp=points.get(bpkey,{});jt=points.get(jtkey,{})
            coordinates=runner.requested_coordinates(tasks[name]);distances=[abs(bp[c]-jt[c]) for c in coordinates if c in bp and c in jt]
            errors.append(dict(task=name,replicate=repeat,requested_coordinates=len(coordinates),compared_coordinates=len(distances),
                max_absolute_error=max(distances,default=None),mean_absolute_error=sum(distances)/len(distances) if distances else None,
                converged=bykey[bpkey].get('converged_within_contract') is True,
                interpretation='Point-only BP versus numerical JT on the requested coordinates; no error certificate.'))
    return dict(scaling_by_variable_count=scaling,comparisons_by_family=families,bp_vs_jt=errors,
        bp_converged_both=sorted(name for name in tasks if all(bykey.get((name,'LIBDAI_BP',rep),{}).get('converged_within_contract') for rep in reps)),
        interpretation='Fixed descriptive groups on mutual completions, not a scaling theorem; full computation/output cost is charged for libDAI.')


def check_baseline_source_objects(frozen,issues,repo=None):
    """Verify both recorded baseline closures from restored Git blobs only.

    A source-only archive can still be analyzed, but does not claim baseline
    object verification. The bundle replay requires CHECKED for both roots.
    """
    repo=Path(repo or runner.REPO).resolve()
    try:
        probe=subprocess.run(['git','-C',str(repo),'rev-parse','--show-toplevel'],
            capture_output=True,text=True,timeout=30)
        available=probe.returncode==0 and Path(probe.stdout.strip()).resolve()==repo
    except (OSError,subprocess.TimeoutExpired):available=False
    if not available:
        return dict(status='UNAVAILABLE',roots={},reason='Restored source is not a Git checkout; baseline objects were not checked.')
    records={}
    for key in ('baseline','parent'):
        before=len(issues);root=frozen.get('roots',{}).get(key,{})
        commit=root.get('commit');sources=root.get('sources')
        if not isinstance(commit,str) or len(commit)!=40 or any(c not in '0123456789abcdef' for c in commit):
            issues.append('Invalid frozen source commit:'+key)
            records[key]=dict(status='FAIL',checked_files=0);continue
        if not isinstance(sources,dict) or not sources:
            issues.append('Missing frozen source closure:'+key)
            records[key]=dict(status='FAIL',commit=commit,checked_files=0);continue
        paths=[]
        for relative,digest in sorted(sources.items()):
            if (not isinstance(relative,str) or not relative or Path(relative).is_absolute()
                or '..' in Path(relative).parts or any(c in relative for c in ('\n','\r','\0'))
                or not isinstance(digest,str) or len(digest)!=64 or any(c not in '0123456789abcdef' for c in digest)):
                issues.append('Invalid frozen source binding:'+key+':'+str(relative));continue
            paths.append(relative)
        checked=0
        try:
            request=''.join(commit+':'+relative+'\n' for relative in paths).encode()
            process=subprocess.run(['git','-C',str(repo),'cat-file','--batch'],input=request,
                capture_output=True,timeout=60)
            if process.returncode:raise ValueError('Git object read failed')
            data=process.stdout;offset=0
            for relative in paths:
                end=data.find(b'\n',offset)
                if end<0:raise ValueError('Truncated Git object header')
                header=data[offset:end];offset=end+1
                if header.endswith(b' missing'):
                    issues.append('Frozen source object missing:'+key+':'+relative);continue
                fields=header.split()
                if len(fields)!=3 or fields[1]!=b'blob':raise ValueError('Expected Git blob')
                size=int(fields[2])
                if size<0 or offset+size>=len(data) or data[offset+size:offset+size+1]!=b'\n':
                    raise ValueError('Truncated Git blob')
                digest=hashlib.sha256(data[offset:offset+size]).hexdigest();offset+=size+1;checked+=1
                if digest!=sources[relative]:issues.append('Frozen source object differs:'+key+':'+relative)
            if offset!=len(data):raise ValueError('Unexpected trailing Git object bytes')
        except (OSError,ValueError,subprocess.TimeoutExpired) as error:
            issues.append('Frozen source object verification failed:'+key+':'+type(error).__name__)
        records[key]=dict(status='CHECKED' if len(issues)==before and checked==len(sources) else 'FAIL',
            commit=commit,source_files=len(sources),checked_files=checked)
    return dict(status='CHECKED' if all(r['status']=='CHECKED' for r in records.values()) else 'FAIL',
        roots=records,scope='SHA256 of each recorded source blob at its frozen commit in the restored Git object database; no original source path is read.')


def check_cell_artifacts(folder,row,issues):
    """Every present result, including censored comparator bytes, is hash-bound."""
    required={'launch.json','stdout.log','stderr.log','supervisor.log'}
    required.update(name for name in ('result.json','output.MAR','side.json') if (folder/name).is_file())
    hashes=row.get('artifact_sha256',{});job=row['job'];valid=True
    if not required<=set(hashes):issues.append('Missing artifact hash:'+job);valid=False
    for name,digest in hashes.items():
        if Path(name).name!=name or not (folder/name).is_file() or h.sha(folder/name)!=digest:
            issues.append('Artifact changed:'+job+':'+name);valid=False
    return valid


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
    baseline_objects=check_baseline_source_objects(frozen,issues)
    return dict(required_artifacts=len(required),archived_artifacts=len(archives),verified_packet_files=checked,
                baseline_source_objects=baseline_objects,
                candidate_source_files=len(sources),input_manifests=len(frozen.get('input_manifests',{})),
                scope='Packet binary/source/build/qualification hashes and restored candidate closure. Both baseline closures are checked against restored Git objects when available; no creator path is read.')

def material_end_to_end_gains(pairs,tasks):
    out={}
    for name in ('candidate_vs_main','candidate_vs_parent'):
        gains=[]
        for row in pairs[name]['per_task']:
            if all(ratio<=.8 for ratio in row['ratios_per_repeat']) and all(diff<=-.1 for diff in row['differences_s']):
                gains.append(dict(task=row['task'],family=tasks[row['task']].get('family','unknown'),
                    ratios_per_repeat=row['ratios_per_repeat'],saved_seconds=[-value for value in row['differences_s']]))
        out[name]=dict(count=len(gains),tasks=gains,by_family=dict(sorted(Counter(row['family'] for row in gains).items())))
    return dict(decision='SUPPORTED' if out['candidate_vs_parent']['count'] else 'NOT_SUPPORTED',pairs=out,
        criterion='At most0.8 candidate/comparator wall and at least0.1s saved in both repeats of a full mutual completion. Descriptive; no failed-cell latency ratios.')


def jt_algorithm_comparison(rows,tasks,reps,provenance,missing=()):
    """Reuse the established exact-algorithm classifier for each PGM arm."""
    result={}
    for arm in runner.POLICIES:
        renamed=[dict(row,arm='PGM_AUTOMATIC' if row['arm']==arm else row['arm'])
            for row in rows if row['arm'] in (arm,'LIBDAI_JT')]
        pp={}
        for row in rows:
            if row['arm']!=arm:continue
            old=prior._cell_key((row['task'],arm,row['replicate']))
            new=prior._cell_key((row['task'],'PGM_AUTOMATIC',row['replicate']))
            if old in provenance:pp[new]=provenance[old]
        record=prior.jt_algorithm_comparison(renamed,tasks,reps,pp,missing)['PGM_AUTOMATIC']
        # The shared helper embeds the temporary candidate label in timing rows.
        def restore(value):
            if isinstance(value,dict):return {key:restore(item) for key,item in value.items()}
            if isinstance(value,list):return [restore(item) for item in value]
            return arm if value=='PGM_AUTOMATIC' else value
        result[arm]=restore(record)
    return result


def analyze(root):
    root=Path(root);frozen=json.loads((root/'FREEZE.json').read_text())
    if frozen.get('schema')!='PGM_PAC_EXECUTION_8':raise ValueError('Not PAC execution round8 freeze')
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
        artifact_ok=check_cell_artifacts(folder,row,issues)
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
    # Extend classification only inside this new round; historical analyzers stay byte-identical.
    original_classifier=prior._algorithm_class
    try:
        prior._algorithm_class=conditional_algorithm_class
        provenance=prior.publication_provenance(raw_results,delivered,issues)
    finally:
        prior._algorithm_class=original_classifier
    conditional=conditional_records(raw_results,issues)
    projection=projection_records(raw_results,issues)
    distribution=distribution_progress(rows,delivered,tasks,reps,missing)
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
    pairs={name:prior.compare_pair(rows,tasks,reps,*pair) for name,pair in PAIRS.items() if all(arm in arms for arm in pair)}
    full=(not missing and not extra and len(rows)==len(expected)==frozen['expected_cells'] and len(receipts)==len(expected))
    charge=sum(r['wall_s'] for r in receipts if type(r.get('wall_s')) in (int,float) and math.isfinite(r['wall_s']) and r['wall_s']>=0)
    if charge>frozen['scored_ceiling_s']:issues.append('Scoring ceiling exceeded')
    preservation={};partial={};gates={}
    for label,baseline_arm in [('main','MAIN_AUTOMATIC'),('parent','PARENT_AUTOMATIC')]:
        losses=sorted(set(sets[baseline_arm])-set(sets['PGM_AUTOMATIC']))
        preservation[label]=dict(completion_preservation(rows,tasks,reps,missing,baseline_arm),
            baseline=baseline_arm,losses=losses,gains=sorted(set(sets['PGM_AUTOMATIC'])-set(sets[baseline_arm])))
        partial[label]=query_coordinate_preservation(rows,delivered,tasks,reps,missing,baseline_arm)
        gates[label+'_completion_preservation']=preservation[label]['decision']
        gates[label+'_coordinate_preservation']=partial[label]['decision']
        gates[label+'_complete_variable_preservation']=distribution[label+'_comparison']['decision']
        gates[label+'_overhead']='INCOMPLETE' if not full else 'FAIL' if pairs['candidate_vs_'+label]['cost_flags'] else 'PASS'
    gates.update(validity='FAIL' if issues else 'PASS' if full else 'INCOMPLETE',completeness='PASS' if full else 'INCOMPLETE')
    result=dict(schema='PGM_PAC_EXECUTION_ANALYSIS_8',cohort=frozen['cohort'],freeze_sha256=h.sha(root/'FREEZE.json'),
        expected_cells=len(expected),recorded_cells=len(rows),terminal_receipts=len(receipts),missing_cells=missing,extra_cells=extra,extra_receipts=extra_receipts,
        validity=gates['validity'],completeness=gates['completeness'],validation_issues=sorted(set(issues)),artifact_faults=faults,
        charge_s=charge,scored_ceiling_s=frozen['scored_ceiling_s'],complete_both=sets,
        one_replicate_only={arm:sorted(name for name in tasks if sum(bool(bykey.get((name,arm,rep),{}).get('complete_within_contract')) for rep in reps)==1) for arm in arms},
        same_host_preservation=preservation,partial_preservation=partial,pairs=pairs,
        material_gain=material_end_to_end_gains(pairs,tasks),publication_provenance=provenance,
        distribution_progress=distribution,conditional_mechanism=conditional,projection_mechanism=projection,work_and_decisions=work,censored_comparators=censored,deterministic_conflicts=det,pac_conflicts=pac,
        archived_identity=archive_identity,contract_cells=[dict(task=r['task'],arm=r['arm'],replicate=r['replicate'],profile=r.get('profile'),
            complete=r.get('complete_within_contract'),wall_s=r.get('wall_s'),published=r.get('published'),requested=r.get('K'),
            guarantee=r.get('guarantee'),outcome=r.get('solver_outcome')) for r in sorted(rows,key=lambda r:(r['task'],r['arm'],r['replicate']))],
        geometry=dict(published_coordinate_instances=sum(len(p) for p in published.values()),jt_coordinate_comparisons=sum(r['coordinates'] for r in jt),jt_outside=sum(r['outside_after_allowance'] for r in jt)),
        jt_agreement=jt,release=dict(decision='ELIGIBLE' if all(value=='PASS' for value in gates.values()) else 'HOLD',gates=gates),
        limitations=[
          'All inherited61 external models,60 query contracts and10 former holdout models are exposed regression inputs; no fresh-model generalization claim.',
          'One implementation change is evaluated against its same-policy parent and published main independently. The original round7 integration HOLD remains historical.',
          'Strict completion, coordinate and complete-variable preservation is tested separately against both PGM comparators. Every same-repeat loss remains a hold; timing variability cannot erase it.',
          'Profiling, fixed-work arithmetic and local qualification are separate prerequisites. Benchmark eligibility alone does not establish those gates or authorize publication.',
          'Only both-repeat mutual completions receive latency ratios; failed contracts and killed comparators are censored nonanswers, never speedups.',
          'libDAI computes full MAR before query cropping; every computation and output cost is charged. BP point outputs are not certificates, and JT agreement uses the inherited numerical tolerance.',
          'Complete variables require every original state; isolated coordinate gains are not whole-variable or model completions.',
          'Independent time contracts are not checkpoints of a single trajectory and need not have pathwise monotone output.',
          'A failed contract is unresolved under tested methods and resources, not an intrinsic hardness theorem.'])
    result.update(descriptive_comparisons(rows,tasks,reps,pairs,points))
    result['jt_algorithm_comparison']=jt_algorithm_comparison(rows,tasks,reps,provenance,missing)
    return frozen,rows,result


def write_report(root,result):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    (root/'ANALYSIS.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    fields=['pair','candidate','comparator','task','ratio_of_medians','speedup_of_medians','cost_flag']
    with (root/'PAIRS.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
        for name,pair in result['pairs'].items():
            for row in pair['per_task']:writer.writerow({key:dict(pair=name,candidate=pair['candidate'],comparator=pair['comparator'],**row).get(key) for key in fields})
    with (root/'CONTRACTS.csv').open('w',newline='') as stream:
        fields=['task','arm','replicate','profile','complete','wall_s','published','requested','guarantee','outcome']
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader();writer.writerows(result['contract_cells'])
    lines=['# PAC execution — '+result['cohort'],'',f"Validity: **{result['validity']}**. Completeness: **{result['completeness']}**. {result['recorded_cells']}/{result['expected_cells']} cells, {result['charge_s']:.3f}s charged.",'','| Arm | Complete both repeats | One repeat only |','|---|---:|---:|']
    for arm,names in result['complete_both'].items():lines.append(f'|{arm}|{len(names)}|{len(result["one_replicate_only"][arm])}|')
    lines+=['','| Gate | Decision |','|---|---|']+[f'|{key}|{value}|' for key,value in result['release']['gates'].items()]
    lines+=['',f"Release: **{result['release']['decision']}**. All three cohorts, fixed-work arithmetic and local qualification must pass before integration. The original round7 HOLD is unchanged.",'','| Pair | Mutual completions | Median wall ratio | Confirmed cost flags |','|---|---:|---:|---:|']
    for name,pair in result['pairs'].items():lines.append(f'|{name}|{len(pair["mutual_both"])}|{pair["median_wall_ratio"]}|{len(pair["cost_flags"])}|')
    lines+=['','Fixed size groups (candidate/JT; mutual completions only):','',
        '| Variables | Mutual tasks | Median wall ratio |','|---|---:|---:|']
    for group,value in result['scaling_by_variable_count'].get('automatic_vs_jt',{}).items():
        lines.append(f'|{group}|{value["mutual_tasks"]}|{value["median_wall_ratio"]}|')
    lines+=['',f"BP converges in both repeats on {len(result['bp_converged_both'])} tasks. Its requested-coordinate errors against completed JT are descriptive point comparisons, not certificates."]
    for label in ('main','parent'):
        progress=result['distribution_progress'][label+'_comparison']
        coordinate_losses=sum(len(r['coordinate_losses']) for r in progress['per_repeat'])
        variable_losses=sum(len(r['variable_losses']) for r in progress['per_repeat'])
        lines+=['',f"Against {label}: {coordinate_losses} lost coordinate instances and {variable_losses} lost complete-variable instances. Confirmed coordinate gains on {len(progress['confirmed_coordinate_gains'])} tasks and complete-variable gains on {len(progress['confirmed_variable_gains'])} tasks."]
    lines+=['','Limitations:','']+['- '+s for s in result['limitations']]
    if result['validation_issues']:lines+=['','Validation issues:','']+['- '+s for s in result['validation_issues']]
    (root/'REPORT.md').write_text('\n'.join(lines)+'\n')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('run_dir',type=Path);parser.add_argument('--output-dir',type=Path)
    args=parser.parse_args(argv);_,_,result=analyze(args.run_dir);write_report(args.output_dir or args.run_dir,result)
    print(json.dumps({key:result[key] for key in ('cohort','validity','completeness','recorded_cells','charge_s','release')}))
    return 0 if result['validity']=='PASS' and result['release']['decision']=='ELIGIBLE' else 1

if __name__=='__main__':raise SystemExit(main())
