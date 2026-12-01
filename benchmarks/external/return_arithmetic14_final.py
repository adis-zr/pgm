#!/usr/bin/env python3
"""Final round14 fixed-work identity against the frozen round13 engine.

The unchanged 24-cell shared/exact fixture inventory checks identical numerical
state, independent rational truth and independently valid execution counters.
These controls do not exercise adaptive retirement or native numerator omission;
those mechanisms have separate nonvacuous controls. The exact source delta is
frozen and replayed. No timing or inference-coverage claim follows from identity.
"""
from __future__ import annotations
import argparse
import ast
import re
import tomllib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

if __package__:
    from . import computation_plan11_mechanism as mechanism
    from . import run_query_performance9 as inherited
    from . import analyze_query_performance9 as validation
else:
    import computation_plan11_mechanism as mechanism
    import run_query_performance9 as inherited
    import analyze_query_performance9 as validation

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
BASELINE='f734fed6c83eb62895994a0793c544cf8d7c70c8'
HARNESS=tuple(sorted(set(inherited.HARNESS_NAMES)|{'return_arithmetic14_final.py','computation_plan11_mechanism.py','fixed_work_regression7.py','strict_supervisor.py'}))
sha=inherited.sha;write=inherited.atomic_json
PROTOCOL='documentation/query-adaptive14/FINAL_ARITHMETIC_PROTOCOL.md'
CANDIDATE_VERSION='0.3.9'
SCOPE='return_arithmetic14_final'


def jobs():
    result=[]
    for mode in ('shared','exact'):
        for case in mechanism.CASES:
            for arm in ('baseline','candidate'):
                result.append(dict(job=f'{mode}--{case}--{arm}--s17',arm=arm,case=case,mode=mode,seed=17,outer_seconds=8))
    # Independent seed repetition of the mandatory branching reduction.
    for mode in ('shared','exact'):
        for arm in ('candidate','baseline'):
            result.append(dict(job=f'{mode}--branch_single--{arm}--s23',arm=arm,case='branch_single',mode=mode,seed=23,outer_seconds=8))
    return result


def design_faults(config):
    faults=[]
    if config.get('schema')!='PGM_RETURN_ARITHMETIC_FINAL_14' or config.get('jobs')!=jobs() or config.get('total_ceiling_s')!=300:
        faults.append('frozen design changed')
    if set(config.get('roots',{}))!={'baseline','candidate'} or config.get('roots',{}).get('baseline',{}).get('commit')!=BASELINE:
        faults.append('frozen source roles changed')
    if not re.fullmatch('[0-9a-f]{40}',str(config.get('roots',{}).get('candidate',{}).get('commit'))):
        faults.append('full candidate commit required')
    if set(config.get('harness',{}))!=set(HARNESS):faults.append('harness closure differs')
    faults.extend(version_faults(config.get('package_versions',{})))
    return faults


def identity(config):
    design=design_faults(config)
    if design:raise RuntimeError('Invalid frozen design: '+str(design))
    inherited.common.clean_tree(REPO)
    if inherited.git(REPO,'rev-parse','HEAD')!=config['harness_root']['commit']:
        raise RuntimeError('Harness checkout changed')
    if config.get('protocol_sha256')!=sha(REPO/PROTOCOL):
        raise RuntimeError('Protocol changed')
    faults=source_review_faults(config)
    if faults:raise RuntimeError('Invalid source declaration: '+str(faults))
    for key,value in config['roots'].items():
        inherited.common.clean_tree(value['path'])
        if inherited.git(value['path'],'rev-parse','HEAD')!=value['commit'] or inherited.source_manifest(Path(value['path']))!=value['source_manifest']:
            raise RuntimeError('Source identity changed:'+key)
    for name,value in config['harness'].items():
        if sha(HERE/name)!=value:raise RuntimeError('Harness changed:'+name)
    if sha(Path(config['python']).resolve())!=config['python_sha256']:raise RuntimeError('Interpreter changed')



