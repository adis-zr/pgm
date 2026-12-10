"""Independent CLI smoke for the empirical external comparator on development data."""
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from research.campaigns.hp import dense_gen, hp_gen


def run(model, arm, query='ALL', seconds=4):
    cmd = [sys.executable, HERE/'external.py', model, '--arm', arm, '--query', query,
           '--seconds', str(seconds)]
    return json.loads(subprocess.check_output(cmd, timeout=8))


def check():
    q = ROOT/'benchmarks/external/provenance/qualification'
    arms = ('BP', 'BP_FAST', 'JTREE')
    rows = []
    for name in ('asymmetric_chain', 'asymmetric_evidence', 'isolated_and_fixed', 'positive_scalar'):
        stream = iter((q/(name+'_JTREE.MAR')).read_text().split())
        assert next(stream) == 'MAR'
        truth = [[float(next(stream)) for _ in range(int(next(stream)))]
                 for _ in range(int(next(stream)))]
        for arm in arms:
            r = run(q/(name+'.uai'), arm)
            assert r['status'] == 'POINT' and not r['certified']
            assert set(r['points']) == set(map(str, range(len(truth)))) - r['evidence'].keys()
            err = max(abs(v-truth[int(i)][j]) for i, x in r['points'].items()
                      for j, v in enumerate(x))
            assert err < 1e-8
            rows.append(dict(case=name, arm=arm, archived_JTREE_difference=err))
    with TemporaryDirectory() as d:
        path = Path(d)/'tiny.uai'
        m, _ = dense_gen.build(dense_gen.TAG_DEV, 6, 4, 'clique', 2)
        hp_gen.write(str(path), m)
        mass = [0] * 4
        for x in product(range(4), repeat=6):
            w = Fraction(1)
            for f in m['factors']:
                k = 0
                for v in f['scope']:
                    k = 4*k + x[v]
                w *= f['values'][k]
            mass[x[1]] += w
        truth = [float(p/sum(mass)) for p in mass]
        for arm in arms:
            r = run(path, arm, '1')
            assert r['status'] == 'POINT' and set(r['points']) == {'1'}
            assert r['fraction_tokens'] > 0 and r['rounded_fractions'] == 0
            err = max(abs(a-b) for a, b in zip(r['points']['1'], truth, strict=True))
            if arm == 'JTREE':
                assert err < 1e-8
            rows.append(dict(case='n6_c4_clique_2_dev', arm=arm, enumeration_error=err,
                             model_sha256=r['model_sha256'], binary_sha256=r['binary_sha256']))
        assert run(path, 'BP', '1,1')['status'] == 'ERROR'
        assert run(path, 'BP', '1', 1e-9)['status'] == 'TIMEOUT'
        assert run(q/'hard_zeros.uai', 'BP')['status'] == 'ERROR'
    return dict(tested=rows, refusals_checked=['duplicate variable', 'timeout', 'zero entry'])


if __name__ == '__main__':
    print(json.dumps(check(), indent=2))
