#!/usr/bin/env python3
"""Replay all three archived views and check the full evidence before/after."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def main():
    root = Path(sys.argv[1]).resolve()
    evidence = root / 'evidence'
    outputs = root / 'replay'
    outputs.mkdir()
    commands = []

    def run(label, args, expected=0):
        with (outputs / (label + '.stdout.log')).open('w') as out, (outputs / (label + '.stderr.log')).open('w') as err:
            result = subprocess.run(args, stdout=out, stderr=err, cwd=outputs)
        commands.append(dict(label=label, command=args, returncode=result.returncode, expected_returncode=expected))
        assert result.returncode == expected, (label, result.returncode, expected)

    verify = str(Path(__file__).with_name('verify_evidence.py'))
    run('manifest_before', [sys.executable, verify, str(evidence), '--output', str(outputs / 'MANIFEST_BEFORE.json')])
    for name, code, expected in [('primary', 'code-primary1', 1), ('primary2', 'code-primary2', 0)]:
        run(name, [sys.executable, str(root / code / 'benchmarks/external/replay_performance4.py'),
                   '--code-checkout', str(root / code), '--run-dir', str(evidence / name),
                   '--expected-dir', str(evidence / name), '--output-dir', str(outputs / name)], expected)
        receipt = json.loads((outputs / name / 'REPLAY_RECEIPT.json').read_text())
        assert receipt['replay_ok'], receipt

    # The amended view intentionally has a different analyzer from primary1.
    # Deny all creator-source reads even though that direct CLI has no hook.
    hook = '''import json, os, runpy, sys
from pathlib import Path
script, run, output = sys.argv[1:]
roots = [Path(x['path']).resolve() for x in json.loads((Path(run)/'FREEZE.json').read_text())['roots'].values()]
def deny(event, args):
    if event == 'open' and args and isinstance(args[0], (str, bytes, os.PathLike)):
        path = Path(os.fsdecode(args[0])).resolve()
        if any(path.is_relative_to(r) for r in roots):
            raise PermissionError('Creator root read prohibited: ' + str(path))
sys.addaudithook(deny)
sys.path.insert(0, str(Path(script).parent))
sys.argv = [script, run, '--output-dir', output]
runpy.run_path(script, run_name='__main__')
'''
    run('primary_amended', [sys.executable, '-c', hook,
                           str(root / 'code-primary2/benchmarks/external/analyze_performance4.py'),
                           str(evidence / 'primary'), str(outputs / 'primary_amended')], 1)
    amended = {}
    for name in ('ANALYSIS.json', 'PAIRS.csv', 'REPORT.md'):
        actual = (outputs / 'primary_amended' / name).read_bytes()
        expected = (evidence / 'primary-amended-analysis-1' / name).read_bytes()
        assert actual == expected, name
        amended[name] = hashlib.sha256(actual).hexdigest()
    run('manifest_after', [sys.executable, verify, str(evidence), '--output', str(outputs / 'MANIFEST_AFTER.json')])
    assert (outputs / 'MANIFEST_BEFORE.json').read_bytes() == (outputs / 'MANIFEST_AFTER.json').read_bytes()
    result = dict(all_ok=True, commands=commands, original_replays=['primary', 'primary2'],
                  amended_byte_comparisons=amended, full_evidence_unchanged=True,
                  amended_creator_source_reads_prohibited=True)
    (outputs / 'RESTORE_REPLAY_RESULT.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps(dict(all_ok=True, views_replayed=3, full_evidence_unchanged=True)))


if __name__ == '__main__':
    main()