# Every reviewed modification/addition is mandatory. No unspecified source can
# differ, and additions do not waive checks on existing arithmetic/proof files.
SOURCE_CHANGE_CONTRACT = {
    'pyproject.toml': dict(operation='M', reason='Package version agrees with the frozen runtime module version.'),
    'src/pgm/__init__.py': dict(operation='M', reason='Version 0.3.7 to 0.3.9.'),
    'src/pgm/algorithms/block/integrated.py': dict(operation='M', reason='Vectorized live-coordinate and stopped-response retirement; bound query recovery and owned compiler cutoff; demand-selected unsplit macro adjoints with unchanged forward/global mass and retained derivative arithmetic, full-route fallback and bounded diagnostics; optional macro preparation requires the checked QueryProblem, preserving private callers without it. Construct recovery inventories only for demanded interior blocks after complete source conversion, retaining each selected block\'s full factor occurrences and elimination order; global forward/scalar/memory paths unchanged. Bind ancestral construction to original query IDs and fingerprint, check returned plan and full-state coverage, and retain original raw indices/K/unknown rows and partial guarantees before public projection; full-query calls keep the legacy constructor/forecast path. Build private inner FT snapshots as builtin tuples via a temporary map iterator, preserving complete conversion and fresh mutable-FT binding checks while omitting repeated inner copies at unchanged metadata charges. Replace both greater-rank-count keys with the equivalent stable descending integer-rank order. After retained-byte admission, omit unusable dense Q allocation when the same construction cutoff has expired; retain full shared demand and all hard-deadline/mass guards. Disclose the extra live-window clock read and possible omission of an expired allocation failure; no wall-time or RSS dominance claim.'),
    'src/pgm/algorithms/block/ancestral_response.py': dict(operation='M', reason='Proper original-query subsets construct only needed transported decoders and normalized deterministic auxiliary leaves, preserving full source/core/erasure accounting. Evaluate the unchanged coefficient recurrence only over requested removed-allele parental dependencies, stopping at retained indicators/founder constants and reusing dead charged topology slots without new keys or variable-size containers. Preserve legacy None/default construction and closure cells; retain selected metadata charges and full output-row reserve. Coefficient pruning preserves K selected physical plans/native input and cannot increase its cumulative named charges; no RSS/time dominance claim. Selected-versus-all-auxiliary native arithmetic/order/enclosures may differ.'),
    'src/pgm/algorithms/block/layered_contraction.py': dict(operation='M', reason='Use the shared 200-byte native diagnostic capacity consistently for host payload charging, ctypes allocation and the FFI call; preserve all native char[200] message bytes and restore the original combined counter/reason payload without changing solve or enclosure arithmetic.'),
    'src/pgm/algorithms/block/macro_adjoint.py': dict(operation='A', reason='Bind demand to physical unsplit tape occurrences, consumer closure and source/query/reduction owner; admit bounded metadata before recognition, retain no numerical payload aliases, and preserve consumer-position cleanup.'),
    'src/pgm/algorithms/block/recovery_plan.py': dict(operation='A', reason='Bind demand, ownership and output columns; charge inspection scratch and compiler cutoffs. Two-sided primary-score bounds select inspection order and can omit a dominated exact forecast without pricing replay memory; reuse positivity from the complete unchanged input-hash scan. Automatic-only preparation may skip incomparable optional work after complete bound nonpositive-input validation, preserving private/default materialization, null exact records, incumbent execution and all source/deadline checks.'),
    'src/pgm/algorithms/block/support_closure.py': dict(operation='M', reason='Record the convergence key after GAC reaches its fixed point; avoid the redundant identical quotient pass. Under exact unchanged axes and identity state maps, a fresh domain-filtered row copy proves the same source-weight equality without Cartesian replay; retain nonidentity comparisons, scalar/decoder/refusal semantics and conservative memory admission, with actual comparisons distinguished from bounded identity-proof counts.'),
    'src/pgm/algorithms/block/recovery_work.py': dict(operation='A', reason='Ordered occurrence indexes preserve exact counts/peak formula under separate 65536 reference/scope caps. Source-bound legacy and shared-forward minima keep original unit weights, positivity/63-bit guards and no memory or whole-cost claim; shared forward contributes cardinality, without an extra scalar operation.'),
    'src/pgm/algorithms/quotient/coarse_envelope.py': dict(operation='M', reason='Use the shared 200-byte native diagnostic capacity consistently for host payload charging, ctypes allocation and the FFI call; preserve all native char[200] message bytes and restore the original combined counter/reason payload without changing coarse solve or enclosure arithmetic.'),
    'src/pgm/algorithms/quotient/pac_actions.py': dict(operation='M', reason='Carry separately bound ancestral original-query demand, verify source/query plan context and selected full-state coverage, and publish original indices; full statistical RequestState inventories, closure/fallback routes, stream risk and RNG stay unchanged.'),
    'src/pgm/algorithms/quotient/unified_pac_planner.py': dict(operation='M', reason='Transport optional ancestral structural-query metadata into RequestState without changing the quotient/PAC inventory, stream identities, risk allocation, scheduling or numerical work.'),
    'src/pgm/algorithms/response/spectral_interaction_exact.py': dict(operation='A', reason='Exact integer-grid centering with unchanged logarithm intervals/proof consumer and deterministic adaptive preflight.'),
    'src/pgm/algorithms/response/spectral_heatbath_run.py': dict(operation='M', reason='Transport only the explicit reviewed construction selector; preserve sampling and response proof arithmetic.'),
    'src/pgm/algorithms/response/spectral_witness.py': dict(operation='M', reason='Reviewed construction selector and metadata only; logarithms, proposal and spectral proof arithmetic stay unchanged.'),
    'src/pgm/algorithms/structural/cex_executor.py': dict(operation='M', reason='Separate requested numerator demand from required reverse contexts; preserve actual native counters and eliminate redundant exact-conversion rational temporaries while retaining binary64 values, rounding labels and range checks. Define and consistently charge/allocate/pass the shared 200-byte native diagnostic capacity; 29 counter words plus this buffer restore the original 22-word/256-byte combined payload while preserving every source-bound native message.'),
    'src/pgm/algorithms/structural/cex_kernel.cpp': dict(operation='M', reason='Omit unrequested numerator arithmetic while retaining forward/global/reverse demands. Replace initial identity multiplications with checked copies, preserving source occurrence/order, canonical positive zero, range checks, original conservative error labels and actual multiply-call accounting; all later products remain. Pack immutable numerator-request and reverse-context bits into the original charged mask, preserving requested bits under ancestor propagation and restoring mandatory native storage without changing K arithmetic, labels, counter ABI or full-model mass obligations; format 2 remains mask-free.'),
    'src/pgm/algorithms/structural/closure_scout.py': dict(operation='M', reason='Copy the completed bounded substitution-proof record into the existing scout certificate; retain the exact weight-equality rule, actual comparison count and nonempty-closure positive-mass disclaimer.'),
    'src/pgm/algorithms/structural/conditional_bounds.py': dict(operation='M', reason='Skip discarded initial extrema storage; reuse exact reciprocal odds and isolated normalization after global support admission, with one BITS-only old-construction fallback that restores live arena ownership while retaining trial charges; preserve endpoints and propagation.'),
    'src/pgm/algorithms/structural/core.py': dict(operation='M', reason='Separate frozen compute and completed-result publication deadlines; price only the explicitly selected stream route, preserving its graph/domain forecast and absolute recognition deadline while omitting unused support/geometry order search; general discovery and verification stay unchanged.'),
    'src/pgm/algorithms/structural/native_exact.py': dict(operation='M', reason='Apply the same compute/publication envelope to admitted native and source DAG paths; unchanged forecasts/rates.'),
    'src/pgm/algorithms/structural/stream_kernel.cpp': dict(operation='M', reason='Preserve the frozen legacy four/seven-counter symbol prefix, including selected Gray-bit iteration. Add separately admitted twelve/fifteen-counter entrypoints for static bit-and-E1 leaf invariance: omit only unchanged tree sets, preserve all assignments/global sums/retained numerators/error labels and original dense per-axis loops, report actual operation/omission counts and retain deadline guards.'),
    'src/pgm/algorithms/structural/stream_float.py': dict(operation='M', reason='Select the additive invariant-update ABI with an explicit legacy control; preserve complete source conversion and mass validation, pre-admit metadata under the original native limit with LOCAL_MEMORY legacy fallback, and bound detailed diagnostics while retaining all aggregate counters.'),
    'src/pgm/backends/base.py': dict(operation='M', reason='Transport the structural compute deadline through the bound query context.'),
    'src/pgm/backends/block.py': dict(operation='M', reason='Forward the existing validated QueryProblem to bound recovery preparation.'),
    'src/pgm/backends/quotient.py': dict(operation='M', reason='Forward the existing verified QueryProblem original-variable tuple and fingerprint only as ancestral structural demand; keep all other quotient/PAC work and final public validation/projection contracts unchanged.'),
    'src/pgm/backends/response.py': dict(operation='M', reason='Automatic response requests use the reviewed adaptive spectral constructor selector.'),
    'src/pgm/backends/structural.py': dict(operation='M', reason='Enforce compute/return envelope and preserve completed verified incumbents through publication.'),
    'src/pgm/backends/worker.py': dict(operation='M', reason='Bind compute envelope; project requested rows only after complete raw validation, clear refused mass witnesses and bind the authoritative publication stamp to this worker invocation.'),
    'src/pgm/planning/decisions.py': dict(operation='M', reason='Describe requested ancestral response construction/recovery separately from the unchanged full statistical quotient/PAC inventory and global model obligations; diagnostic wording only, with no changed forecast, admission or certificate.'),
    'src/pgm/planning/features.py': dict(operation='M', reason='Clarify only stream forecast description strings: nominal legacy arithmetic, separately admitted invariant-update metadata and arithmetic-only scope; numeric forecasts/rates/admission unchanged.'),
    'src/pgm/planning/stream_cost.py': dict(operation='M', reason='Retain every original legacy arithmetic and scheduling formula; add explicit exact-legacy/adaptive-arithmetic-upper-bound and excluded-recognition/bookkeeping scope metadata, with no whole-work or time bound.'),
    'src/pgm/policies/automatic.py': dict(operation='M', reason='Policy 9 structural compute-share admission using existing reserves; no changed work rate or risk shares.'),
    'src/pgm/runtime/attempts.py': dict(operation='M', reason='Preserve execution-window and validation/emission metadata; authenticate timely publication/closed owned work before reconciliation under unchanged deadlines. Copy only bounded builtin engine phase diagnostics, without changing acceptance or treating overlapping phases as exhaustive timing.'),
    'src/pgm/runtime/completion.py': dict(operation='A', reason='Independently validate launch/worker/receipt identities, original query certificates and timely owned-work closure before the unchanged attempt boundary; missing or ambiguous evidence refuses reconciliation.'),
    'src/pgm/runtime/envelope.py': dict(operation='A', reason='Pure frozen structural allocation and compute/worker/attempt boundary validation.'),
    'src/pgm/runtime/supervise.py': dict(operation='M', reason='Record invocation identities and a post-cleanup natural owned-work closure observation; preserve enforcement deadlines, resource bounds and kill/reap requirements.'),
    'src/pgm/switchboard.py': dict(operation='M', reason='Create and pass one structural compute-share allocation and retain the existing parent-owned QueryProblem for completion validation; preserve other attempt schedules.'),
    'src/pgm/validation/publication.py': dict(operation='M', reason='Validate full raw geometry/simplex before requested projection; retain refusal/mass semantics and add a worker-owned stamp at the existing authoritative precommit deadline sample.'),
}
# Exact reviewed wiring/closure bytes; later edits require prospective review
# and a new committed declaration, not a mutable caller-supplied waiver.
NARROW_SOURCE_BLOBS = {
    'src/pgm/algorithms/block/integrated.py': '2be67fb981ba8659a010ce55a50e72418f231111fa403c159c18baea27c63b73',
    'src/pgm/algorithms/block/ancestral_response.py': '50f568abd5aa253e7844e415b7c164849485981118eabf83009b80bd84785aad',
    'src/pgm/algorithms/block/layered_contraction.py': 'bf1e76f122e198168adcd6da80a88c392ffad0a1a644d925f9c43af4a1d84bc6',
    'src/pgm/algorithms/block/macro_adjoint.py': 'fccd84f34790ca639be635d1f0928da10c68561dae0e13c8caf1e3c70c7caee0',
    'src/pgm/algorithms/block/recovery_plan.py': '9ded72a85df20707104c5cbc6938507204479c1e5263aa87fa1df91b1a8a4a51',
    'src/pgm/algorithms/block/recovery_work.py': 'b0e0b0a9f73de1bcc92bf841e4f4d0d63c4574989f0a56efcc052132349a1d70',
    'src/pgm/algorithms/block/support_closure.py': 'd2b639a0856ce5555e4fd6a3b54ed480ff99769048731aa2831a3945cb55c717',
    'src/pgm/algorithms/quotient/coarse_envelope.py': 'd9eb3efefc6da970258bef93262fabd85d4614d7d9969d511ab383ca501a9edc',
    'src/pgm/algorithms/quotient/pac_actions.py': '49e0a1ff54a9e5b75b041d3703b204890856f8102bf1d948f9e090f236bdb592',
    'src/pgm/algorithms/quotient/unified_pac_planner.py': 'a71c48975abd014d704c7459605bc298bb4548d0eb67459298dd29f57bf0bca7',
    'src/pgm/algorithms/response/spectral_witness.py': '44a2e3ad565e2a7ef9c12fb82c1ec22cd7bd0ea96aabaa1f68b9893f2aa5e296',
    'src/pgm/algorithms/response/spectral_interaction_exact.py': 'ba46ad5c55d591a962bc9c6588366ee523e591f22667d914987dcc75a1d807ca',
    'src/pgm/algorithms/response/spectral_heatbath_run.py': '97e1b7946e258cce9f11237524b6feeba0f216f8e382698246cc749265db880e',
    'src/pgm/algorithms/structural/cex_executor.py': '951a535e45096cf961fc1468d78a530391a2ea380fd7e1956cccb1bb805f6ac7',
    'src/pgm/algorithms/structural/cex_kernel.cpp': '4ef80a235c02c59c9e6cba6664fbf2c84522e0ed3b6a45d08373c6454b9359fd',
    'src/pgm/algorithms/structural/closure_scout.py': 'de85b7d3ae97c601eb81e991f94eaf00382a75ceff9fa89d4d6cde88f6c1e032',
    'src/pgm/algorithms/structural/conditional_bounds.py': '429b56fcc84af2f0261db1bb7aafa89376916b7e7c98b8ad44be3575c6570cc7',
    'src/pgm/algorithms/structural/core.py': '8f0dfe46eee48061fb3d970f27bbdb734a3acc2bfd7e96bc0cfb549ecf9664f3',
    'src/pgm/algorithms/structural/stream_kernel.cpp': 'e2ccf35e6c23a4dc342c179b4aa25cfc93faa8e2262c38df47d5b3083aa3a30a',
    'src/pgm/algorithms/structural/stream_float.py': '162e8840ce714bdaff152feb0dd0c4b095d8e8a3646ab6d3598db53bfd26e82e',
    'src/pgm/backends/response.py': 'e2de0fe20f210fb91023f1ad841f812b4f1c1b0569fc4bb71eb5551758e2ce41',
    'src/pgm/backends/quotient.py': '7275ffb9f796a41a7e35d6796ffad0e58ee2ebf66423ef1f06c0578be7a0d7b1',
    'src/pgm/backends/worker.py': 'c3613231d3a4a0ade0aea32c94473c40cd57700ae20073bf13a1ba94eba101b9',
    'src/pgm/planning/decisions.py': '621b493544bf58f53888e3f5d2e0bcf2489183043e7f7390dcdbcee4abdead33',
    'src/pgm/planning/features.py': '6f774b5d5044f072102fca1e058e2392063968b3cc9510b31a6a41930b954e2e',
    'src/pgm/planning/stream_cost.py': 'c40be4114862f9c5a3c650347824df2d95dc06020223d97f7151c4fb17a0ca0b',
    'src/pgm/runtime/attempts.py': 'c6b545140a00be6ddc90b46747042435859d8f7c5266d1812de653df9ef71f39',
    'src/pgm/runtime/completion.py': '1b2300270cae9975c2f8e586f028734203107cc45c4dc0a3900fa02b258033c8',
    'src/pgm/runtime/supervise.py': '4bcf4efc5fff07bea57879f40e1ccb34cdcc2c792fb2750741c376e4c05233a4',
    'src/pgm/switchboard.py': '02b3d7efe16bb56106b45f213c15ffbcbea4df288abc7ac1df73dbde79140ea7',
    'src/pgm/validation/publication.py': 'ac8246f5f873858c9daf737426afe3a88d6d108a800952b2172e96fac9220dc0',
}
PROTECTED_PREFIXES = ('src/pgm/',)
PROTECTED_FILES = ('pyproject.toml',)


