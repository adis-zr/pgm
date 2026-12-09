"""FM41 exact truth from raw UAI bytes. Run only inside an owned job."""

import ctypes
import json
import os
from hashlib import sha256
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _parse(raw):
    """Partition factors once. Each cross table is indexed by L state, then R."""
    tokens = iter(raw.split())

    def number():
        token = next(tokens, b'')
        _require(token.isdigit(), 'missing or noninteger token')
        return int(token)

    _require(next(tokens, None) == b'MARKOV', 'model type')
    n = number()
    _require(2 <= n <= 48 and n % 2 == 0, 'two equal sides required')
    m = n // 2
    _require(all(number() == 2 for _ in range(n)), 'nonbinary variable')
    nf = number()
    _require(n <= nf <= n + m * m + 1, 'factor count')
    scopes, seen = [], set()
    for _ in range(nf):
        size = number()
        _require(size in (1, 2), 'factor arity')
        scope = tuple(number() for _ in range(size))
        key = frozenset(scope)
        _require(len(key) == size and max(key) < n and key not in seen,
                 'invalid or duplicate scope')
        seen.add(key)
        scopes.append(scope)
    unary = [None] * n
    inside = []
    incident = [[] for _ in range(m)]
    for scope in scopes:
        length = number()
        _require(length == 1 << len(scope), 'table shape')
        table = tuple(number() for _ in range(length))
        _require(min(table) > 0, 'nonpositive factor')
        if len(scope) == 1:
            unary[scope[0]] = table
            continue
        a, b = scope
        if a < m and b < m:
            inside.append((a, b, table))
            continue
        _require(a < m or b < m, 'R-R factor prevents independent summation')
        if a >= m:
            # UAI varies the final axis fastest, even for a reversed pair.
            a, b = b, a
            table = (table[0], table[2], table[1], table[3])
        incident[b - m].append((a, (table[:2], table[2:])))
    _require(next(tokens, None) is None and None not in unary and len(inside) <= 1,
             'trailing tokens, missing unary or extra left edges')
    return m, unary, inside, incident


def _condition(raw):
    """Compress repeated row pairs. Each bin stores exact integer right weights."""
    m, unary, inside, incident = _parse(raw)
    data = [m]
    for row in unary[:m]:
        data.extend(row)
    a, b, table = inside[0] if inside else (0, 0, (1, 1, 1, 1))
    data.extend([a, b, *table])
    cells, updates = 0, 0
    for j, edges in enumerate(incident):
        groups = {}
        for i, rows in edges:
            ordered = tuple(sorted(rows))
            groups.setdefault(ordered, []).append((i, rows != ordered))
        bins = [unary[m + j]]
        initial = 0
        moves = []
        for (lo, hi), group in groups.items():
            d, stride = len(group), len(bins)
            _require(cells + stride * (d + 1) <= 65536, 'table bound')
            for i, reverse in group:
                if reverse:
                    initial += stride
                moves.extend([i, -stride if reverse else stride])
                updates += 1 << (m - i - 1)
            bins = [(u * lo[0]**(d-c) * hi[0]**c,
                     v * lo[1]**(d-c) * hi[1]**c)
                    for c in range(d+1) for u, v in bins]
        cells += len(bins)
        _require(cells <= 65536, 'total table bound')
        data.append(len(bins))
        for u, v in bins:
            data.extend([u, v])
        data.extend([initial, len(edges), *moves])

    lib = Path(os.environ['FM41_TRUTH_SO'])
    _require(lib.is_absolute(), 'absolute reference library path required')
    exact = ctypes.CDLL(str(lib)).exact41
    exact.argtypes = [ctypes.c_char_p, ctypes.POINTER(ctypes.c_char), ctypes.c_size_t]
    exact.restype = ctypes.c_int
    output = ctypes.create_string_buffer(1024 * 1024)
    status = exact(' '.join(map(str, data)).encode('ascii'), output, len(output))
    _require(status == 0, 'native exact reference failed')
    z, *values, exclusions, changes = map(int, output.value.split())
    _require(len(values) == 4*m and changes == updates and 1 <= exclusions <= cells,
             'reference output or work mismatch')
    nums = [values[i:i+2] for i in range(0, 4*m, 2)]
    _require(z > 0 and all(min(pair) > 0 and sum(pair) == z for pair in nums),
             'invalid partition or coordinate totals')
    return z, nums, {
        'left_assignments': 1 << m,
        'within_left_edges': len(inside),
        'cross_edges': sum(map(len, incident)),
        'exact_exclusions': exclusions,
        'right_bins': cells,
        'right_products': m * (1 << m),
        'right_bin_additions': m * (1 << m),
        'left_one_additions': m * (1 << (m-1)),
        'gray_key_updates': changes,
    }


