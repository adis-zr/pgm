"""Real optional recovery lowerings, exact conditional truth and owned refusal."""
from fractions import Fraction as F
from itertools import product
import hashlib
import json
import math
import time

import numpy as np
import pytest

from pgm.algorithms.block import integrated as I
from pgm.algorithms.block import recovery_plan as R
from pgm.algorithms.quotient import coarse_envelope as CE


def digest(value):
    return hashlib.sha256(json.dumps(value, default=str, sort_keys=True).encode()).hexdigest()


def fixture(n=16, *, zero=False, permuted=False):
    cards = [2] * (n + 3)
    pairs = [((0, 1), [1, 2, 3, 5]), ((1, 2), [2, 1, 4, 3]),
             ((0, 2), [1, 3, 2, 5])]
    if n:
        pairs.append(((3,), [2, 3]))
        pairs.extend(((x, x + 1), [1, 2, 3, 5]) for x in range(3, n + 2))
        pairs.append(((n + 2, 0), [1, 0, 3, 0] if zero else [1, 2, 3, 5]))
    if permuted:
        pairs = [(tuple(reversed(sc)), [values[a * 2 + b] for b in range(2) for a in range(2)])
                 if len(sc) == 2 else (sc, values) for sc, values in pairs]
    source = dict(cards=cards, evidence={}, factors=[dict(scope=list(sc), values=list(map(F, vals)))
                                                  for sc, vals in pairs])
    fns, const, scale, mult, _ = I.BR.integerize(source)
    assert const == scale == mult == 1
    trace, order = [], []
    stats = dict(elim_work=0, eliminations=0)
    live = I.BR.contract(fns, cards, 2, math.inf, stats, trace, order)
    assert set().union(*(set(fn.scope) for fn in live)) == {0, 1, 2}
    selected = next((fn for fn in live if fn.interior), live[0])
    assert len(selected.interior) == n
    cache = {}

    def conv(fn):
        if id(fn) not in cache:
            cache[id(fn)] = I.ft_from_int(fn, cards)
        return cache[id(fn)]

    block = conv(selected)
    trace_ft = [[conv(fn) for fn in snapshot] for _, snapshot in trace]
    trace_var = {i: var for i, (var, _) in enumerate(trace)}
    step_of = {var: i for i, var in trace_var.items()}
    factors = [conv(fn) for fn in fns if fn.facs <= selected.facs]
    interior_order = [trace_var[i] for i in sorted(step_of[v] for v in selected.interior)]
    return dict(source=source, block=block, factors=factors, order=interior_order,
                cards=cards, trace_ft=trace_ft, trace_var=trace_var, step_of=step_of,
                source_binding={"source_sha256": digest(source)},
                reduction_fingerprint=digest(("checked block contraction", order, sorted(selected.facs))))


def prepare(data, targets=None, *, budget=None, deadline=None, **overrides):
    budget = budget or CE.Budget(64 << 20)
    params = {key: value for key, value in data.items() if key != "source"}
    params.update(targets=targets, query_fingerprint=digest(("query", targets)),
                  budget=budget, deadline=deadline if deadline is not None else time.monotonic() + 60,
                  retained_byte_cap=8 << 20, max_response_error=F(1, 10**6))
    params.update(overrides)
    return R.prepare_recovery(**params), budget


def materialize(plan, lowering, **overrides):
    params = dict(source_binding=dict(plan.demand.source_binding),
                  query_fingerprint=plan.demand.query_fingerprint,
                  demand_fingerprint=plan.demand.fingerprint,
                  deadline=plan.deadline, lowering=lowering, chunk_rows=1)
    params.update(overrides)
    return plan.materialize(**params)


def values(artifact):
    return artifact.values(source_binding=dict(artifact.demand.source_binding),
                           query_fingerprint=artifact.demand.query_fingerprint,
                           demand_fingerprint=artifact.demand.fingerprint,
                           representation=artifact.representation)


def conditional_oracle(data):
    """Independent rational enumeration of small blocks, original factor axes."""
    source, block = data["source"], data["block"]
    boundary, inside = tuple(block.scope), tuple(data["order"])
    result = {}
    for bs in product(*(range(data["cards"][v]) for v in boundary)):
        totals = {(v, a): F(0) for v in inside for a in range(data["cards"][v])}
        mass = F(0)
        for ys in product(*(range(data["cards"][v]) for v in inside)):
            state = dict(zip(boundary, bs)) | dict(zip(inside, ys))
            weight = F(1)
            for fi in block.facs:
                factor = source["factors"][fi]
                index = 0
                for v in factor["scope"]:
                    index = index * data["cards"][v] + state[v]
                weight *= factor["values"][index]
            mass += weight
            for v in inside:
                totals[v, state[v]] += weight
        result[bs] = (mass, {key: numerator / mass if mass else None for key, numerator in totals.items()})
    return result


