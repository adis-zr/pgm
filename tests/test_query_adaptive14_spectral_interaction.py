"""Experimental integer centering must reproduce the existing exact witness input."""
from fractions import Fraction as F
from types import SimpleNamespace

import pytest

from pgm.algorithms.quotient import coarse_envelope as CE
from pgm.algorithms.quotient import reservation as RV
from pgm.algorithms.response import spectral_interaction_exact as SI
from pgm.algorithms.response import spectral_witness as SW


class Clock:
    def __init__(self, fail_at=None):
        self.fail_at = fail_at
        self.polls = []

    def poll(self, where):
        self.polls.append(where)
        if self.fail_at is not None and self.fail_at in where:
            raise CE.Refused("DEADLINE", "injected at " + where)


def model(cards, factors, psi=None):
    return SimpleNamespace(cards=list(cards),
                           psi=psi or [[F(1)] * k for k in cards],
                           factors=[(tuple(sc), [F(x) for x in vals]) for sc, vals in factors],
                           scalar=F(1), zero_mass=False)


def mixed_model():
    # The same 2x3 pair occurs in both orientations, with near cancellation;
    # a distinct 3x2 pair and a unary factor exercise advisory-field ordering.
    vals = [F(1001, 1000), F(999, 1000), F(1003, 1000),
            F(1007, 1000), F(1009, 1000), F(1011, 1000)]
    inverse_transpose = [1 / vals[a * 3 + b] for b in range(3) for a in range(2)]
    return model([2, 3, 2], [
        ((0, 1), vals), ((1, 0), inverse_transpose),
        ((0, 1), [F(1000001, 1000000), 1, 1, 1, 1, 1]),
        ((1, 2), [2, 3, 5, 7, 11, 13]), ((2,), [F(3, 5), F(7, 9)])],
        psi=[[F(2, 3), F(11, 7)], [F(5, 4), F(2, 9), F(17, 3)], [F(4), F(9)]])


def fraction_oracle(M):
    """Independent direct Fraction centering, without either matrix builder."""
    offsets = [0]
    for card in M.cards:
        offsets.append(offsets[-1] + card)
    size = offsets[-1]
    lo = [[F(0) for _ in range(size)] for _ in range(size)]
    hi = [[F(0) for _ in range(size)] for _ in range(size)]
    for (i, j), values in ((sc, vals) for sc, vals in M.factors if len(sc) == 2):
        ki, kj = M.cards[i], M.cards[j]
        logs = [SW.log_enclosure(value) for value in values]
        for a in range(ki):
            for b in range(kj):
                # Written directly from the definition rather than using the
                # experimental scaled-numerator formula or shared row arrays.
                lower = (logs[a * kj + b][0]
                         - sum(logs[a * kj + c][1] for c in range(kj)) / kj
                         - sum(logs[r * kj + b][1] for r in range(ki)) / ki
                         + sum(t[0] for t in logs) / (ki * kj))
                upper = (logs[a * kj + b][1]
                         - sum(logs[a * kj + c][0] for c in range(kj)) / kj
                         - sum(logs[r * kj + b][0] for r in range(ki)) / ki
                         + sum(t[1] for t in logs) / (ki * kj))
                x, y = offsets[i] + a, offsets[j] + b
                lo[x][y] += lower
                lo[y][x] += lower
                hi[x][y] += upper
                hi[y][x] += upper
    return lo, hi


def compare(M):
    old_budget, new_budget = CE.Budget(64 << 20), CE.Budget(64 << 20)
    legacy = SW.build_interaction(M, old_budget, Clock())
    result = SI.build_interaction(M, new_budget, Clock())
    for key in ("A_lo", "A_hi", "h"):
        # Include signed-zero identity, not only numerical equality.
        assert result[key].dtype == legacy[key].dtype
        assert result[key].tobytes() == legacy[key].tobytes()
    for key in ("offsets", "D", "n", "cards", "pairs", "blocks",
                "log_width_max", "matrix_width_max", "exact_accumulation", "cache"):
        assert result[key] == legacy[key]
    assert old_budget.live == new_budget.live == 0
    assert result["token"] is None
    return result


