"""Real native admission boundaries and all three host-array reservations.

Compilation and numerical work occur only when root executes this file. Frozen
R13/K are authenticated source blobs. Factorless witnesses have no optional
cursor or representation choice that could obscure the mandatory mask peak.
"""
import ctypes as C
from fractions import Fraction as F
import hashlib
import math
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

from pgm.algorithms.structural import cex_executor as cex
from pgm.algorithms.block import layered_contraction as layered
from pgm.algorithms.quotient import coarse_envelope as coarse
import test_query_adaptive14_cex_identity_seed as seed


ROOT = Path(__file__).resolve().parents[1]
NATIVE = 'src/pgm/algorithms/structural/cex_kernel.cpp'
REFERENCES = {
    'r13': ('f734fed6c83eb62895994a0793c544cf8d7c70c8',
            '10a949a9b33c8494a0dfe4c4a4c044d6a0285fdd67af6380488f7b8fec5a25f8'),
    'k': ('76586a585bacab4c8362fc61971b073deffe2af8',
          'eaceeb8757ccb018ed0e736c1517d95c3e5e68667346ca4869f7c97f7c9175a2'),
}


def frozen(role):
    commit, digest = REFERENCES[role]
    source = subprocess.check_output(['git', '-C', str(ROOT), 'show', commit + ':' + NATIVE])
    assert hashlib.sha256(source).hexdigest() == digest
    return source.decode()


@pytest.fixture(scope='module')
def kernels(tmp_path_factory):
    folder = tmp_path_factory.mktemp('native_storage')
    sources = {role: frozen(role) for role in REFERENCES}
    sources['new'] = (ROOT / NATIVE).read_text()
    result = {role: seed.build_library(folder, source, role) for role, source in sources.items()}
    # Deterministic phase clocks establish a post-mask cutoff, without relying
    # on host timing. These hooks change neither mask allocation nor arithmetic.
    for role in ('k', 'new'):
        result[role + '_hooks'] = seed.build_library(folder,
            seed.instrument(sources[role], legacy=False), role + '_hooks', hooks=True)
    assert b'packed-demand-15' in result['new'].cex_schedule_id()
    return result


def factorless_words(cards, queries):
    n = len(cards)
    return [3, n, *cards, n, *range(n), 0, len(queries), *queries]


def output_equal(left, right):
    for key in ('N', 'NE', 'NL', 'Z', 'ZM'):
        assert left[key] == right[key], key


def storage_only(old, new, mask_bytes):
    assert old['rc'] == new['rc']
    output_equal(old, new)
    assert old['reason'] == new['reason']
    a, b = old['counters'], new['counters']
    excluded = set()
    if mask_bytes:
        assert a['allocations'] - b['allocations'] == 1
        assert 0 <= a['peak_logical_bytes'] - b['peak_logical_bytes'] <= mask_bytes
        excluded = {'allocations', 'peak_logical_bytes'}
    assert {k: v for k, v in a.items() if k not in excluded} == {
        k: v for k, v in b.items() if k not in excluded}
    assert a['logical_bytes_at_exit'] == b['logical_bytes_at_exit'] == 0


@pytest.mark.parametrize('cards,queries', [([4096], ()), ([4096, 2], (1,))])
def test_original_native_byte_boundary_is_restored_and_k_refusal_retained(kernels, cards, queries):
    words = factorless_words(cards, queries)
    results = {role: seed.raw(kernels[role], words, [], cards) for role in ('r13', 'k', 'new')}
    assert all(result['rc'] == 0 for result in results.values())
    old_peak = results['r13']['counters']['peak_logical_bytes']
    delta = len(cards) * C.sizeof(C.c_int)
    assert results['k']['counters']['peak_logical_bytes'] == old_peak + delta
    assert results['new']['counters']['peak_logical_bytes'] == old_peak
    storage_only(results['k'], results['new'], delta)
    output_equal(results['r13'], results['new'])

    # Global mass still includes every factorless component, including empty
    # demand. Requested uniform numerators are copies, not fake bag arithmetic.
    mass = math.prod(cards)
    result = results['new']
    z = F((C.c_double * 1).from_buffer_copy(result['Z'])[0]) * F(2) ** result['ZM'][0]
    assert z == mass
    nums = (C.c_double * sum(cards)).from_buffer_copy(result['N'])
    offset = 0
    for v, card in enumerate(cards):
        expected = F(mass, card) if v in queries else F(0)
        assert all(F(nums[offset + a]) * F(2) ** result['NE'][v] == expected for a in range(card))
        offset += card
    assert result['counters']['forward_rows'] == result['counters']['reverse_rows'] == 0

    at_boundary = {role: seed.raw(kernels[role], words, [], cards, cap=old_peak)
                   for role in ('r13', 'k', 'new')}
    assert at_boundary['r13']['rc'] == at_boundary['new']['rc'] == 0
    assert at_boundary['k']['rc'] == 2  # preserve the actual pre-repair regression
    assert 'allocation boundary' in at_boundary['k']['reason']
    output_equal(at_boundary['r13'], at_boundary['new'])
    assert at_boundary['k']['counters']['logical_bytes_at_exit'] == 0
    for role in ('r13', 'new'):
        refused = seed.raw(kernels[role], words, [], cards, cap=old_peak - 1)
        assert refused['rc'] == 2
        assert refused['counters']['logical_bytes_at_exit'] == 0
        assert refused['counters']['peak_logical_bytes'] <= old_peak - 1