def chain_oracle(n):
    """Exact two-state forward/backward sums, independent of either executor."""
    pair = ((F(1), F(2)), (F(3), F(5)))
    result = {}
    for boundary in range(2):
        left = [[F(2), F(3)]]
        for _ in range(1, n):
            left.append([sum(left[-1][a] * pair[a][b] for a in range(2)) for b in range(2)])
        right = [None] * n
        right[-1] = [pair[a][boundary] for a in range(2)]
        for i in range(n - 2, -1, -1):
            right[i] = [sum(pair[a][b] * right[i + 1][b] for b in range(2)) for a in range(2)]
        mass = sum(left[-1][a] * right[-1][a] for a in range(2))
        result[boundary] = {(i + 3, a): left[i][a] * right[i][a] / mass
                            for i in range(n) for a in range(2)}
    return result


def test_real_chain_lowering_removes_replayed_work_and_preserves_exact_conditionals(monkeypatch):
    data = fixture(16)
    plan, budget = prepare(data)
    baseline_charge = budget.live
    calls = []
    actual = I.SharedBlock.responses

    def counted(self, boundary, deadline):
        result = actual(self, boundary, deadline)
        calls.append((len(boundary), dict(self.last_execution_counts)))
        return result

    monkeypatch.setattr(I.SharedBlock, "responses", counted)
    legacy_calls = []
    old = I.recover_query_table_float

    def replay(*args, **kwargs):
        legacy_calls.append(args[1])
        return old(*args, **kwargs)

    monkeypatch.setattr(I, "recover_query_table_float", replay)
    try:
        assert plan.comparison["status"] == "INCOMPARABLE"
        assert plan.comparison["legacy"]["primary_counts"] == dict(mul=1632, reduction_add=480, div=0, ldexp=152)
        assert plan.comparison["shared"]["primary_counts"] == dict(mul=868, reduction_add=178, div=64, ldexp=64)
        assert plan.comparison["legacy"]["unit_cost"] is None
        # Incomplete whole-work cost is not silently promoted to a selector.
        with materialize(plan, "automatic") as aligned:
            assert aligned.representation == R.ALIGNED
            aligned_copy = values(aligned).copy()
            assert len(legacy_calls) == 16
            assert not calls
        assert budget.live == baseline_charge
        with materialize(plan, R.CONDITIONAL) as conditional:
            assert conditional.representation == R.CONDITIONAL
            assert len(legacy_calls) == 16
            assert len(calls) == 2 and all(rows == 1 and counts["completed"] for rows, counts in calls)
            record = conditional.record
            assert record["execution_counts"]["forward_steps"] == 32
            assert record["execution_counts"]["reverse_steps"] == 32
            assert record["execution_counts"]["numerators"] == 32
            assert record["completed_boundary_rows"] == 2
            assert record["table_entries_written"] == 64
            exact = chain_oracle(16)
            allowance = F(record["response_error_bound"])
            for row in range(2):
                for j, coordinate in enumerate(plan.demand.columns):
                    assert abs(F(float(values(conditional)[row, j])) - exact[row][coordinate]) <= allowance
                    legacy_value = aligned_copy[row, j] / data["block"].M.reshape(-1)[row]
                    assert abs(F(float(legacy_value)) - exact[row][coordinate]) <= F(1, 10**6)
            json.dumps(record, allow_nan=False)
        assert budget.live == baseline_charge
    finally:
        plan.close()
    assert budget.live == 0


def test_single_query_keeps_the_real_incumbent_and_no_interior_runs_no_kernel(monkeypatch):
    data = fixture(16)
    plan, budget = prepare(data, [18])
    try:
        assert plan.comparison["legacy"]["primary_counts"]["mul"] == 12
        assert plan.comparison["shared"]["primary_counts"]["mul"] == 332
        with materialize(plan, "automatic") as artifact:
            assert artifact.representation == R.ALIGNED
            assert artifact.record["completed_targets"] == 1
    finally:
        plan.close()
    assert budget.live == 0
    monkeypatch.setattr(I, "SharedBlock", lambda *a, **k: pytest.fail("no-work demand built a shared kernel"))
    for data, targets in ((fixture(0), None), (fixture(3), [])):
        plan, budget = prepare(data, targets)
        try:
            assert plan.comparison["status"] == "NO_WORK"
            with materialize(plan, "automatic") as artifact:
                assert artifact.representation == R.NONE
                assert values(artifact) is None
                assert artifact.record["table_entries_written"] == 0
                assert artifact.record["completed_boundary_rows"] == 0
        finally:
            plan.close()
        assert budget.live == 0


@pytest.mark.parametrize("zero,permuted", [(False, False), (False, True), (True, False)])
def test_independent_fraction_oracle_and_zero_boundary_rows(zero, permuted):
    data = fixture(4, zero=zero, permuted=permuted)
    exact = conditional_oracle(data)
    plan, budget = prepare(data, [3, 5])
    try:
        assert plan.comparison["operation_counts_admissible"] is not zero
        with materialize(plan, R.CONDITIONAL) as artifact:
            allowance = F(artifact.record["response_error_bound"])
            for row, state in enumerate(sorted(exact)):
                mass, probabilities = exact[state]
                for j, coordinate in enumerate(artifact.demand.columns):
                    actual = F(float(values(artifact)[row, j]))
                    if mass:
                        assert abs(actual - probabilities[coordinate]) <= allowance
                    else:
                        assert actual == 0
            assert "positive_mass_witness" not in artifact.record
    finally:
        plan.close()
    assert budget.live == 0


