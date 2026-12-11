"""Separate installed entry-point diagnostic. Never counted as a panel success."""
import json
from pathlib import Path
import sys
from dense import supervise, success, record, require, sha, read, HERE


if __name__ == '__main__':
    root = Path(sys.argv[1]).resolve()
    cfg = read(root/'dense/freeze.json')
    python = Path(cfg['installs']['candidate']['executable'])
    cli = python.with_name("pgm")
    out = root/'cli'
    out.mkdir()
    model = root/'dense/inputs/LC1s75.uai'
    query = root/'dense/inputs/site.json'
    expected = read(root/'dense/manifest.json')['files']
    for p in (query, model, Path(str(model)+'.evid')):
        require(sha(p) == expected[p.name], 'CLI input changed')
    cpu = cfg['cpus'].get('candidate')
    command = [cli, '--input', model, '--output', out/'answer.json',
               '--budget', '19.5', '--memory-mib', '3072', '--epsilon', '1/200', '--delta', '1/1000000']
    for a in range(4):
        command += ['--query', f'57:{a}']
    run = supervise(command, out, cpu, 'cli', 20)
    record(out/'run.json', run)
    require(success(run, 19.5), 'CLI cold limit')
    audit = supervise([python, '-I', '-B', HERE/'dense_audit.py', model, query, out/'answer.json'],
                      out, cpu, 'verify', 180)
    record(out/'audit.json', audit)
    require(success(audit, 180) and read(out/'verify.out')['status'] == 'VERIFIED', 'CLI verification')
    print(json.dumps(dict(verified=True, wall_s=run['wall_s'], check_s=audit['wall_s'])))