def protected(path):
    return path.startswith(PROTECTED_PREFIXES) or path in PROTECTED_FILES


def inference_source_review(config):
    manifests={key:{name:digest for name,digest in root['source_manifest'].items() if protected(name)}
               for key,root in config['roots'].items()}
    left,right=manifests['baseline'],manifests['candidate']
    differences=sorted(name for name in set(left)|set(right) if left.get(name)!=right.get(name))
    declared=set(SOURCE_CHANGE_CONTRACT)
    unexpected=sorted(set(differences)-declared)
    missing=sorted(declared-set(differences))
    rows=[];wrong=[]
    for name in differences:
        operation='A' if name not in left else 'D' if name not in right else 'M'
        contract=SOURCE_CHANGE_CONTRACT.get(name,{})
        if contract and operation!=contract['operation']:wrong.append(name)
        rows.append(dict(path=name,operation=operation,baseline_sha256=left.get(name),
                         candidate_sha256=right.get(name),reason=contract.get('reason')))
    reviewed_blob_mismatches=sorted(name for name,digest in NARROW_SOURCE_BLOBS.items() if right.get(name)!=digest)
    valid=bool(left) and bool(right) and not unexpected and not missing and not wrong and not reviewed_blob_mismatches
    return dict(status='DECLARED_CHANGES' if valid else 'INVALID',
                baseline_files=len(left),candidate_files=len(right),
                unchanged_files=sum(left.get(name)==right.get(name) for name in set(left)&set(right)),
                differences=rows,unexpected_changes=unexpected,missing_declared_changes=missing,
                wrong_operations=wrong,reviewed_blob_mismatches=reviewed_blob_mismatches,scope=[*PROTECTED_PREFIXES,*PROTECTED_FILES],
                limitation='Exact source disclosure, not a proof of soundness; the unchanged fixed-work oracle and counter gates are independent.')