def chain():
    cards = [2, 3, 2, 2, 3]
    return dict(cards=cards, evidence={}, factors=[
        dict(scope=(v + 1, v), values=[F(1 + (j * 7 + v) % 13, 17)
             for j in range(cards[v] * cards[v + 1])]) for v in range(4)])


@pytest.mark.parametrize('queries', [None, (), (0,), (4,), (0, 4), (1, 3)])
def test_requested_ancestor_flags_and_all_arithmetic_match_frozen_k(kernels, queries):
    model = chain(); cards = model['cards']
    words, values, meta = cex.lower(model, list(range(len(cards))), query_variables=queries)
    old = seed.raw(kernels['k'], words, values, cards)
    new = seed.raw(kernels['new'], words, values, cards)
    assert old['rc'] == new['rc'] == 0
    storage_only(old, new, len(cards) * C.sizeof(C.c_int) if words[0] == 3 else 0)
    intervals, points, _, _ = seed.enclose(new, meta)
    _, truth = seed.truth(model)
    selected = meta.get('query_variables')
    for v in range(len(cards)):
        if selected is not None and v not in selected:
            assert intervals[v] is points[v] is None
        else:
            assert sum(points[v]) == 1
            assert all(lo <= exact <= hi for (lo, hi), exact in zip(intervals[v], truth[v]))
    if queries == (0, 4):
        # Bucket4 is both selected and a consumer ancestor of selected bucket0.
        # Assigning its closure bit instead of ORing it would lose this output.
        assert new['counters']['numerator_buckets'] == 2
        assert new['counters']['context_only_buckets'] == 3
        assert intervals[4] is not None


def test_raw_format3_all_outputs_keeps_both_flags(kernels):
    model = chain(); cards = model['cards']
    words, values, _ = cex.lower(model, list(range(len(cards))))
    assert words[0] == 2
    selected_words = [3, *words[1:], len(cards), *range(len(cards))]
    old = seed.raw(kernels['k'], selected_words, values, cards)
    new = seed.raw(kernels['new'], selected_words, values, cards)
    full = seed.raw(kernels['new'], words, values, cards)
    assert old['rc'] == new['rc'] == full['rc'] == 0
    storage_only(old, new, len(cards) * C.sizeof(C.c_int))
    output_equal(new, full)
    assert new['counters']['numerator_buckets'] == len(cards)
    assert new['counters']['context_only_buckets'] == 0


@pytest.mark.parametrize('queries', [(), (0,)])
def test_unrequested_inconsistency_keeps_global_zero_mass_refusal(kernels, queries):
    model = dict(cards=[2, 2], evidence={}, factors=[
        dict(scope=(0,), values=[F(2), F(3)]),
        dict(scope=(1,), values=[F(1), F(0)]),
        dict(scope=(1,), values=[F(0), F(1)])])
    words, values, _ = cex.lower(model, [0, 1], query_variables=queries)
    old = seed.raw(kernels['k'], words, values, model['cards'])
    new = seed.raw(kernels['new'], words, values, model['cards'])
    assert old['rc'] == new['rc'] == 7
    storage_only(old, new, 2 * C.sizeof(C.c_int))
    assert new['counters']['reverse_rows'] == 0


@pytest.mark.parametrize('failure', ['entry_deadline', 'early_memory', 'source_range', 'duplicate', 'query_count'])
def test_format3_refusals_before_and_after_mask_release_everything(kernels, failure):
    cards, queries = [32, 2], (1,)
    words, values, options = factorless_words(cards, queries), [], {}
    mask_bytes = 0
    if failure == 'entry_deadline': options['deadline'] = -1.0; expected = 1
    elif failure == 'early_memory': options['cap'] = 1; expected = 2
    elif failure == 'source_range':
        cards = [2]
        words = [3, 1, 2, 1, 0, 1, 1, 0, 0, 2, 0, 0, 0]
        values = [-1.0, 1.0]; expected = 3
    elif failure == 'duplicate':
        words = factorless_words(cards, (1, 1)); expected = 4
        mask_bytes = len(cards) * C.sizeof(C.c_int)
    else:
        words = factorless_words(cards, (0, 1, 0)); expected = 4
        mask_bytes = len(cards) * C.sizeof(C.c_int)
    old = seed.raw(kernels['k'], words, values, cards, **options)
    new = seed.raw(kernels['new'], words, values, cards, **options)
    assert old['rc'] == new['rc'] == expected
    storage_only(old, new, mask_bytes)
    assert new['counters']['forward_rows'] == new['counters']['reverse_rows'] == 0


