#!/usr/bin/env python3
"""Restore-only round9 analysis.0=identical statisticalPASS;1=identical other verdict;2=mismatch.

No creator input, source, compiler or native path is read. Git objects and
hash-bound archived artifacts authenticate the executable/source identities.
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
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def require_source_objects(result):
    objects = result.get('archived_identity', {}).get('source_objects', {})
    if objects.get('status') != 'CHECKED' or set(objects.get('roots', {})) != {'baseline', 'candidate', 'harness'} or any(r.get('status') != 'CHECKED' for r in objects['roots'].values()):
        raise ValueError('All three source closures must verify against restored Git objects')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('code-checkout', 'run-dir', 'output-dir'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--expected-dir', type=Path)
    args = parser.parse_args(argv)
    code, run, output = (getattr(args, n).expanduser().resolve() for n in ('code_checkout', 'run_dir', 'output_dir'))
    expected = (args.expected_dir or run).expanduser().resolve()
    if any(output.is_relative_to(path) or path.is_relative_to(output) for path in (code, run, expected)):
        parser.error('Output must not overlap evidence, expected reports or source')
    if output.exists() and any(output.iterdir()):
        parser.error('Output must be empty')
    output.mkdir(parents=True, exist_ok=True)
    receipt = dict(replay_ok=False)
    try:
        frozen = json.loads((run / 'FREEZE.json').read_text())
        if frozen.get('schema') != 'PGM_QUERY_PERFORMANCE_9':
            raise ValueError('Not query performance round9')
        old_roots = [Path(r['path']).resolve() for r in frozen['roots'].values()]
        if any(path.is_relative_to(old) for path in (code, run, output) for old in old_roots):
            raise ValueError('Relocate source and evidence outside creator source roots')
        names = ('ANALYSIS.json', 'PAIRS.csv', 'CONTRACTS.csv', 'REPORT.md')
        protected = {str(run / name): sha(run / name) for name in ('FREEZE.json', 'JOBS.json', 'RECEIPTS.jsonl')}
        protected.update({str(expected / name): sha(expected / name) for name in names})
        scripts = code / 'benchmarks/external'
        for name, digest in frozen['harness_files'].items():
            if sha(scripts / name) != digest:
                raise ValueError('Restored harness differs:' + name)
        if sha(__file__) != frozen['harness_files']['replay_query_performance9.py']:
            raise ValueError('Run the exact frozen replay helper')
        denied = []
        def guard(event, arguments):
            if event != 'open' or not arguments:
                return
            path = arguments[0]
            if isinstance(path, (str, bytes, os.PathLike)):
                resolved = Path(os.fsdecode(path)).resolve()
                if any(resolved.is_relative_to(old) for old in old_roots):
                    denied.append(str(resolved))
                    raise PermissionError('Creator source unavailable:' + str(resolved))
        sys.addaudithook(guard)
        for module in ('analyze_query_performance9', 'run_query_performance9', 'performance_statistics9', 'analyze_pac_execution8', 'run_pac_execution8', 'run_query_projection7', 'run_performance5', 'query_reader5', 'analyze_performance4', 'run_performance4', 'run_suite', 'benchmark_validity'):
            sys.modules.pop(module, None)
        sys.path.insert(0, str(scripts))
        os.chdir(output)
        analyzer = importlib.import_module('analyze_query_performance9')
        if analyzer.h.REPO.resolve() != code or analyzer.runner.REPO.resolve() != code:
            raise ValueError('Reader bound to another checkout')
        bindings = []
        for cohort, tasks in frozen['tasks_by_cohort'].items():
            for task in tasks:
                relocated = analyzer.relocate_task(task, frozen)
                for key in ('model', 'evidence'):
                    path = Path(relocated[key]).resolve()
                    if not path.is_relative_to(code) or sha(path) != task[key + '_sha256']:
                        raise ValueError('Relocated input binding:' + cohort + ':' + task['name'])
                    bindings.append(dict(cohort=cohort, task=task['name'], field=key, path=str(path.relative_to(code)), sha256=task[key + '_sha256']))
        _, rows, result = analyzer.analyze(run)
        require_source_objects(result)
        analyzer.write_report(output, result)
        comparison = {name: dict(expected_sha256=sha(expected / name), replayed_sha256=sha(output / name), identical=(expected / name).read_bytes() == (output / name).read_bytes()) for name in names}
        unchanged = all(sha(path) == digest for path, digest in protected.items())
        receipt.update(code_checkout=str(code), run_dir=str(run), output_dir=str(output), freeze_sha256=sha(run / 'FREEZE.json'), jobs_sha256=sha(run / 'JOBS.json'),
                       input_bindings=bindings, relocated_input_files=len(bindings), creator_roots_unavailable_for_reads=list(map(str, old_roots)), blocked_creator_reads=denied,
                       report_comparison=comparison, protected_evidence_unchanged=unchanged, recorded_cells=len(rows), validity=result['validity'], release=result['release'],
                       replay_ok=bool(unchanged and not denied and all(c['identical'] for c in comparison.values())))
        status = 0 if result['validity'] == 'PASS' and result['release']['decision'] == 'PASS' else 1
        if not receipt['replay_ok']:
            status = 2
    except Exception as error:
        receipt['error'] = repr(error)
        status = 2
    (output / 'REPLAY_RECEIPT.json').write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
    print(json.dumps({key: receipt.get(key) for key in ('replay_ok', 'recorded_cells', 'validity', 'release', 'error')}))
    return status


if __name__ == '__main__':
    raise SystemExit(main())