def test_source_query_demand_and_representation_bindings_refuse_misuse():
    plan, budget = prepare(fixture(3))
    try:
        for changed in (dict(source_binding={"source_sha256": "0" * 64}),
                        dict(query_fingerprint="1" * 64), dict(demand_fingerprint="2" * 64)):
            with pytest.raises(R.RecoveryRefused, match="BINDING"):
                materialize(plan, R.CONDITIONAL, **changed)
        with pytest.raises(R.RecoveryRefused, match="INVALID_PLAN"):
            materialize(plan, R.CONDITIONAL, deadline=plan.deadline + 1)
        with materialize(plan, R.CONDITIONAL) as artifact:
            for name, replacement in (("demand_fingerprint", "3" * 64),
                                      ("query_fingerprint", "4" * 64),
                                      ("representation", R.ALIGNED)):
                args = dict(source_binding=dict(artifact.demand.source_binding),
                            query_fingerprint=artifact.demand.query_fingerprint,
                            demand_fingerprint=artifact.demand.fingerprint,
                            representation=R.CONDITIONAL)
                args[name] = replacement
                with pytest.raises(R.RecoveryRefused):
                    artifact.values(**args)
            assert not values(artifact).flags.writeable
        before = budget.live
        plan.factors[0].R += 1
        with pytest.raises(R.RecoveryRefused, match="BINDING"):
            materialize(plan, R.CONDITIONAL)
        assert budget.live == before
    finally:
        plan.close()
    assert budget.live == 0


@pytest.mark.parametrize("bad", ["negative", "nan", "shape", "axes", "rho", "range", "exponent"])
def test_invalid_ft_contract_refuses_before_any_artifact(bad):
    data = fixture(3)
    target = data["factors"][1]
    if bad == "negative": target.M.flat[0] = -1
    elif bad == "nan": target.M.flat[0] = np.nan
    elif bad == "shape": target.M = target.M.reshape(-1)
    elif bad == "axes": target.scope = tuple(reversed(target.scope))
    elif bad == "rho": target.rho = F(-1, 100)
    elif bad == "range": target.R = -1
    else: target.e = 1.5
    budget = CE.Budget(64 << 20)
    budget.charge(43, "existing caller state")
    with pytest.raises(R.RecoveryRefused, match="BINDING"):
        prepare(data, budget=budget)
    assert budget.live == 43


def test_retained_limit_error_limit_and_mid_chunk_failure_release_partial_table(monkeypatch):
    data = fixture(4)
    plan, budget = prepare(data)
    baseline = budget.live
    try:
        original_cap = plan.retained_byte_cap
        plan.retained_byte_cap = 1
        with pytest.raises(R.RecoveryRefused, match="MEMORY"):
            materialize(plan, R.CONDITIONAL)
        assert budget.live == baseline
        plan.retained_byte_cap = original_cap
        plan.max_response_error = F(0)
        with pytest.raises(R.RecoveryRefused, match="ARITHMETIC"):
            materialize(plan, R.CONDITIONAL)
        assert budget.live == baseline
        plan.max_response_error = F(1, 10**6)
        original = I.SharedBlock.responses
        calls = []

        def interrupted(self, rows, deadline):
            calls.append(rows.copy())
            if len(calls) == 2:
                raise I.Deadline("controlled second boundary chunk")
            return original(self, rows, deadline)

        monkeypatch.setattr(I.SharedBlock, "responses", interrupted)
        with pytest.raises(I.Deadline):
            materialize(plan, R.CONDITIONAL)
        assert len(calls) == 2
        assert budget.live == baseline
        monkeypatch.setattr(I.SharedBlock, "responses", original)
        with materialize(plan, R.ALIGNED) as incumbent:
            assert incumbent.record["completed"]
    finally:
        plan.close()
    assert budget.live == 0


def test_optional_shared_refusal_retains_legacy_and_global_expiry_never_retries(monkeypatch):
    data = fixture(3)
    original = I.SharedBlock
    monkeypatch.setattr(I, "SharedBlock", lambda *a, **k: (_ for _ in ()).throw(I.RangeRefused("controlled optional preflight")))
    plan, budget = prepare(data)
    try:
        assert plan.shared is None
        with materialize(plan, "automatic") as incumbent:
            assert incumbent.representation == R.ALIGNED
        with pytest.raises(R.RecoveryRefused, match="INCOMPARABLE"):
            materialize(plan, R.CONDITIONAL)
    finally:
        plan.close()
    assert budget.live == 0
    monkeypatch.setattr(I, "SharedBlock", original)
    plan, budget = prepare(data)
    baseline = budget.live
    expired = plan.deadline - 1
    monkeypatch.setattr(I, "tnow", lambda: expired)
    try:
        with pytest.raises(R.RecoveryRefused, match="DEADLINE"):
            materialize(plan, R.CONDITIONAL, deadline=expired)
        assert budget.live == baseline
    finally:
        plan.close()
    assert budget.live == 0