def _enumerate(raw):
    """Separate token reader, raw scopes, full joint, no partition assumption."""
    kind, payload = raw.split(maxsplit=1)
    data = list(map(int, payload.split()))
    n = data[0]
    _require(kind == b'MARKOV' and 1 <= n <= 16, 'enumeration size')
    cards = data[1:n + 1]
    count = data[n + 1]
    cursor = n + 2
    scopes = []
    for _ in range(count):
        k = data[cursor]
        scopes.append(data[cursor + 1:cursor + 1 + k])
        cursor += 1 + k
    factors = []
    for scope in scopes:
        size = data[cursor]
        factors.append((scope, data[cursor + 1:cursor + 1 + size]))
        cursor += 1 + size
    _require(cursor == len(data), 'enumeration token count')
    nums = [[0] * c for c in cards]
    z = 0
    for states in product(*map(range, cards)):
        weight = 1
        for scope, table in factors:
            offset = 0
            for axis in scope:
                offset = offset * cards[axis] + states[axis]
            weight *= table[offset]
        z += weight
        for axis, state in enumerate(states):
            nums[axis][state] += weight
    return {'Z': z, 'nums': nums, 'joint_assignments': 1 << n}


def solve(path, crosscheck=False):
    """The serial owner controls wall time and memory. This function launches no jobs."""
    start = monotonic()
    raw = Path(path).read_bytes()
    evidence = Path(str(path) + '.evid').read_bytes()
    _require(evidence.split() == [b'0'], 'FM41 expects empty evidence')
    z, nums, work = _condition(raw)
    midpoint = monotonic()
    result = dict(sha256=sha256(raw).hexdigest(), evidence_sha256=sha256(evidence).hexdigest(),
                  Z=z, Z_bits=z.bit_length(), nums=nums, crosscheck=bool(crosscheck),
                  work=work, read_and_condition_s=midpoint - start)
    if crosscheck:
        brute = _enumerate(raw)
        _require((brute['Z'], brute['nums']) == (z, nums), 'contradictory references')
        result.update(enumeration=brute, enumeration_s=monotonic() - midpoint)
    return result


def selftest(archive_model, archive_reference):
    """Tiny non-panel fixtures. The first has hand-derived asymmetric marginals."""
    reversed_pair = b"""MARKOV
2
2 2
3
1 0
1 1
2 1 0
2
1 2
2
3 1
4
1 2 3 4
"""
    triangle = b"""MARKOV
4
2 2 2 2
8
1 3
2 0 2
1 1
2 2 1
1 0
2 1 0
1 2
2 3 1
2
1 3
4
2 1 3 4
2
1 1
4
1 2 3 1
2
3 2
4
4 3 2 1
2
2 1
4
1 3 2 1
"""
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / 'tiny.uai'
        ev = Path(str(path) + '.evid')
        ev.write_bytes(b'0\n')
        path.write_bytes(reversed_pair)
        pair = solve(path, crosscheck=True)
        _require((pair['Z'], pair['nums']) == (26, [[6, 20], [15, 11]]), 'axis reversal')
        path.write_bytes(triangle)
        odd = solve(path, crosscheck=True)
        _require(odd['work']['within_left_edges'] == 1, 'lost triangle')
        for bad, obs in [(triangle.replace(b'2 1 0\n', b'2 2 3\n'), b'0\n'),
                         (triangle + b' 7', b'0\n'), (triangle, b'1 0 1\n'),
                         (reversed_pair.replace(b'1 2 3 4', b'1 0 3 4'), b'0\n')]:
            ev.write_bytes(obs)
            path.write_bytes(bad)
            try:
                solve(path)
            except ValueError:
                continue
            raise AssertionError('malformed reference input accepted')
    # Exercise the parser ceiling without evaluating another numerical model.
    def isolated(n):
        tokens = ['MARKOV', n, *([2]*n), n]
        for v in range(n):
            tokens.extend([1,v])
        return ' '.join(map(str,tokens + [2,1,1]*n)).encode('ascii')

    _require(_parse(isolated(48))[0] == 24, '48-variable parser boundary')
    try:
        _parse(isolated(50))
    except ValueError:
        pass
    else:
        raise AssertionError('oversized reference input accepted')
    observed = solve(archive_model)
    bound = Path(archive_reference).read_bytes()
    prior = json.loads(bound)
    for name in ('sha256', 'evidence_sha256', 'Z', 'nums'):
        _require(observed[name] == prior[name], 'archived disagreement: ' + name)
    return dict(asymmetric=pair, odd=odd, rejected_inputs=5, parser_max_n=48,
                archived=observed, archived_reference_sha256=sha256(bound).hexdigest(),
                matched_coordinates=2 * len(observed['nums']))