def test_mixed_cards_repeated_pairs_axes_and_independent_fraction_oracle():
    M = mixed_model()
    result = compare(M)
    lower, upper = fraction_oracle(M)
    for i in range(result["D"]):
        for j in range(result["D"]):
            expected = SW.to_float_outward(lower[i][j], upper[i][j])
            assert (result["A_lo"][i, j], result["A_hi"][i, j]) == expected
            assert F(float(result["A_lo"][i, j])) <= lower[i][j]
            assert F(float(result["A_hi"][i, j])) >= upper[i][j]
    counts = result["construction"]
    assert counts["method"] == SI.METHOD
    assert counts["completed"] is True
    assert counts["centered_entries"] == 24
    assert counts["accumulated_integer_additions"] == 48
    assert counts["outward_entry_conversions"] == 12
    assert counts["temporary_bytes"] > 0


@pytest.mark.parametrize("cards,factors", [
    ([2, 2], [((0, 1), [1, 2, 3, 5])]),
    ([3, 5], [((1, 0), [F(i + 1, i + 2) for i in range(15)])]),
    ([2, 2], [((0, 1), [F(2) ** -4096, F(2) ** 4096, F(7, 10), F(7, 5)])]),
    ([2, 3], []),
    ([], []),
])
def test_binary_multivalued_extreme_logs_and_empty_interaction(cards, factors):
    compare(model(cards, factors))


def test_only_integer_conversion_at_final_accumulated_entries(monkeypatch):
    # Log enclosures and the independent legacy builder do not call this
    # module's F alias. Inspect the real Fraction construction boundary to
    # distinguish integer accumulation from a metadata-only implementation.
    M = model([2, 3], [((0, 1), [1, 2, 3, 5, 7, 11])] * 4)
    calls = []
    fraction = SI.F

    def traced(*args):
        calls.append(args)
        return fraction(*args)

    monkeypatch.setattr(SI, "F", traced)
    result = SI.build_interaction(M, CE.Budget(64 << 20), Clock())
    two_arg = [args for args in calls if len(args) == 2]
    # Per source: ki+kj advisory field means. Per canonical pair entry:
    # lower+upper outward endpoints. Two final width diagnostics.
    assert len(two_arg) == 4 * (2 + 3) + 2 * 6 + 2
    assert result["construction"]["centered_entries"] == 24


@pytest.mark.parametrize("bad", ["factor_zero", "factor_negative", "unary_zero", "arity"])
def test_same_support_and_arity_refusals(bad):
    M = mixed_model()
    if bad == "factor_zero":
        M.factors[0][1][0] = F(0)
    elif bad == "factor_negative":
        M.factors[0][1][0] = F(-1)
    elif bad == "unary_zero":
        M.psi[1][2] = F(0)
    else:
        M.factors.append(((0, 1, 2), [F(1)] * 12))
    kinds = []
    for build in (SW.build_interaction, SI.build_interaction):
        budget = CE.Budget(64 << 20)
        budget.charge(37, "caller incumbent")
        with pytest.raises(SW.RefusedSpectral) as caught:
            build(M, budget, Clock())
        kinds.append(caught.value.kind)
        assert budget.live == 37
    assert kinds[0] == kinds[1] == ("ARITY" if bad == "arity" else "HARD_ZERO")


def test_canonicalization_evidence_prior_weights_and_scalar_are_not_reinterpreted():
    source = dict(cards=[2, 3, 2], evidence={2: 1}, factors=[
        dict(scope=[0, 1], values=[F(x) for x in [1, 2, 3, 4, 5, 6]]),
        dict(scope=[1, 0], values=[F(x) for x in [2, 3, 5, 7, 11, 13]]),
        dict(scope=[2, 0], values=[F(x) for x in [2, 3, 17, 19]]),
        dict(scope=[0, 0], values=[F(x) for x in [3, 0, 0, 5]]),
        dict(scope=[], values=[F(7, 3)]),
    ])
    M = CE.canonicalize(source, Clock(), CE.Budget(64 << 20))
    before = (list(M.cards), [list(row) for row in M.psi],
              [(sc, list(vals)) for sc, vals in M.factors], M.scalar, dict(M.fixed_rows))
    compare(M)
    after = (M.cards, M.psi, M.factors, M.scalar, M.fixed_rows)
    assert before == after
    assert M.scalar != 1
    # Matrix construction does not issue a positive-mass or eligibility claim;
    # the unchanged runner must still honor canonical scalar-zero evidence.
    M.scalar, M.zero_mass = F(0), True
    result = compare(M)
    assert "positive_mass_witness" not in result
    assert "eligible" not in result


