"""Frozen public-recovery fixtures and an independent exact rational oracle.

Only standard-library code is used.  The oracle reparses the serialized UAI and
checks every factor identity before applying core exchangeability or chain DP.
No pgm parser, constructor, elimination kernel, or inference result is trusted.
"""
from __future__ import annotations

from fractions import Fraction
from itertools import combinations, product
from math import comb, prod
from pathlib import Path


SCHEMA = 'PGM_QUERY_RECOVERY14_ORACLE_1'
CORE_SIZE = 28
CHAIN_LENGTHS = (16, 128)
DEMANDS = ('all_interior', 'last_interior', 'separator_only')
CORE_PAIR = (10000, 10001, 10001, 10000)
TERNARY = (10000, 10001, 10003, 10007, 10011, 10013, 10017, 10019)
CHAIN_PAIR = (1, 2, 3, 5)
CHAIN_UNARY = (2, 3)
_SOURCE_BYTE_CAP = 1 << 20


def _length(chain_length: int) -> int:
    if type(chain_length) is not int or chain_length not in CHAIN_LENGTHS:
        raise ValueError('chain length must be one of the frozen values 16 or 128')
    return chain_length


def query_coordinates(chain_length: int, demand: str) -> list[list[int]]:
    """Original-coordinate full-state requests, in public CLI argument order."""
    length = _length(chain_length)
    if demand == 'all_interior':
        variables = range(CORE_SIZE, CORE_SIZE + length)
    elif demand == 'last_interior':
        variables = (CORE_SIZE + length - 1,)
    elif demand == 'separator_only':
        variables = (0,)
    else:
        raise ValueError('unknown frozen recovery demand')
    return [[v, a] for v in variables for a in range(2)]


def write_model(path: Path, chain_length: int) -> None:
    """Create the deterministic integer UAI and empty evidence file exclusively."""
    length = _length(chain_length)
    path = Path(path)
    evidence_path = Path(str(path) + '.evid')
    factors = [(pair, CORE_PAIR) for pair in combinations(range(CORE_SIZE), 2)]
    factors.append(((0, 1, 2), TERNARY))
    factors.append(((CORE_SIZE,), CHAIN_UNARY))
    factors.extend(((v, v + 1), CHAIN_PAIR)
                   for v in range(CORE_SIZE, CORE_SIZE + length - 1))
    factors.append(((CORE_SIZE + length - 1, 0), CHAIN_PAIR))
    lines = ['MARKOV', str(CORE_SIZE + length),
             ' '.join(['2'] * (CORE_SIZE + length)), str(len(factors))]
    lines.extend(str(len(scope)) + ' ' + ' '.join(map(str, scope))
                 for scope, _ in factors)
    for _, values in factors:
        lines.extend((str(len(values)), ' '.join(map(str, values))))
    text = '\n'.join(lines) + '\n'
    source_created = evidence_created = False
    try:
        with path.open('x', encoding='ascii', newline='\n') as source:
            source_created = True
            with evidence_path.open('x', encoding='ascii', newline='\n') as evidence:
                evidence_created = True
                source.write(text)
                evidence.write('0\n')
    except BaseException:
        # Delete only files this call created; never overwrite a prior input.
        if evidence_created:
            evidence_path.unlink(missing_ok=True)
        if source_created:
            path.unlink(missing_ok=True)
        raise


def _text(path: Path, byte_cap: int) -> str:
    with path.open('rb') as stream:
        data = stream.read(byte_cap + 1)
    if len(data) > byte_cap:
        raise ValueError('oracle input exceeds the frozen source-size bound')
    try:
        return data.decode('ascii')
    except UnicodeDecodeError as error:
        raise ValueError('oracle input is not ASCII UAI') from error


def _required_token(tokens):
    # Convert exhaustion before a generator expression can wrap StopIteration
    # in RuntimeError (PEP 479). Truncated scopes and tables are typed refusals.
    try:
        return next(tokens)
    except StopIteration as error:
        raise ValueError('truncated UAI or evidence input') from error