def source_review_faults(config):
    faults=[];current=inference_source_review(config)
    if config.get('source_change_contract')!=SOURCE_CHANGE_CONTRACT:faults.append('source change declaration differs')
    if config.get('inference_source_review')!=current:faults.append('frozen inference source delta differs')
    if current['status']!='DECLARED_CHANGES':faults.append('undeclared, omitted or wrong-operation inference source')
    return faults


def parse_versions(module_text,project_text):
    values=[]
    for node in ast.parse(module_text).body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='__version__' for t in node.targets):
            values.append(ast.literal_eval(node.value))
    if len(values)!=1 or not isinstance(values[0],str):raise ValueError('Expected one literal module version')
    project=tomllib.loads(project_text)['project']['version']
    if not isinstance(project,str):raise ValueError('Expected literal project version')
    return dict(module=values[0],project=project)


def version_faults(records):
    faults=[]
    if set(records)!={'baseline','candidate'}:faults.append('version root inventory')
    for key,expected in (('baseline','0.3.7'),('candidate',CANDIDATE_VERSION)):
        if records.get(key)!=dict(module=expected,project=expected):faults.append('package/module version:'+key)
    return faults


def blob(commit,path):
    return subprocess.check_output(['git','-C',str(REPO),'show',commit+':'+path],timeout=30)


