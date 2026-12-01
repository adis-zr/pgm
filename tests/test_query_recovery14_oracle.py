"""Source-identity and independent transfer-matrix controls for the recovery oracle."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path

import pytest

from benchmarks.external import query_recovery14_oracle as oracle


def _source(path):
    """Read the generated integer fixture for mutation, without oracle helpers."""
    tokens = iter(path.read_text().split())
    header, n = next(tokens), int(next(tokens))
    cards = [int(next(tokens)) for _ in range(n)]
    count = int(next(tokens))
    scopes = [tuple(int(next(tokens)) for _ in range(int(next(tokens))))
              for _ in range(count)]
    factors = [(scope, tuple(next(tokens) for _ in range(int(next(tokens)))))
               for scope in scopes]
    assert next(tokens, None) is None
    return header, cards, factors


def _write(path, header, cards, factors):
    lines = [header, str(len(cards)), ' '.join(map(str, cards)), str(len(factors))]
    lines.extend(str(len(scope)) + ' ' + ' '.join(map(str, scope))
                 for scope, _ in factors)
    for _, values in factors:
        lines.extend((str(len(values)), ' '.join(map(str, values))))
    path.write_text('\n'.join(lines) + '\n', encoding='ascii')


def _evidence(path):
    return Path(str(path) + '.evid')


def _matrix_multiply(a, b):
    # Deliberately scalar 2x2 multiplication, not chain forward/backward DP.
    return ((a[0][0]*b[0][0] + a[0][1]*b[1][0],
             a[0][0]*b[0][1] + a[0][1]*b[1][1]),
            (a[1][0]*b[0][0] + a[1][1]*b[1][0],
             a[1][0]*b[0][1] + a[1][1]*b[1][1]))


def _matrix_power(matrix, exponent):
    result = ((1, 0), (0, 1))
    while exponent:
        if exponent & 1:
            result = _matrix_multiply(result, matrix)
        matrix = _matrix_multiply(matrix, matrix)
        exponent //= 2
    return result


def _unary_boundary(matrix, core_state):
    return 2*matrix[0][core_state] + 3*matrix[1][core_state]


@pytest.mark.parametrize('length', [16, 128])
def test_deterministic_exclusive_source_and_oracle_input_immutability(tmp_path, length):
    first, second = tmp_path/'first.uai', tmp_path/'second.uai'
    oracle.write_model(first, length)
    oracle.write_model(second, length)
    original = first.read_bytes(), _evidence(first).read_bytes()
    assert original == (second.read_bytes(), _evidence(second).read_bytes())
    assert original[1] == b'0\n' and original[0].endswith(b'\n')
    header, cards, factors = _source(first)
    assert header == 'MARKOV' and cards == [2]*(28+length)
    assert len(factors) == 378+length+2
    assert factors[0] == ((0, 1), ('10000', '10001', '10001', '10000'))
    assert factors[-1] == ((27+length, 0), ('1', '2', '3', '5'))
    oracle.oracle(first)
    assert original == (first.read_bytes(), _evidence(first).read_bytes())
    with pytest.raises(FileExistsError):
        oracle.write_model(first, length)
    assert original == (first.read_bytes(), _evidence(first).read_bytes())


def test_existing_evidence_is_not_replaced_and_new_source_is_rolled_back(tmp_path):
    path = tmp_path/'model.uai'
    _evidence(path).write_bytes(b'existing evidence\n')
    with pytest.raises(FileExistsError):
        oracle.write_model(path, 16)
    assert not path.exists()
    assert _evidence(path).read_bytes() == b'existing evidence\n'


@pytest.mark.parametrize('mutation', [
    'core_pair', 'ternary', 'chain_pair', 'boundary_pair', 'unary',
    'wrong_chain_axis', 'duplicate_scope', 'missing_factor', 'zero',
    'domain', 'evidence', 'trailing_source', 'truncated_source', 'truncated_scope',
])
def test_source_identity_faults_are_rejected_before_any_chain_dp(tmp_path, monkeypatch, mutation):
    path = tmp_path/'bad.uai'
    oracle.write_model(path, 16)
    header, cards, factors = _source(path)
    if mutation in ('core_pair', 'ternary', 'chain_pair', 'boundary_pair', 'unary', 'zero'):
        scope = {'core_pair': (0, 1), 'ternary': (0, 1, 2),
                 'chain_pair': (28, 29), 'boundary_pair': (43, 0),
                 'unary': (28,), 'zero': (28, 29)}[mutation]
        index = next(i for i, factor in enumerate(factors) if factor[0] == scope)
        values = list(factors[index][1])
        values[0] = '0' if mutation == 'zero' else str(int(values[0])+1)
        factors[index] = scope, tuple(values)
    elif mutation == 'wrong_chain_axis':
        index = next(i for i, factor in enumerate(factors) if factor[0] == (28, 29))
        factors[index] = (29, 28), factors[index][1]  # no required table transpose
    elif mutation == 'duplicate_scope':
        factors[1] = factors[0]
    elif mutation == 'missing_factor':
        factors.pop()
    elif mutation == 'domain':
        cards[28] = 3
    _write(path, header, cards, factors)
    if mutation == 'evidence':
        _evidence(path).write_text('1 0 1\n')
    elif mutation == 'trailing_source':
        path.write_text(path.read_text() + '7\n')
    elif mutation == 'truncated_source':
        path.write_text(' '.join(path.read_text().split()[:-1]))
    elif mutation == 'truncated_scope':
        path.write_text(' '.join(path.read_text().split()[:len(cards)+4]))
    monkeypatch.setattr(oracle, '_chain_mass_and_numerators',
                        lambda *args: pytest.fail('unverified source reached chain DP'))
    with pytest.raises(ValueError):
        oracle.oracle(path)


def _reverse_axes(scope, values):
    """Transpose small source tables by assignments, independently of the reader."""
    reordered = tuple(reversed(scope))
    entries = dict(zip(product((0, 1), repeat=len(scope)), values))
    transposed = []
    for states in product((0, 1), repeat=len(scope)):
        assignment = dict(zip(reordered, states))
        transposed.append(entries[tuple(assignment[v] for v in scope)])
    return reordered, tuple(transposed)


@pytest.mark.parametrize('length', [16, 128])
def test_semantic_factor_order_and_axis_permutations_preserve_exact_oracle(tmp_path, length):
    path = tmp_path/'model.uai'
    oracle.write_model(path, length)
    expected = oracle.oracle(path)
    header, cards, factors = _source(path)
    original_ternary = next(factor for factor in factors if len(factor[0]) == 3)
    reversed_ternary = _reverse_axes(*original_ternary)
    assert reversed_ternary[1] != original_ternary[1]
    _write(path, header, cards, [_reverse_axes(*factor) for factor in reversed(factors)])
    assert oracle.oracle(path) == expected


@pytest.mark.parametrize('length', [16, 128])
def test_exact_global_rows_and_transfer_matrix_conditional_chain_oracle(tmp_path, length):
    path = tmp_path/'model.uai'
    oracle.write_model(path, length)
    result = oracle.oracle(path)
    assert result['cards'] == [2]*(28+length)
    assert set(result['rows']) == {f'{v}:{a}' for v in range(28+length) for a in (0, 1)}
    normalizer = F(result['normalizer'])
    assert normalizer > 0 and normalizer.denominator == 1
    for variable in range(28+length):
        row = [F(result['rows'][f'{variable}:{state}']) for state in (0, 1)]
        assert sum(row) == 1 and all(0 < value < 1 for value in row)
        assert all((value*normalizer).denominator == 1 for value in row)
    for variable in range(3, 28):
        assert [result['rows'][f'{variable}:{a}'] for a in (0, 1)] == [
            result['rows'][f'3:{a}'] for a in (0, 1)]
    properties = result['source_properties']
    assert properties['source_zero_entries'] == 0 and properties['strictly_positive']
    assert properties['core_pair_determinant'] == '-20001'
    assert properties['chain_pair_determinant'] == '-1'
    assert properties['ternary_even_product'] != properties['ternary_odd_product']
    reduction = result['verified_reduction']
    assert reduction['enumerated_core_classes'] == 208
    assert reduction['enumerated_full_assignments'] == 0

    transition = ((1, 2), (3, 5))
    total_matrix = _matrix_power(transition, length)  # includes the boundary edge
    masses = [_unary_boundary(total_matrix, core_state) for core_state in (0, 1)]
    assert list(map(int, reduction['chain_conditional_mass'])) == masses
    # Exercise the oracle's actual conditional numerators, using projector
    # insertion into matrix powers instead of its forward/backward recurrence.
    verified = oracle._verify(oracle._read_model(path))
    actual_mass, actual_numerators = oracle._chain_mass_and_numerators(verified)
    assert actual_mass == masses
    for interior in range(length):
        for state in (0, 1):
            projector = ((1, 0), (0, 0)) if state == 0 else ((0, 0), (0, 1))
            selected = _matrix_multiply(
                _matrix_multiply(_matrix_power(transition, interior), projector),
                _matrix_power(transition, length-interior))
            for core_state in (0, 1):
                expected = _unary_boundary(selected, core_state)
                assert actual_numerators[core_state][interior][state] == expected
                assert 0 < F(expected, masses[core_state]) < 1


@pytest.mark.parametrize('length', [16, 128])
def test_original_query_coordinate_inventory(length):
    assert oracle.query_coordinates(length, 'all_interior') == [
        [variable, state] for variable in range(28, 28+length) for state in (0, 1)]
    assert oracle.query_coordinates(length, 'last_interior') == [[27+length, 0], [27+length, 1]]
    assert oracle.query_coordinates(length, 'separator_only') == [[0, 0], [0, 1]]


@pytest.mark.parametrize('length', [True, False, 0, 15, 17, 127, 129, 16.0, '16', None])
def test_invalid_length_rejected_without_creating_source(tmp_path, length):
    path = tmp_path/'invalid.uai'
    with pytest.raises(ValueError):
        oracle.write_model(path, length)
    with pytest.raises(ValueError):
        oracle.query_coordinates(length, 'all_interior')
    assert not path.exists() and not _evidence(path).exists()


@pytest.mark.parametrize('demand', ['', 'all', 'last', 'separator', None, True, 1, []])
def test_unknown_demand_is_rejected(demand):
    with pytest.raises(ValueError):
        oracle.query_coordinates(16, demand)