def _read_model(path: Path) -> dict:
    """Independent bounded UAI parse; values retain their exact rational meaning."""
    tokens = iter(_text(path, _SOURCE_BYTE_CAP).split())
    try:
        if next(tokens) != 'MARKOV':
            raise ValueError('the frozen source must have a MARKOV header')
        n = int(next(tokens))
        if n not in tuple(CORE_SIZE + length for length in CHAIN_LENGTHS):
            raise ValueError('the frozen variable inventory differs')
        cards = [int(next(tokens)) for _ in range(n)]
        if cards != [2] * n:
            raise ValueError('the frozen domains must all be binary')
        factor_count = int(next(tokens))
        expected = comb(CORE_SIZE, 2) + (n - CORE_SIZE) + 2
        if factor_count != expected:
            raise ValueError('the frozen factor count differs')
        scopes = []
        for _ in range(factor_count):
            arity = int(next(tokens))
            if arity not in (1, 2, 3):
                raise ValueError('the frozen factor arity differs')
            scope = tuple(int(_required_token(tokens)) for _ in range(arity))
            if len(set(scope)) != arity or any(v < 0 or v >= n for v in scope):
                raise ValueError('invalid factor scope')
            scopes.append(scope)
        factors = []
        for scope in scopes:
            count = int(next(tokens))
            if count != prod(cards[v] for v in scope):
                raise ValueError('factor table size differs from its scope')
            values = tuple(Fraction(_required_token(tokens)) for _ in range(count))
            if any(value <= 0 for value in values):
                raise ValueError('the frozen source must be strictly positive')
            factors.append((scope, values))
        if next(tokens, None) is not None:
            raise ValueError('trailing source tokens')
        evidence = iter(_text(Path(str(path) + '.evid'), 1024).split())
        if int(next(evidence)) != 0 or next(evidence, None) is not None:
            raise ValueError('the frozen source requires empty evidence')
    except StopIteration as error:
        raise ValueError('truncated UAI or evidence input') from error
    except ZeroDivisionError as error:
        raise ValueError('invalid rational source token') from error
    return dict(cards=cards, factors=factors, evidence={})


def _ordered_values(factor, order: tuple[int, ...]) -> tuple[Fraction, ...]:
    """Read an actual table in a named original-variable order, respecting axes."""
    scope, values = factor
    if set(scope) != set(order) or len(scope) != len(order):
        raise ValueError('factor does not have the required original-variable scope')
    result = []
    for states in product((0, 1), repeat=len(order)):
        assignment = dict(zip(order, states))
        index = 0
        for variable in scope:
            index = index * 2 + assignment[variable]
        result.append(values[index])
    return tuple(result)


def _verify(model: dict) -> dict:
    """Consume every required factor exactly once before any symmetry reduction."""
    length = _length(len(model['cards']) - CORE_SIZE)
    by_scope = {}
    for factor in model['factors']:
        key = frozenset(factor[0])
        if key in by_scope:
            raise ValueError('duplicate source scope violates the frozen identities')
        by_scope[key] = factor

    def require(order, expected):
        factor = by_scope.pop(frozenset(order), None)
        if factor is None:
            raise ValueError(f'missing frozen source factor on {order}')
        actual = _ordered_values(factor, order)
        if actual != tuple(expected):
            raise ValueError(f'frozen source factor identity differs on {order}')
        return tuple(int(value) for value in actual)

    core_pair = None
    for pair in combinations(range(CORE_SIZE), 2):
        actual = require(pair, CORE_PAIR)
        if core_pair is None:
            core_pair = actual
    ternary = require((0, 1, 2), TERNARY)
    unary = require((CORE_SIZE,), CHAIN_UNARY)
    chain_pair = None
    for variable in range(CORE_SIZE, CORE_SIZE + length - 1):
        actual = require((variable, variable + 1), CHAIN_PAIR)
        if chain_pair is None:
            chain_pair = actual
    boundary_pair = require((CORE_SIZE + length - 1, 0), CHAIN_PAIR)
    if by_scope:
        raise ValueError('unconsumed source factors invalidate exchangeability')
    # For a positive binary three-way table, equality of these products is the
    # vanishing log three-way interaction condition for pairwise factorization.
    even = prod(ternary[i] for i in (0, 3, 5, 6))
    odd = prod(ternary[i] for i in (1, 2, 4, 7))
    if even == odd:
        raise ValueError('the declared ternary factor has no genuine three-way interaction')
    return dict(chain_length=length, core_pair=core_pair, ternary=ternary,
                unary=unary, chain_pair=chain_pair, boundary_pair=boundary_pair,
                ternary_even_product=even, ternary_odd_product=odd)


def _chain_mass_and_numerators(verified: dict):
    """Integer forward/backward DP, separately for the two boundary core states."""
    length = verified['chain_length']
    flat = verified['chain_pair']
    transition = (flat[:2], flat[2:])
    edge = verified['boundary_pair']
    boundary = (edge[:2], edge[2:])
    left = [tuple(verified['unary'])]
    for _ in range(1, length):
        left.append(tuple(sum(left[-1][a] * transition[a][b] for a in range(2))
                          for b in range(2)))
    mass, numerators = [], []
    for core_state in range(2):
        right = [None] * length
        right[-1] = tuple(boundary[a][core_state] for a in range(2))
        for i in range(length - 2, -1, -1):
            right[i] = tuple(sum(transition[a][b] * right[i + 1][b]
                                 for b in range(2)) for a in range(2))
        total = sum(left[-1][a] * boundary[a][core_state] for a in range(2))
        rows = [tuple(left[i][a] * right[i][a] for a in range(2))
                for i in range(length)]
        if total <= 0 or any(sum(row) != total for row in rows):
            raise ValueError('independent chain numerator/mass identity failed')
        mass.append(total)
        numerators.append(rows)
    return mass, numerators


