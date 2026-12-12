"""Size-parametric research copy of the frozen clique generator, independent of the installed solver.

The ladder and encoding reproduce field_lab/controls/generate.py from
PGM_Certified_Field_Distributions.tar.xz (SHA-256 of that generator
921616b85d6bad95dfb55f2355f04f7f00e20600874964658af462e4176e47a8).
The first disorder key is from research/fm45/ladder45.py. The next two
are *exposed* draws from field_lab/SEED.json. No study labels reach the
inference policy. Verify all six byte identities on every platform.
"""
from fractions import Fraction
import hashlib
from itertools import combinations, product
import math
import random

EXPOSED = {
    'LC1s75': '5f6f2b5033a22a9a8b29f2c889dcbcfd33e1cc953a584cbbbe1b96d8503783aa',
    'LC1s80': '6df5969852cc614e61e29eb228d6e6d48342982a1a9fed35cb2bd8ff7c7eb292',
    'F1s75': 'cca1c5d71a9c3689a451716e12f899d4b322ae49fe8d992353c66c37bc3f5132',
    'F1s80': '1410b8353142dcfa13f4c0098b3c723c69561bd7e846a46a69ea172e95e2ef72',
    'F2s75': '95e90625ccb43e6236ae3547ec96a08f03f47218430ee297695f8d3dc11a7103',
    'F2s80': 'f3a64896a532cb9f46dbbfb0aefa39dd9a686d59b2f6ad0bd8d386a094431a75',
}
SALT = '78460cc4311e93499f0f2d2079222ee5'
REQUESTS = {
    'site': b'{"kind":"marginal","sites":[57],"epsilon":"1/200","delta":"1/1000000"}\n',
    'all': b'{"kind":"marginal","sites":"all","epsilon":"1/200","delta":"1/1000000"}\n',
}


def ladder(key, strength, n=64):
    q, grid = range(4), 2**24
    r = random.Random(int.from_bytes(hashlib.sha256(key.encode()).digest(), 'big'))

    def entry(x):
        return Fraction(max(1, math.floor(Fraction(x)*grid + Fraction(1, 2))), grid)

    factors = [((i,), [entry(math.exp(r.randint(-4096, 4096)/40960)) for _ in q]) for i in range(n)]
    beta = (strength/100)/math.sqrt(n-1)
    for i, j in combinations(range(n), 2):
        v = [[r.randint(-4096, 4096) for _ in q] for _ in q]
        rows, cols = list(map(sum, v)), list(map(sum, zip(*v)))
        table = [entry(math.exp(beta*((16*v[a][b] - 4*rows[a] - 4*cols[b] + sum(rows))/65536)))
                 for a, b in product(q, repeat=2)]
        factors.append(((i, j), table))
    lines = ['MARKOV', str(n), ' '.join(['4']*n), str(len(factors))]
    lines.extend(f'{len(v)} ' + ' '.join(map(str, v)) for v, _ in factors)
    for _, t in factors:
        lines.extend([str(len(t)), ' '.join(map(str, t))])
    return ('\n'.join(lines) + '\n').encode()


def inputs(salt=None):
    """Use the archive's exact matched-pair salt derivation for fresh draws."""
    files = {k + '.json': v for k, v in REQUESTS.items()} if salt is None else {}
    keys = {'LC1': 'FM45-LADDER-R2-20261210/LC1/'} if salt is None else {}
    for b in (1, 2):
        key = f'PGM-SITE57-FIELDS-FRESH-1/{salt or SALT}/clique/{b}/'
        keys[('F' if salt is None else 'N') + str(b)] = key
    for stem, key in keys.items():
        for strength in (75, 80):
            name = stem + 's' + str(strength)
            raw = ladder(key, strength)
            if salt is None and hashlib.sha256(raw).hexdigest() != EXPOSED[name]:
                raise ValueError('exposed input identity changed: ' + name)
            files[name + '.uai'] = raw
            files[name + '.uai.evid'] = b'0 \n'
    return files