@pytest.mark.parametrize('phase', [1, 2])
def test_post_mask_deadline_preserves_prefix_work_and_releases_storage(kernels, phase):
    model = dict(cards=[64, 128], evidence={}, factors=[
        dict(scope=(1, 0), values=[F(1)] * (64 * 128))])
    words, values, _ = cex.lower(model, [0, 1], query_variables=(0,))
    old = seed.raw(kernels['k_hooks'], words, values, model['cards'], expire_phase=phase, expire_after=1)
    new = seed.raw(kernels['new_hooks'], words, values, model['cards'], expire_phase=phase, expire_after=1)
    assert old['rc'] == new['rc'] == 1
    storage_only(old, new, 2 * C.sizeof(C.c_int))
    key = 'forward_rows' if phase == 1 else 'reverse_rows'
    assert new['counters'][key] > 0


@pytest.mark.parametrize('caller', ['direct', 'layered', 'coarse'])
def test_all_host_callers_use_original_combined_payload_and_preserve_maximum_reason(monkeypatch, caller):
    model = dict(cards=[2], evidence={}, factors=[dict(scope=(0,), values=[F(1), F(2)])])
    calls, charges = [], []
    diagnostic = b'x' * 199  # native char[200] including the terminating NUL
    class RefusingKernel:
        def cex_run(self, *args):
            record = dict(cap=args[4], reason_len=args[15], reason_bytes=C.sizeof(args[14]),
                          counters=args[13], payload=sum(C.sizeof(args[i]) for i in (0, 2, 7, 8, 9, 10, 11, 12, 14)),
                          old_payload=args[1] * 8 + max(1, args[3]) * 8 + sum(model['cards']) * 8
                                      + len(model['cards']) * 16 + 8 + 16 + 22 * 8 + 256)
            calls.append(record)
            args[14].value = diagnostic
            return 4
    original_budget = cex.HostBudget
    class Budget(original_budget):
        def charge(self, amount, label):
            if label.startswith('ctypes'): charges.append(int(amount))
            return super().charge(amount, label)
    monkeypatch.setattr(cex, 'HostBudget', Budget)
    monkeypatch.setattr(cex, 'build', lambda deadline=None: {})
    monkeypatch.setattr(cex, 'load', lambda provenance: RefusingKernel())
    monkeypatch.setattr(cex, 'rss_bytes', lambda: 0)

    def invoke(cap):
        if caller == 'direct': return cex.execute(model, [0], deadline=math.inf, cap_bytes=cap)
        if caller == 'layered':
            plan = SimpleNamespace(order=[0], cancelled_count=0, cancelled_scalar=F(1))
            return layered.execute(plan, model, math.inf, cap, 0)
        monkeypatch.setattr(coarse, 'USABLE_BYTES', cap)
        return coarse.run_executor(model, [0], F(1), math.inf, {}, 'storage-control')
    error = {'direct': cex.Stop, 'layered': layered.ExecutorRefused, 'coarse': coarse.Refused}[caller]
    cap = 128 << 20
    with pytest.raises(error) as caught: invoke(cap)
    assert caught.value.kind == 'BADPLAN' and caught.value.reason == diagnostic.decode()
    assert len(calls) == len(charges) == 1
    first = calls[0]
    assert first['reason_len'] == first['reason_bytes'] == cex.REASON_BYTES == 200
    assert first['counters'] == len(cex.COUNTERS) == 29
    assert first['payload'] == first['old_payload'] == charges[0]
    host_charge = cap - first['cap']
    # An exact host reservation boundary still reaches the native call. The
    # fake BADPLAN is intentional: this checks FFI/accounting, not inference.
    with pytest.raises(error) as caught: invoke(host_charge + 1)
    assert caught.value.kind == 'BADPLAN' and caught.value.reason == diagnostic.decode()
    assert len(calls) == 2 and calls[-1]['cap'] == 1
    assert calls[-1]['payload'] == first['old_payload'] == charges[-1]
    with pytest.raises(error) as caught: invoke(host_charge - 1)
    assert caught.value.kind == 'MEMORY'
    assert len(calls) == 2