@pytest.mark.parametrize("fail_at", ["interval matrix", "exact pair accumulators", "rational-log cache chunk"])
def test_admission_failures_preserve_caller_charge(fail_at):
    class Budget(CE.Budget):
        def charge(self, amount, what):
            if fail_at in what:
                raise CE.Refused("MEMORY", "injected at " + what)
            return super().charge(amount, what)

    budget = Budget(64 << 20)
    budget.charge(53, "caller incumbent")
    with pytest.raises(CE.Refused) as caught:
        SI.build_interaction(mixed_model(), budget, Clock())
    assert caught.value.kind == "MEMORY"
    assert budget.live == 53


@pytest.mark.parametrize("external", [False, True])
@pytest.mark.parametrize("fail_at", ["factor 1", "witness: complete"])
def test_mid_construction_and_final_expiry_release_transaction_owned_work(external, fail_at):
    budget = CE.Budget(64 << 20)
    budget.charge(71, "caller incumbent")
    clock = Clock(fail_at)
    with pytest.raises(CE.Refused) as caught:
        if external:
            with RV.Txn(budget, clock, "caller") as txn:
                SI.build_interaction(mixed_model(), budget, clock, txn=txn)
        else:
            SI.build_interaction(mixed_model(), budget, clock)
    assert caught.value.kind == "DEADLINE"
    assert budget.peak > 71
    assert budget.live == 71


def test_supplied_transaction_retains_only_completed_matrix_until_transfer():
    budget, clock = CE.Budget(64 << 20), Clock()
    budget.charge(89, "caller incumbent")
    owner = RV.Owner(budget, "matrix consumer")
    with RV.Txn(budget, clock, "caller") as txn:
        result = SI.build_interaction(mixed_model(), budget, clock, txn=txn)
        assert budget.live == 89 + result["bytes"]
        assert result["token"].state == "TXN"
        txn.transfer(result["token"], owner)
    assert budget.live == 89 + owner.bytes
    result = None
    owner.close()
    assert owner.close() == 0
    assert budget.live == 89


def test_external_log_cache_remains_caller_owned():
    budget, clock = CE.Budget(64 << 20), Clock()
    cache = SW.LogCache(budget, clock)
    cache.get(F(3, 7))
    result = SI.build_interaction(mixed_model(), budget, clock, cache=cache)
    assert result["cache"]["entries"] == len(cache.map)
    assert budget.live == cache.owned > 0
    assert cache.map[F(3, 7)] == SW.log_enclosure(F(3, 7))
    cache.release()
    assert budget.live == 0


def test_existing_checked_spectral_proof_consumes_identical_matrix(monkeypatch):
    M = model([2, 3], [((0, 1), [F(1000 + i, 1000) for i in range(6)])])
    before_budget, after_budget = CE.Budget(64 << 20), CE.Budget(64 << 20)
    before = SW.certify(M, before_budget, Clock(), policy=SW.POLICY_REVISED)
    monkeypatch.setattr(SW, "build_interaction", SI.build_interaction)
    after = SW.certify(M, after_budget, Clock(), policy=SW.POLICY_REVISED)
    assert before["eligible"] is after["eligible"] is True
    for key in ("l", "u", "width", "width_exact", "m_exact", "g_exact", "gap_g",
                "proposal", "cache", "matrix_width_max", "log_width_max"):
        assert after[key] == before[key]
    for side in ("lower", "upper"):
        for key in ("ok", "min_pivot_lower", "failed_column", "max_factor_width"):
            assert after["proof"][side][key] == before["proof"][side][key]
    assert before_budget.live == before["retained_bytes"] > 0
    assert after_budget.live == after["retained_bytes"] > 0
    SW.release_retained(before, before_budget)
    SW.release_retained(after, after_budget)
    assert before_budget.live == after_budget.live == 0


def test_grid_contract_rejects_non_dyadic_custom_cache_and_cleans_up():
    class BadCache:
        def get(self, value):
            return F(1, 3), F(2, 3)

    budget = CE.Budget(64 << 20)
    budget.charge(97, "caller incumbent")
    with pytest.raises(SW.RefusedSpectral) as caught:
        SI.build_interaction(model([2, 2], [((0, 1), [1, 2, 3, 4])]),
                             budget, Clock(), cache=BadCache())
    assert caught.value.kind == "LOG_GRID"
    assert budget.live == 97