def source_versions(config):
    return {key:parse_versions(blob(root['commit'],'src/pgm/__init__.py').decode(),
                               blob(root['commit'],'pyproject.toml').decode())
            for key,root in config['roots'].items()}


def archived_source_identity(config,issues):
    roots={key:dict(commit=value['commit'],sources=value['source_manifest']) for key,value in config['roots'].items()}
    roots['harness']=dict(commit=config['harness_root']['commit'],
        sources={**{'benchmarks/external/'+name:digest for name,digest in config['harness'].items()},
                 PROTOCOL:config['protocol_sha256']})
    record=validation.source_objects(dict(roots=roots),issues,repo=REPO)
    # Hashes alone cannot reveal a removed manifest entry. Authenticate the
    # complete protected path inventory independently from each frozen tree.
    for key,root in config['roots'].items():
        try:
            names=inherited.git(REPO,'ls-tree','-r','--name-only',root['commit'],'--','src/pgm','pyproject.toml').splitlines()
            if set(names)!={p for p in root['source_manifest'] if protected(p)}:
                issues.append('incomplete protected Git source closure:'+key)
        except (OSError,subprocess.SubprocessError):issues.append('protected Git tree unavailable:'+key)
    try:
        inherited.git(REPO,'merge-base','--is-ancestor',BASELINE,config['roots']['candidate']['commit'])
        versions=source_versions(config)
        issues.extend(version_faults(versions))
        if config.get('package_versions')!=versions:issues.append('frozen package versions differ')
        record['package_versions']=versions
    except (OSError,ValueError,KeyError,SyntaxError,subprocess.SubprocessError):
        issues.append('package version or ancestry verification failed')
    return record


