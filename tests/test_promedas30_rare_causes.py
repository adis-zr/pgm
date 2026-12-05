"""Independent original-table enumeration and hostile research-route controls."""
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
from itertools import product

import pytest

from research.promedas30 import rare_causes as C


def fixture(observed=None, deterministic=False, hard=False):
    ps = [F(1) if deterministic else F(1, 11), F(0) if deterministic else F(1, 7), F(1, 13)]
    fs = [dict(scope=(i,), values=[1-p, p]) for i, p in enumerate(ps)]
    def gate(g, r, prev, th, tp):
        z = [F(1), tp, th, th*tp]
        fs.append(dict(scope=(g, r, prev), values=z+[1-x for x in z]))
    gate(3, 0, 1, F(0) if hard else F(1, 3), F(2, 5))
    gate(4, 0, 3, F(3, 7), F(0))
    fs.append(dict(scope=(5, 4), values=[F(1) if hard else F(9, 10), F(0), F(0) if hard else F(1, 10), F(1)]))
    gate(6, 1, 2, F(2, 7), F(0) if hard else F(4, 9))
    fs.append(dict(scope=(7, 6), values=[F(1) if hard else F(4, 5), F(0), F(0) if hard else F(1, 5), F(1)]))
    ev = {5: 1, 7: 1}
    if observed is not None: ev[0] = observed
    return dict(cards=[2]*8, factors=fs, evidence=ev)


def oracle(m, max_causes=None):
    roots = {f['scope'][0] for f in m['factors'] if len(f['scope']) == 1
             and 0 < f['values'][1] < 1 and f['scope'][0] not in m['evidence']}
    z, nums = F(0), {(v, a): F(0) for v in range(len(m['cards'])) for a in (0, 1)}
    for state in product((0, 1), repeat=len(m['cards'])):
        if any(state[v] != a for v, a in m['evidence'].items()): continue
        if max_causes is not None and sum(state[v] for v in roots) > max_causes: continue
        w = F(1)
        for f in m['factors']:
            k = 0
            for v in f['scope']: k = 2*k+state[v]
            w *= f['values'][k]
        z += w
        for v, a in enumerate(state): nums[v, a] += w
    return z, nums


@pytest.mark.parametrize('observed', [None, 0, 1])
@pytest.mark.parametrize('deterministic', [False, True])
@pytest.mark.parametrize('hard', [False, True])
@pytest.mark.parametrize('queries', [None, [], [(0, 1)], [(3, 0)], [(4, 1), (3, 0), (6, 1)], [(5, 1)]])
def test_original_table_oracle(observed, deterministic, hard, queries):
    m = fixture(observed, deterministic, hard)
    f = C.recognize(m); p = C.compile_query(f, queries)
    d = C.execute(f, p, epsilon=F(499, 1000))
    z, nums = oracle(m)
    z2, _ = oracle(m, 2)
    if z == 0:
        assert d['outcome'] == 'ZERO_EVIDENCE'
        assert not d['answers'] and not d['positive_mass_witness']
        return
    assert F(d['retained_Z'][0]) <= z2 <= F(d['retained_Z'][1])
    assert F(d['Z'][0]) <= z <= F(d['Z'][1])
    assert d['positive_mass_witness']
    for row in d['answers']:
        q = row['variable'], row['state']; truth = nums[q]/z
        lo, hi, point = map(F, (row['lo'], row['hi'], row['point']))
        assert lo <= truth <= hi
        assert abs(truth-point) <= F(499, 1000)
    assert d['work']['endpoint_operations'] <= p.endpoint_operation_bound
    assert sum(d['work']['arithmetic'].values()) == d['work']['endpoint_operations']


def test_three_required_causes_do_not_become_an_unsupported_zero_or_completion():
    fs = [dict(scope=(r,), values=[F(999, 1000), F(1, 1000)]) for r in range(3)]
    fs += [dict(scope=(r+3, r), values=[F(1), F(0), F(0), F(1)]) for r in range(3)]
    m = dict(cards=[2]*6, factors=fs, evidence={3: 1, 4: 1, 5: 1})
    f = C.recognize(m)
    for queries in ([], [(0, 1)]):
        d = C.execute(f, C.compile_query(f, queries))
        assert d['outcome'] == 'UNCERTIFIED'
        assert not d['positive_mass_witness'] and not d['answers']
        assert F(d['tail_bound']) >= F(1, 10**9)


def test_small_prior_tail_cannot_be_normalized_without_evidence_mass():
    m = fixture(hard=True)
    f = C.recognize(m); p = C.compile_query(f)
    d = C.execute(f, p, epsilon=F(1, 10**12))
    assert d['outcome'] != 'COMPLETE'
    assert not d['answers']


def test_empty_question_still_retains_global_obligation():
    m = fixture(observed=0, deterministic=True)
    f = C.recognize(m)
    d = C.execute(f, C.compile_query(f, []))
    assert d['outcome'] == 'ZERO_EVIDENCE'
    assert not d['positive_mass_witness']


@pytest.mark.parametrize('change', ['coordinates', 'root', 'prefix', 'precision', 'source'])
def test_self_consistent_hash_does_not_excuse_bad_schedule(change):
    f = C.recognize(fixture()); p = C.compile_query(f, [(4, 1), (0, 0)])
    if change == 'coordinates': p = replace(p, coordinates=((4, 2), (0, 0)))
    if change == 'root': p = replace(p, root_queries=())
    if change == 'prefix': p = replace(p, prefixes=((0, 2, (4,)),))
    if change == 'precision': p = replace(p, precision=p.precision+1)
    if change == 'source': p = replace(p, source='foreign')
    p = replace(p, fingerprint=C.digest(p.identity()))
    with pytest.raises(ValueError): C.execute(f, p)


