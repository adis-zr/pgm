"""Independent original-model oracles for query-owned evidence expansion."""
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from math import inf

import pytest

from pgm.algorithms.block import signed_evidence as S
from pgm.algorithms.block import integrated as I


def model(observed_root=None, hard=False):
    priors = [F(0) if hard else F(1, 5), F(1, 4), F(2, 5)]
    fs = [dict(scope=(r,), values=[1-p, p]) for r, p in enumerate(priors)]
    def gate(child, root, prev, th, tp):
        zero = [F(1), tp, th, th*tp]
        fs.append(dict(scope=(child, root, prev), values=zero + [1-x for x in zero]))
    gate(3, 0, 1, F(1, 3), F(2, 5))
    gate(4, 0, 3, F(3, 7), F(0))  # repeated cause in the same chain
    fs.append(dict(scope=(5, 4), values=[F(9, 10), F(0), F(1, 10), F(1)]))
    gate(6, 1, 2, F(0) if hard else F(2, 7), F(4, 9))
    fs.append(dict(scope=(7, 6), values=[F(4, 5), F(0), F(1, 5), F(1)]))
    ev = {5: 1, 7: 1}
    if observed_root is not None: ev[0] = observed_root
    return dict(cards=[2]*8, factors=fs, evidence=ev)


def oracle(m):
    z = F(0); numerators = {(v, a): F(0) for v in range(len(m['cards'])) for a in (0, 1)}
    for state in product((0, 1), repeat=len(m['cards'])):
        if any(state[v] != a for v, a in m['evidence'].items()): continue
        weight = F(1)
        for factor in m['factors']:
            ix = 0
            for v in factor['scope']: ix = 2*ix + state[v]
            weight *= factor['values'][ix]
        z += weight
        for v, a in enumerate(state): numerators[v, a] += weight
    return z, numerators


@pytest.mark.parametrize('observed_root', [None, 0, 1])
@pytest.mark.parametrize('hard', [False, True])
@pytest.mark.parametrize('scope', ['all', 'root', 'early_gate', 'late_gate', 'mixed', 'empty'])
def test_exact_original_mass_and_every_selected_answer(observed_root, hard, scope):
    m = model(observed_root, hard)
    queries = {'root': [(2, 1)], 'early_gate': [(3, 0)], 'late_gate': [(4, 1)],
               'mixed': [(4, 0), (1, 1), (6, 1)], 'empty': []}.get(scope)
    if queries is None: queries = [(v, a) for v in range(8) if v not in m['evidence'] for a in (0, 1)]
    z, nums = oracle(m)
    plan = S.recognize(m, queries, {}, inf)
    if not z:
        with pytest.raises(S.ZeroEvidence): S.execute(plan, inf, 1 << 30)
        return
    masses = S.execute(plan, inf, 1 << 30)
    assert F(masses.Znum, masses.D) == z  # includes probability of observed root
    assert set(masses.num) == {v for v, _ in queries}
    for i, row in S.dyadic_rows(masses, queries, exact=True).items():
        truth = nums[queries[i]] / z
        assert row == dict(lo=truth, hi=truth, point=truth, guarantee='EXACT')
    for i, row in S.dyadic_rows(masses, queries).items():
        assert row['lo'] <= nums[queries[i]] / z <= row['hi']


def test_root_question_executes_no_prefix_or_unrequested_root_recovery():
    m = model(); full = S.recognize(m, None, {}, inf); root = S.recognize(m, [(2, 1)], {}, inf)
    all_mass = S.execute(full, inf, 1 << 30); one_mass = S.execute(root, inf, 1 << 30)
    assert (all_mass.Znum, all_mass.D) == (one_mass.Znum, one_mass.D)
    assert all_mass.num[2] == one_mass.num[2]
    assert one_mass.stats['executed_recovery'] == dict(root_updates=4, prefix_steps=0,
                                                     gate_updates=0, correction_updates=0)
    assert all_mass.stats['executed_recovery']['prefix_steps'] > 0