def compare(left,right):
    """Same-family identity, independent of old full-recovery counter assumptions."""
    reasons=[]
    for key in ('schema','case','mode','seed','fixture','reference_program'):
        if left.get(key)!=right.get(key):reasons.append(key)
    for key in ('python','numpy','machine','byteorder','thread_environment','native_modules','mapped_numerical_libraries'):
        if left.get('runtime',{}).get(key)!=right.get('runtime',{}).get(key):reasons.append('runtime.'+key)
    if left.get('truth_faults') or right.get('truth_faults'):reasons.append('independent truth')
    for arm,record in (('baseline',left),('candidate',right)):
        if record.get('numerical_sha256')!=mechanism.fixed.digest(record.get('numerical')):
            reasons.append(arm+' numerical digest')
        reasons.extend(arm+' plan '+fault for fault in mechanism.plan_faults(record))
        counts,ref=record.get('instrumented_counts',{}),record.get('reference_program',{})
        if record.get('mode')=='shared':
            if (counts.get('shared_forward')!=ref.get('forward_steps',-1)*3
                    or counts.get('shared_backward')!=ref.get('reverse_steps',-1)*3):
                reasons.append(arm+' instrumented shared steps')
        elif counts.get('exact_forward')!=ref.get('forward_steps'):
            reasons.append(arm+' instrumented exact steps')
    if reasons:return dict(status='INVALID',reasons=reasons,counter_gate='FAIL',diagnostic_only=True)
    same=left.get('numerical')==right.get('numerical')
    counters=left.get('instrumented_counts')==right.get('instrumented_counts')
    # Plan validation above checks actual counted operations against an independent
    # fixture tape in both arms, including empty/zero responses and root work.
    return dict(status='IDENTICAL' if same else 'DIFFERENT',
        counter_gate='PASS' if counters else 'FAIL',
        baseline_counts=left.get('instrumented_counts'),candidate_counts=right.get('instrumented_counts'),
        diagnostic_only=True,performance_claim=False)


def freeze(args):
    if not isinstance(args.candidate_commit,str) or not re.fullmatch('[0-9a-f]{40}',args.candidate_commit):
        raise ValueError('Explicit full candidate commit required')
    inherited.common.clean_tree(REPO)
    if args.run_dir.exists() and any(p.name!='.runner.lock' or p.is_symlink() or not p.is_file() for p in args.run_dir.iterdir()):
        raise RuntimeError('Mechanism freeze destination must be empty apart from its regular runner lock')
    roots={'baseline':Path(args.baseline_root).resolve(),'candidate':Path(args.candidate_root).resolve()}
    if inherited.git(roots['baseline'],'rev-parse','HEAD')!=BASELINE:raise RuntimeError('Wrong baseline')
    if inherited.git(roots['candidate'],'rev-parse','HEAD')!=args.candidate_commit:raise RuntimeError('Wrong candidate')
    inherited.git(roots['candidate'],'merge-base','--is-ancestor',BASELINE,args.candidate_commit)
    inventory=jobs()
    if sum(j['outer_seconds']+2 for j in inventory)>300:raise RuntimeError('Reservation exceeds300s')
    config=dict(schema='PGM_RETURN_ARITHMETIC_FINAL_14',python=str(Path(sys.executable).absolute()),
                python_sha256=sha(Path(sys.executable).resolve()),
                roots={k:dict(path=str(p),commit=inherited.git(p,'rev-parse','HEAD'),source_manifest=inherited.source_manifest(p)) for k,p in roots.items()},
                harness={name:sha(HERE/name) for name in HARNESS},protocol_sha256=sha(REPO/PROTOCOL),
                harness_root=dict(path=str(REPO),commit=inherited.git(REPO,'rev-parse','HEAD')),jobs=inventory,total_ceiling_s=300,
                numerical_projection='Arrays and float bits, exponents, rho, cols, conservative workspace/chunk inputs, root and certificate state; plan metadata separately validated.',
                required_mechanism='Both shared-plan arms retain identical fixed-work numerical state and independently valid identical counters. Adaptive retirement and native demand have separate controls; no timing gain is claimed here.',
                native_execution='NumPy only; no archived native binaries executed',frozen_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))
    config['source_change_contract'] = dict(SOURCE_CHANGE_CONTRACT)
    config['package_versions'] = source_versions(config)
    config['inference_source_review'] = inference_source_review(config)
    identity(config)
    issues=source_review_faults(config)
    archived_source_identity(config,issues)
    if issues:raise RuntimeError('Uncommitted or invalid frozen source: '+str(issues))
    args.run_dir.mkdir(parents=True,exist_ok=True);write(args.run_dir/'FREEZE.json',config)
    print(json.dumps({'frozen':True,'cells':len(inventory),'ceiling_s':300}))
    return 0