def test_source_mutation_invalidates_a_previously_compiled_plan():
    m = fixture(); f = C.recognize(m); p = C.compile_query(f)
    m['factors'][0]['values'] = [F(9, 10), F(1, 10)]
    with pytest.raises(ValueError, match='source'): C.execute(C.recognize(m), p)


def test_deadline_and_memory_precede_materialization():
    f = C.recognize(fixture()); p = C.compile_query(f)
    with pytest.raises(C.Refused, match='DEADLINE'): C.execute(f, p, deadline=0)
    with pytest.raises(C.Refused, match='MEMORY'): C.execute(f, p, memory_bytes=0)


@pytest.mark.parametrize('after', [1, 5, 9, 15, 22])
def test_interruptions_cannot_return_unchecked_answers(monkeypatch, after):
    f = C.recognize(fixture()); p = C.compile_query(f); calls = 0
    def cut(deadline):
        nonlocal calls
        calls += 1
        if calls >= after: raise C.Refused('DEADLINE')
    monkeypatch.setattr(C, 'poll', cut)
    with pytest.raises(C.Refused, match='DEADLINE'): C.execute(f, p)


@pytest.mark.parametrize('kind', ['negative', 'duplicate_scope', 'unnormalized', 'evidence', 'too_precise'])
def test_invalid_family_is_a_typed_refusal(kind):
    m = fixture()
    if kind == 'negative': m['factors'][0]['values'] = [F(-1), F(2)]
    if kind == 'duplicate_scope': m['factors'][3]['scope'] = (3, 0, 0)
    if kind == 'unnormalized': m['factors'][0]['values'] = [F(1), F(1)]
    if kind == 'evidence': m['evidence'][3] = 0
    if kind == 'too_precise': m['factors'][0]['values'] = [1-F(1, 2**600), F(1, 2**600)]
    with pytest.raises(C.Refused): C.recognize(m)


def test_same_graph_different_question_removes_prefix_work():
    f = C.recognize(fixture())
    full = C.execute(f, C.compile_query(f))
    root = C.execute(f, C.compile_query(f, [(0, 1)]))
    assert full['retained_normalized_mass'] == root['retained_normalized_mass']
    assert full['tail_bound'] == root['tail_bound']
    assert root['work']['visits'].get('prefix_state_visits', 0) == 0
    assert full['work']['visits']['prefix_state_visits'] > 0


def test_rounding_context_does_not_inherit_ambient_low_precision():
    f = C.recognize(fixture()); p = C.compile_query(f)
    expected = C.execute(f, p)
    with C.G.context(precision=12, round=C.G.RoundToZero):
        got = C.execute(f, p)
    assert got == expected


@pytest.mark.parametrize('precision', [8, 64, 280])
def test_rational_conversion_really_enters_outward_mpfr(precision):
    a = C.Arithmetic(precision)
    for value in (F(1, 11), F(9, 10), F(1, 3)):
        lo, hi = a.value(value)
        assert isinstance(lo, C.G.mpfr) and isinstance(hi, C.G.mpfr)
        assert lo.precision == hi.precision == precision
        assert C.rational(lo) < value < C.rational(hi)


@pytest.mark.parametrize('strength', [1,4,16])
def test_independent_synthetic_reference_against_exact_inference(tmp_path, strength):
    from research.promedas30.panel import model
    from research.promedas30.reference import reference
    from benchmarks.work.derive_panel import write
    from pgm.algorithms.block import signed_evidence as S
    m = model(4, strength); path=tmp_path/'model.uai'; m,b=write(path,m)
    queries=[(v,a) for v in range(len(m['cards'])) if v not in m['evidence'] for a in (0,1)]
    ref=reference(dict(model=str(path),roots=4,strength=strength,queries=queries))
    p=S.recognize(m,queries,b,float('inf'));mass=S.execute(p,float('inf'),1<<30)
    exact=S.dyadic_rows(mass,queries,exact=True)
    for i,r in enumerate(ref['answers']):
        assert F(r['lo']) <= exact[i]['point'] <= F(r['hi'])


def test_refusal_keeps_already_spent_arithmetic(monkeypatch):
    f=C.recognize(fixture());p=C.compile_query(f);ledger={};calls=0
    def stop(deadline):
        nonlocal calls
        calls+=1
        if calls==5:raise C.Refused('DEADLINE')
    monkeypatch.setattr(C,'poll',stop)
    with pytest.raises(C.Refused):C.execute(f,p,ledger=ledger)
    assert sum(ledger['arithmetic'].values())>0


def test_failed_endpoint_does_not_charge_an_unexecuted_endpoint():
    a=C.Arithmetic(64);calls=[]
    def fail(*args):
        calls.append(args);raise C.G.UnderflowResultError('injected')
    with pytest.raises(C.G.UnderflowResultError):a.endpoint('multiply',fail,a.one[0],a.one[0])
    assert len(calls)==1 and a.counts['multiply']==1


def test_mpfr_range_error_is_a_typed_numeric_refusal(monkeypatch):
    original=C.Arithmetic.__init__
    def narrow(self,precision):
        original(self,precision);self.d.emin=-5;self.u.emin=-5
    monkeypatch.setattr(C.Arithmetic,'__init__',narrow)
    f=C.recognize(fixture());p=C.compile_query(f);ledger={}
    with pytest.raises(C.Refused,match='NUMERIC'):C.execute(f,p,ledger=ledger)
    assert sum(ledger['arithmetic'].values())>0
