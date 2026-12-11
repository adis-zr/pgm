"""Reproduce eight recorded FM45 paths at their supplied observation steps.

    python research/fm45/path45.py ../e45 > ../pathcheck45.json

Use the recorded group order and seed. Rebuild the native tables from UAI,
then advance the same kernel without planning, fitting, rescoring or timing
qualification. A match checks reproducibility of the frozen observations.
It cannot establish independent marginal truth, randomness or PAC coverage.
"""
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'fm44'))
for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '1'

from geometry import read, require
from reduce45 import reduce
from stream45 import Native, params, tables


IDS = ('QC64s75-A-0-fm45', 'H64-A-0-fm45', 'H64-F-0-fm45', 'A64-A-0-fm45',
       'T120x12-A-0-fm45', 'T120x12-A-1-fm45', 'T120x12-F-0-fm45', 'W48-A-0-fm45')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def advance(chain, steps, record):
    # Different chunk sizes exercise continuity across calls to Native.run.
    block = 65536 if record else 32768
    require(type(steps) is int and steps > 0, 'invalid step count')
    for start in range(0, steps, block):
        chain.run(min(block, steps-start), record)


def reproduce(root, job):
    idx = job['id']
    raw = root/'raw'/(idx+'.json')
    receipt = json.loads((root/'logs'/(idx+'.json')).read_bytes())
    require(all(receipt[k] == x for k, x in job.items()) and
            receipt['raw_sha256'] == digest(raw), idx+' receipt')
    d = json.loads(raw.read_bytes())
    req = d['request']
    require(job['arm'] == 'fm45' and receipt['complete'] and d['complete']
            and d['route'] == 'pac' and not req['no_elim'], idx+' route')
    require(all(req[k] == job[k] for k in ('seed', 'delta', 'epsilon'))
            and req['model'] == job['path'] and req['budget'] == job['inner'], idx+' request')
    path = root/'inputs'/Path(job['path']).name
    cards, free, factors, binding = read(path)
    require(all(binding[k] == job[k] == d['binding'][k] for k in
                ('model_sha256', 'evidence_sha256')), idx+' input hashes')
    variables = free if req['variables'] == 'all' else list(map(int, req['variables'].split(',')))
    require(variables == job['variables'] == d['variables']
            and sum(cards[i] for i in variables) == job['K'] == d['K'], idx+' query')
    query = set(variables)
    retained, reduced, decoders, trace = reduce(cards, free, factors, query)
    selected = d['plans'][d['selected']]
    groups = selected['groups']
    require(trace == d['elimination'] and groups == d['groups'] and
            sorted(i for g in groups for i in g) == retained, idx+' selected reduction')
    arrays, labels, B, extra, checksum = tables(cards, groups, reduced, query, decoders)
    require([list(row) for row in labels] == d['labels'] and len(labels) == job['K']
            and checksum == d['decoder_hash'] and B == d['B'], idx+' observation tables')
    burn = params(Fraction(d['proof']['m']), len(groups), len(labels), B,
                  Fraction(job['delta']), d['shifts'])[2]
    require(burn == d['burn'] == selected['burn_steps'], idx+' burn')
    active = {r for r, i, a in labels}
    chain = Native(arrays, job['seed'], extra)
    try:
        advance(chain, burn, False)
        total = 0
        for checkpoint in d['history']:
            advance(chain, checkpoint['steps']-total, True)
            total = checkpoint['steps']
            counts, sums = chain.get()
            require(min(counts[r] for r in active) == checkpoint['M'], idx+' local clock')
        require(total == d['steps'] and d['history'][-1]['complete'], idx+' terminal step')
    finally:
        chain.close()
    require(counts == d['counts'] and len(counts) == len(groups), idx+' snapshot counts')
    require(sums == d['sums'] and len(sums) == len(labels)
            and all(len(row) == 13 for row in sums), idx+' snapshot sums')
    payload = json.dumps([counts, sums], separators=(',', ':')).encode()
    return dict(id=idx, status='PASS', seed=job['seed'], method=selected['method'],
                raw_sha256=receipt['raw_sha256'], snapshot_sha256=sha256(payload).hexdigest(),
                burn=burn, steps=total, checkpoints=len(d['history']), decoders=len(decoders),
                matched_counts=len(counts), matched_sums=13*len(labels), K=len(labels))


def check_paths(root):
    schedule = root/'schedule.json'
    checksum = digest(schedule)
    require(checksum == (root/'schedule.sha').read_text().split()[-1], 'schedule hash')
    jobs = [job for job in json.loads(schedule.read_bytes()) if job['id'] in IDS]
    require(sorted(job['id'] for job in jobs) == sorted(IDS), 'selected schedule')
    lookup = {job['id']: job for job in jobs}
    kernel = digest(HERE/'kernel45.so')
    original = next(row.split()[0] for row in (root/'native.sha256').read_text().splitlines()
                    if row.endswith('/fm45/kernel45.so'))
    with ProcessPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(reproduce, [root]*len(IDS), [lookup[idx] for idx in IDS]))
    totals = {k: sum(r[k] for r in results)
              for k in ('burn', 'steps', 'checkpoints', 'K', 'matched_counts', 'matched_sums')}
    return dict(status='PASS', scope='Seeded replay with the same sampler at supplied steps. '
                'No independent truth, coverage, timing or qualification check.',
                schedule_sha256=checksum, kernel_sha256=kernel, original_kernel_sha256=original,
                same_binary=kernel == original, totals=totals, paths=results)


if __name__ == '__main__':
    print(json.dumps(check_paths(Path(sys.argv[1])), indent=2))