def test_chain_stops_at_last_requested_gate_and_shares_its_prefix():
    m = model()
    plans = [S.recognize(m, qs, {}, inf) for qs in ([(3, 0)], [(4, 0)], [(3, 0), (4, 1)])]
    assert [p.query_plan.prefix_steps for p in plans] == [4, 6, 6]
    for p in plans:
        actual = S.execute(p, inf, 1 << 30).stats['executed_recovery']
        assert actual['prefix_steps'] == p.query_plan.prefix_steps
        assert actual['gate_updates'] == p.query_plan.gate_updates
        assert actual['correction_updates'] == p.query_plan.correction_updates


def test_empty_query_still_refuses_zero_mass_outside_requested_output():
    m = model(1, hard=True)
    p = S.recognize(m, [], {}, inf)
    with pytest.raises(S.ZeroEvidence): S.execute(p, inf, 1 << 30)


@pytest.mark.parametrize('mutation', ['source', 'schedule', 'binding', 'root_map'])
def test_executor_rejects_changed_plan_or_source(mutation):
    p = S.recognize(model(), [(2, 1)], {}, inf)
    if mutation == 'source': p.coeff[0][0] = F(1)
    elif mutation == 'binding': p.binding['different'] = 'source'
    elif mutation == 'root_map': p.rid[0] = 1
    else: p.query_plan = replace(p.query_plan, prefixes=()) if p.query_plan.prefixes else replace(p.query_plan, root_indices=())
    with pytest.raises(S.InvariantFailure, match='identity'): S.execute(p, inf, 1 << 30)


def test_self_consistent_digest_does_not_excuse_wrong_prefix():
    from pgm.planning.evidence import _digest
    p = S.recognize(model(), [(4, 1)], {}, inf)
    j, chain, targets = p.query_plan.prefixes[0]
    wrong = (*chain[:-1], (chain[-1][0], chain[-1][1], F(1)))
    q = replace(p.query_plan, prefixes=((j, wrong, targets),))
    p.query_plan = replace(q, fingerprint=_digest(q.identity()))
    with pytest.raises(S.InvariantFailure, match='prefix'): S.execute(p, inf, 1 << 30)


def test_resource_and_deadline_refusal_precede_evaluation():
    p = S.recognize(model(), [(2, 1)], {}, inf)
    with pytest.raises(S.ResourceRefused): S.execute(p, inf, S.estimate(p)['retained_bytes_estimate']-1)
    with pytest.raises(S.DeadlineRefused): S.execute(p, 0, 1 << 30)


def test_internal_evidence_remains_typed_not_applicable():
    m = model(); m['evidence'][3] = 0
    with pytest.raises(S.NotApplicable): S.recognize(m, [(2, 1)], {}, inf)


def test_integrated_engine_uses_requested_original_variables():
    m = model(1)
    out = I.solve('<memory>', 10, model=m, binding={}, requested_queries=[(2, 1)])
    rec = out['mechanism']['evidence_expansion']
    assert rec['status'] == 'APPLIED'
    assert rec['query_plan']['requested_variables'] == 1
    assert rec['executed_recovery']['prefix_steps'] == 0
    published = [r for r in out['answers'] if r['guarantee'] != 'NOT_PUBLISHED']
    assert {(r['var'], r['state']) for r in published} == {(2, 0), (2, 1)}
    z, nums = oracle(m)
    assert F(out['Z']) == z
    for row in published: assert F(row['lo']) <= nums[row['var'], row['state']]/z <= F(row['hi'])


def test_public_exact_contract_and_single_coordinate(tmp_path):
    from pgm import infer
    m = model(0); p = tmp_path/'source.uai'
    lines = ['MARKOV', '8', ' '.join(['2']*8), str(len(m['factors']))]
    lines += [str(len(f['scope']))+' '+' '.join(map(str, f['scope'])) for f in m['factors']]
    for f in m['factors']: lines += [str(len(f['values'])), ' '.join(map(str, f['values']))]
    p.write_text('\n'.join(lines)+'\n')
    p.with_suffix('.uai.evid').write_text(str(len(m['evidence']))+' '+' '.join(f'{v} {a}' for v, a in m['evidence'].items()))
    result = infer(p, queries=[(2, 1)], mode='exact', budget=10, memory_mib=512)
    d = result.to_dict(); z, nums = oracle(m)
    assert d['outcome'] == 'COMPLETE', d
    assert d['guarantee'] == 'EXACT'
    assert len(d['answers']) == 1
    assert F(d['answers'][0]['point']) == nums[2, 1]/z