def run(args):
    config=json.loads((args.run_dir/'FREEZE.json').read_text());identity(config)
    ledger=args.run_dir/'RECEIPTS.jsonl';(args.run_dir/'runs').mkdir(exist_ok=True)
    if list((args.run_dir/'runs').iterdir()) or ledger.exists():raise RuntimeError('No silent continuation or retry')
    for job in config['jobs']:
        identity(config);charged=inherited.charged_seconds([ledger])
        if charged+job['outer_seconds']+2>300:raise RuntimeError('Mechanism ceiling reached')
        folder=args.run_dir/'runs'/job['job'];folder.mkdir()
        root=config['roots'][job['arm']]['path']
        command=[config['python'],str(HERE/'computation_plan11_mechanism.py'),'cell','--source-root',root,
                 '--case',job['case'],'--mode',job['mode'],'--seed',str(job['seed']),'--output',str(folder/'result.json')]
        supervisor=[config['python'],str(HERE/'strict_supervisor.py'),'--ledger',str(ledger),
                    '--scope',SCOPE,'--job',job['job'],'--timeout',str(job['outer_seconds']),
                    '--mem-gib','3','--interval','.01','--cwd',root,'--stdout',str(folder/'stdout.log'),
                    '--stderr',str(folder/'stderr.log'),'--',*command]
        env=dict(os.environ,PYTHONPATH=str(Path(root)/'src'),PYTHONHASHSEED='0',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1')
        write(folder/'launch.json',dict(job=job,command=command,supervisor=supervisor,source=config['roots'][job['arm']],environment={k:env[k] for k in ('PYTHONPATH','PYTHONHASHSEED','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS')}))
        with (folder/'supervisor.log').open('w') as log: subprocess.run(supervisor,env=env,stdout=log,stderr=subprocess.STDOUT,check=False)
        receipt=inherited.terminal_receipt(ledger,job['job']);identity(config)
        row=dict(job,identity_ok=True,receipt=receipt,artifact_sha256={p.name:sha(p) for p in folder.iterdir() if p.is_file()})
        write(folder/'cell.json',row);print(json.dumps({'job':job['job'],'outcome':receipt['outcome'],'returncode':receipt['returncode']}),flush=True)
    return 0


def launch_faults(config,job,launch,receipt,starts):
    faults=[];root=config['roots'][job['arm']];cmd=launch.get('command',[])
    if launch.get('job')!=job or launch.get('source')!=root:faults.append('launch binding')
    if len(cmd)!=13:
        faults.append('launch command')
    else:
        expected=[config['python'],str(Path(config['harness_root']['path'])/'benchmarks/external/computation_plan11_mechanism.py'),'cell',
                  '--source-root',root['path'],'--case',job['case'],'--mode',job['mode'],
                  '--seed',str(job['seed']),'--output',cmd[-1]]
        if cmd!=expected or Path(cmd[-1]).name!='result.json':faults.append('launch command')
        folder=Path(cmd[-1]).parent;ledger=folder.parent.parent/'RECEIPTS.jsonl'
        expected_supervisor=[config['python'],str(Path(config['harness_root']['path'])/'benchmarks/external/strict_supervisor.py'),'--ledger',str(ledger),
            '--scope',SCOPE,'--job',job['job'],'--timeout',str(job['outer_seconds']),
            '--mem-gib','3','--interval','.01','--cwd',root['path'],'--stdout',str(folder/'stdout.log'),
            '--stderr',str(folder/'stderr.log'),'--',*cmd]
        if launch.get('supervisor')!=expected_supervisor:faults.append('supervisor binding')
    expected_env=dict(PYTHONPATH=str(Path(root['path'])/'src'),PYTHONHASHSEED='0',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1')
    if launch.get('environment')!=expected_env:faults.append('launch environment')
    if len(starts)!=1:faults.append('start inventory')
    else:
        start=starts[0]
        if (start.get('cmd')!=cmd or start.get('jid')!=receipt.get('jid') or start.get('cwd')!=root['path']
            or start.get('job')!=job['job'] or start.get('timeout_s')!=job['outer_seconds']
            or start.get('mem_cap_gib')!=3 or start.get('scope')!=SCOPE):faults.append('start binding')
    if receipt.get('timeout_s')!=job['outer_seconds'] or receipt.get('mem_cap_gib')!=3 or receipt.get('scope')!=SCOPE:faults.append('receipt contract')
    return faults


def result_faults(config,job,result):
    faults=[];root=config['roots'][job['arm']]
    if result.get('schema')!=mechanism.SCHEMA or any(result.get(k)!=job[k] for k in ('case','mode','seed')):faults.append('result binding')
    if result.get('source')!=dict(root=root['path'],head=root['commit'],pgm_module=str(Path(root['path'])/'src/pgm/__init__.py')):faults.append('import binding')
    if result.get('harness_sha256')!=config['harness']['computation_plan11_mechanism.py']:faults.append('worker harness')
    if result.get('published')!=0 or result.get('diagnostic_only') is not True:faults.append('diagnostic publication')
    imported=result.get('runtime',{}).get('imported_pgm_sources',{})
    if not {'pgm.algorithms.block.integrated','pgm.planning.computation'}<=set(imported):
        faults.append('missing imported inference source bindings')
    for module,value in imported.items():
        relative='src/'+module.replace('.','/')+'.py'
        if relative not in root['source_manifest']:relative=relative[:-3]+'/__init__.py'
        if root['source_manifest'].get(relative)!=value:faults.append('imported source:'+module)
    return faults


def analyze(args):
    config=json.loads((args.run_dir/'FREEZE.json').read_text());records={};issues=[];cells=[]
    receipts=inherited.checks.receipts(args.run_dir/'RECEIPTS.jsonl')
    actual_folders={p.name for p in (args.run_dir/'runs').iterdir() if p.is_dir()}
    if actual_folders!={j['job'] for j in config['jobs']}:issues.append('cell directory inventory')
    events=[json.loads(line) for line in (args.run_dir/'RECEIPTS.jsonl').read_text().splitlines() if line.strip()]
    issues.extend(design_faults(config))
    for name,expected in config['harness'].items():
        if sha(HERE/name)!=expected:issues.append('harness changed:'+name)
    if config.get('protocol_sha256')!=sha(REPO/PROTOCOL):issues.append('protocol changed')
    source_identity=archived_source_identity(config,issues)
    issues.extend(validation.validate_execution_order(config['jobs'],events))
    if [e['job'] for e in events if e.get('kind')=='START']!=[j['job'] for j in config['jobs']]:issues.append('execution order')
    if len(receipts)!=len(config['jobs']) or len({r['jid'] for r in receipts})!=len(receipts):issues.append('terminal receipt inventory')
    for job in config['jobs']:
        folder=args.run_dir/'runs'/job['job']
        if not (folder/'cell.json').exists():issues.append('missing cell:'+job['job']);continue
        cell=json.loads((folder/'cell.json').read_text());cells.append(cell)
        receipt=[r for r in receipts if r['job']==job['job']]
        if len(receipt)!=1 or cell.get('receipt')!=receipt[0]:issues.append('receipt differs:'+job['job']);continue
        receipt=receipt[0]
        if any(cell.get(k)!=v for k,v in job.items()):issues.append('cell job mismatch:'+job['job'])
        launch=json.loads((folder/'launch.json').read_text())
        starts=[e for e in events if e.get('kind')=='START' and e.get('job')==job['job']]
        issues.extend(v+':'+job['job'] for v in launch_faults(config,job,launch,receipt,starts))
        if not cell.get('identity_ok') or receipt['outcome']!='COMPLETED' or receipt['returncode']!=0 or receipt.get('cleanup_unresolved') is not False or receipt.get('group_empty_at_receipt') is not True or receipt.get('nested_groups_live_at_receipt')!=0:issues.append('invalid completion:'+job['job'])
        if set(cell.get('artifact_sha256',{}))!={'launch.json','result.json','stdout.log','stderr.log','supervisor.log'}:
            issues.append('artifact inventory:'+job['job'])
        if type(receipt.get('wall_s')) not in (int,float) or not 0<=receipt['wall_s']<=job['outer_seconds']:
            issues.append('cell resource deadline:'+job['job'])
        for name,expected in cell['artifact_sha256'].items():
            if Path(name).name!=name or sha(folder/name)!=expected:issues.append('artifact changed:'+job['job'])
        if (folder/'result.json').exists():
            result=json.loads((folder/'result.json').read_text())
            issues.extend(v+':'+job['job'] for v in result_faults(config,job,result))
            records[job['mode'],job['case'],job['seed'],job['arm']]=result
    pairs=[]
    for mode,case,seed in sorted({(j['mode'],j['case'],j['seed']) for j in config['jobs']}):
        left=records.get((mode,case,seed,'baseline'));right=records.get((mode,case,seed,'candidate'))
        pair=dict(mode=mode,case=case,seed=seed)
        if left is None or right is None:pair.update(status='MISSING')
        else:pair.update(compare(left,right))
        pairs.append(pair)
    if any(type(r.get('wall_s')) not in (int,float) or not math.isfinite(r['wall_s']) or r['wall_s']<0 for r in receipts):
        issues.append('Invalid receipt wall')
    charge=sum(r['wall_s'] for r in receipts if type(r.get('wall_s')) in (int,float) and math.isfinite(r['wall_s']) and r['wall_s']>=0)
    if charge>300:issues.append('mechanism ceiling exceeded')
    parity=all(p['status']=='IDENTICAL' and p.get('counter_gate')=='PASS' for p in pairs)
    source_review=inference_source_review(config)
    issues.extend(source_review_faults(config))
    output=dict(schema='PGM_RETURN_ARITHMETIC_FINAL_ANALYSIS_14',validity='PASS' if not issues and len(cells)==len(config['jobs']) else 'FAIL',
                fixed_work='IDENTICAL' if parity else 'FAIL',inference_source=source_review,archive_identity=source_identity,
                issues=issues,pairs=pairs,recorded_cells=len(cells),expected_cells=len(config['jobs']),charged_s=charge,ceiling_s=300,
                diagnostic_only=True,published=0,speed_claim=False)
    write(args.run_dir/'ANALYSIS.json',output)
    print(json.dumps({k:output[k] for k in ('validity','fixed_work','recorded_cells','charged_s')}))
    return 0 if not issues and parity else 2


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('freeze','run','analyze'));parser.add_argument('--run-dir',required=True,type=Path)
    parser.add_argument('--baseline-root');parser.add_argument('--candidate-root');parser.add_argument('--candidate-commit')
    args=parser.parse_args(argv);args.run_dir=args.run_dir.expanduser().resolve()
    if args.action=='freeze' and any(getattr(args,k) is None for k in ('baseline_root','candidate_root','candidate_commit')):parser.error('freeze needs baseline/candidate roots and commit')
    with inherited.exclusive_run(args.run_dir):
        return globals()[args.action](args)
if __name__=='__main__':raise SystemExit(main())
