#!/usr/bin/env python3
"""Replay PAC execution round8 from a relocated source checkout without creator path reads.

0 means byte-identical replay and eligible campaign;1 means identical replay
with a scientific/release hold;2 means evidence or replay mismatch.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys


def sha(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def require_baseline_objects(result):
    objects=result.get('archived_identity',{}).get('baseline_source_objects',{})
    if objects.get('status')!='CHECKED' or any(objects.get('roots',{}).get(key,{}).get('status')!='CHECKED' for key in ('baseline','parent')):
        raise ValueError('Both baseline source closures must verify against restored Git objects')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('code-checkout','run-dir','output-dir'):parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--expected-dir',type=Path)
    args=parser.parse_args(argv)
    code=args.code_checkout.expanduser().resolve();run=args.run_dir.expanduser().resolve();output=args.output_dir.expanduser().resolve()
    expected=(args.expected_dir or run).expanduser().resolve()
    if output.is_relative_to(run) or output.is_relative_to(code):parser.error('Output must be outside evidence/source')
    if output.exists() and any(output.iterdir()):parser.error('Output must be empty')
    output.mkdir(parents=True,exist_ok=True);receipt=dict(replay_ok=False)
    try:
        frozen=json.loads((run/'FREEZE.json').read_text())
        if frozen.get('schema')!='PGM_PAC_EXECUTION_8':raise ValueError('Not PAC execution round8')
        old_roots=[Path(root['path']).resolve() for root in frozen['roots'].values()]
        if any(code.is_relative_to(root) or run.is_relative_to(root) for root in old_roots):raise ValueError('Relocate source and evidence outside creator roots')
        names=['ANALYSIS.json','PAIRS.csv','REPORT.md','CONTRACTS.csv']
        protected={str(run/name):sha(run/name) for name in ('FREEZE.json','RECEIPTS.jsonl')}
        protected.update({str(expected/name):sha(expected/name) for name in names})
        scripts=code/'benchmarks/external'
        for name,digest in frozen['harness_files'].items():
            if sha(scripts/name)!=digest:raise ValueError('Restored harness differs:'+name)
        if sha(__file__)!=frozen['harness_files']['replay_pac_execution8.py']:raise ValueError('Run exact frozen replay helper')
        denied=[]
        def guard(event,arguments):
            if event!='open' or not arguments:return
            path=arguments[0]
            if isinstance(path,(str,bytes,os.PathLike)):
                resolved=Path(os.fsdecode(path)).resolve()
                if any(resolved.is_relative_to(root) for root in old_roots):denied.append(str(resolved));raise PermissionError('Creator source unavailable:'+str(resolved))
        sys.addaudithook(guard)
        for module in ('analyze_pac_execution8','run_pac_execution8','run_query_projection7','run_performance5','query_reader5','analyze_performance4','run_performance4','run_suite','benchmark_validity'):
            sys.modules.pop(module,None)
        sys.path.insert(0,str(scripts));os.chdir(output)
        analyzer=importlib.import_module('analyze_pac_execution8')
        if analyzer.h.REPO.resolve()!=code:raise ValueError('Reader bound to another checkout')
        bindings=[]
        for task in frozen['tasks']:
            relocated=analyzer._relocate_task(task,frozen)
            for key in ('model','evidence'):
                path=Path(relocated[key]).resolve()
                if not path.is_relative_to(code) or sha(path)!=task[key+'_sha256']:raise ValueError('Relocated input binding:'+task['name'])
                bindings.append(dict(task=task['name'],field=key,path=str(path.relative_to(code)),sha256=task[key+'_sha256']))
        _,rows,result=analyzer.analyze(run)
        require_baseline_objects(result)
        analyzer.write_report(output,result)
        comparison={name:dict(expected_sha256=sha(expected/name),replayed_sha256=sha(output/name),identical=(expected/name).read_bytes()==(output/name).read_bytes()) for name in names}
        unchanged=all(sha(path)==digest for path,digest in protected.items())
        receipt.update(code_checkout=str(code),run_dir=str(run),output_dir=str(output),freeze_sha256=sha(run/'FREEZE.json'),
            input_bindings=bindings,relocated_input_files=len(bindings),creator_roots_unavailable_for_reads=list(map(str,old_roots)),blocked_creator_reads=denied,
            report_comparison=comparison,protected_evidence_unchanged=unchanged,recorded_cells=len(rows),validity=result['validity'],release=result['release'],
            replay_ok=bool(unchanged and not denied and all(c['identical'] for c in comparison.values())))
        status=0 if result['validity']=='PASS' and result['release']['decision']=='ELIGIBLE' else 1
        if not receipt['replay_ok']:status=2
    except Exception as error:receipt['error']=repr(error);status=2
    (output/'REPLAY_RECEIPT.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    print(json.dumps({key:receipt.get(key) for key in ('replay_ok','recorded_cells','validity','release','error')}))
    return status

if __name__=='__main__':raise SystemExit(main())