def oracle(path: Path) -> dict:
    """All original marginals and Z, from verified serialized factors only."""
    model = _read_model(Path(path))
    verified = _verify(model)
    length = verified['chain_length']
    chain_mass, chain_numerators = _chain_mass_and_numerators(verified)
    diagonal, off_diagonal = verified['core_pair'][:2]
    pair_mass = [diagonal ** (comb(ones, 2) + comb(CORE_SIZE - ones, 2))
                 * off_diagonal ** (ones * (CORE_SIZE - ones))
                 for ones in range(CORE_SIZE + 1)]
    core_mass_by_boundary = [0, 0]
    distinguished = [[0, 0] for _ in range(3)]
    exchangeable = [0, 0]
    normalizer = 0
    classes = 0
    for first in product((0, 1), repeat=3):
        ternary_index = 4 * first[0] + 2 * first[1] + first[2]
        triple = verified['ternary'][ternary_index]
        for ones in range(26):
            local = pair_mass[sum(first) + ones] * triple
            multiplicity = comb(25, ones)
            core_mass_by_boundary[first[0]] += multiplicity * local
            weighted = local * chain_mass[first[0]]
            contribution = multiplicity * weighted
            normalizer += contribution
            for variable, state in enumerate(first):
                distinguished[variable][state] += contribution
            # Count completions with one named variable fixed, avoiding k/25
            # division and retaining exact integer numerator arithmetic.
            if ones < 25:
                exchangeable[0] += comb(24, ones) * weighted
            if ones:
                exchangeable[1] += comb(24, ones - 1) * weighted
            classes += 1
    if classes != 8 * 26 or normalizer <= 0:
        raise ValueError('independent core class/mass identity failed')
    if normalizer != sum(core_mass_by_boundary[c] * chain_mass[c] for c in range(2)):
        raise ValueError('independent core/boundary normalization disagrees')
    numerator_rows = distinguished + [list(exchangeable) for _ in range(25)]
    for i in range(length):
        numerator_rows.append([sum(core_mass_by_boundary[c] * chain_numerators[c][i][a]
                                   for c in range(2)) for a in range(2)])
    if (len(numerator_rows) != len(model['cards'])
            or any(sum(row) != normalizer or any(value < 0 for value in row)
                   for row in numerator_rows)):
        raise ValueError('independent all-variable numerator normalization failed')
    rows = {f'{v}:{a}': str(Fraction(value, normalizer))
            for v, row in enumerate(numerator_rows) for a, value in enumerate(row)}
    pair_count = comb(CORE_SIZE, 2)
    return dict(schema=SCHEMA, chain_length=length, cards=model['cards'],
                evidence_assignments=[], positive_mass=True,
                normalizer=str(normalizer), rows=rows,
                source_properties=dict(
                    model_type='MARKOV', variables=len(model['cards']),
                    source_factor_count=len(model['factors']),
                    source_arity_counts={'1': 1, '2': pair_count + length, '3': 1},
                    source_zero_entries=0, strictly_positive=True,
                    core_variables=CORE_SIZE, core_pair_factors=pair_count,
                    chain_pair_factors=length,
                    core_pair_determinant=str(diagonal * diagonal - off_diagonal * off_diagonal),
                    chain_pair_determinant=str(verified['chain_pair'][0] * verified['chain_pair'][3]
                                              - verified['chain_pair'][1] * verified['chain_pair'][2]),
                    ternary_nonpairwise=True,
                    ternary_even_product=str(verified['ternary_even_product']),
                    ternary_odd_product=str(verified['ternary_odd_product']),
                    source_scope_axis_validation='exact original-variable assignment indexing'),
                verified_reduction=dict(
                    name='distinguished-three-plus-exchangeable-count-and-chain-dp',
                    passed=True, exact=True, source_identities_verified=True,
                    distinguished_core_variables=[0, 1, 2],
                    exchangeable_core_variables=list(range(3, CORE_SIZE)),
                    enumerated_core_classes=classes, enumerated_full_assignments=0,
                    chain_conditional_mass=list(map(str, chain_mass)),
                    chain_normalization_checks=2 * length,
                    global_normalization_checks=len(numerator_rows) + 1))
