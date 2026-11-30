"""Prospective performance gates; deterministic, no inference or timing runs."""
from copy import deepcopy
from decimal import Decimal, localcontext
import math
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks" / "external"))
import performance_statistics9 as stats


def _ni(value=0.0):
    return {
        f"{cohort}.{metric}": stats.paired_metric_interval([value] * count, stats.NI_ALPHA)
        for cohort, count in [("all_marginal", 488), ("query", 480)]
        for metric in stats.NI_MARGINS
    }


def _benefits(value=0.0):
    return {metric: stats.paired_metric_interval([value] * 400, stats.BENEFIT_ALPHA, False)
            for metric in stats.BENEFIT_THRESHOLDS}


def test_zero_events_have_nonzero_interval_and_known_boundary():
    interval = stats.paired_metric_interval([0.0] * 480, stats.NI_ALPHA)
    assert interval["lower"] < -0.014 < 0.014 < interval["upper"]
    assert interval["lower"] >= -0.02
    assert interval["gain_bounds"]["upper"] > 0
    with localcontext() as context:
        context.prec = 80
        exact = 1 - (Decimal.from_float(stats.NI_ALPHA / 4).ln() / 480).exp()
    assert Decimal.from_float(interval["upper"]) >= exact
    assert Decimal.from_float(-interval["lower"]) >= exact


def test_known_bernoulli_boundaries_round_outward():
    with localcontext() as context:
        context.prec = 80
        exact = Decimal.from_float(0.025) ** (Decimal(1) / 100)
    zero = stats.klbounds(0, 100, 0.025)
    one = stats.kl_bounds(1, 100, 0.025)
    assert zero["lower"] == 0 and one["upper"] == 1
    assert Decimal.from_float(one["lower"]) <= exact
    assert Decimal.from_float(zero["upper"]) >= 1 - exact
    assert one["lower"] == pytest.approx(0.9637833073548235)


def test_interior_endpoints_bracket_kl_roots_conservatively():
    for mean in [0.01, 0.25, 0.5, 0.99]:
        bounds = stats.kl_bounds(mean, 480, 0.001)
        with localcontext() as context:
            context.prec = 80
            x = Decimal.from_float(mean)
            target = -Decimal.from_float(0.001).ln() / 480
            for value in bounds.values():
                p = Decimal.from_float(value)
                divergence = x * (x / p).ln() + (1 - x) * ((1 - x) / (1 - p)).ln()
                assert divergence >= target


def test_interval_monotonicity_with_sample_size_and_alpha():
    ordinary = stats.kl_bounds(0.3, 100, 0.01)
    more = stats.kl_bounds(0.3, 200, 0.01)
    conservative = stats.kl_bounds(0.3, 100, 0.001)
    assert conservative["lower"] < ordinary["lower"] < more["lower"] < 0.3
    assert 0.3 < more["upper"] < ordinary["upper"] < conservative["upper"]


def test_paired_reordering_and_sign_symmetry():
    values = [0.0, 1.0, -0.3, 0.5, -1.0] * 20
    interval = stats.paired_metric_interval(values, 0.05)
    assert interval == stats.paired_metric_interval(list(reversed(values)), 0.05)
    opposite = stats.paired_metric_interval([-x for x in values], 0.05)
    assert opposite["mean"] == -interval["mean"]
    assert opposite["lower"] == -interval["upper"]
    assert opposite["upper"] == -interval["lower"]


def test_increasing_benefit_moves_interval_right():
    lower = stats.paired_metric_interval([-1.0] * 20 + [0.0] * 380, 0.01)
    equal = stats.paired_metric_interval([0.0] * 400, 0.01)
    better = stats.paired_metric_interval([1.0] * 20 + [0.0] * 380, 0.01)
    assert lower["mean"] < equal["mean"] < better["mean"]
    assert lower["lower"] < equal["lower"] < better["lower"]
    assert lower["upper"] < equal["upper"] < better["upper"]


def test_one_sided_uses_only_two_allocated_endpoints():
    result = stats.paired_metric_interval([0.1] * 400, stats.BENEFIT_ALPHA, False)
    assert result["tail_alpha"] == 0.005
    assert result["upper"] is None
    assert result["gain_bounds"]["upper"] is None
    assert result["loss_bounds"]["lower"] is None
    assert result["lower"] > 0


@pytest.mark.parametrize("mean,n,alpha", [
    (float("nan"), 10, 0.05), (float("inf"), 10, 0.05),
    (-0.1, 10, 0.05), (1.1, 10, 0.05), (True, 10, 0.05),
    (0.5, 0, 0.05), (0.5, -1, 0.05), (0.5, True, 0.05),
    (0.5, 10.0, 0.05), (0.5, 10, 0), (0.5, 10, 1),
    (0.5, 10, float("nan")), ("0.5", 10, 0.05),
])
def test_malformed_kl_inputs_fail(mean, n, alpha):
    with pytest.raises(ValueError):
        stats.kl_bounds(mean, n, alpha)


@pytest.mark.parametrize("values", [[], "0", {}, [None], [True], [float("nan")], [float("inf")], [-1.01], [1.01]])
def test_malformed_deltas_fail(values):
    with pytest.raises(ValueError):
        stats.paired_metric_interval(values, 0.05)


def test_pair_keys_are_matched_not_positionally_zipped():
    old = {"a": 0.1, "b": 0.7}
    new = {"b": 0.9, "a": 0.2}
    assert stats.paired_differences(old, new) == pytest.approx([0.1, 0.2])
    assert stats.paired_differences(old, new, higher_is_better=False) == pytest.approx([-0.1, -0.2])
    for candidate in [{"a": 0.2}, {"a": 0.2, "b": 0.9, "c": 0.0}, {"a": 0.2, "c": 0.9}]:
        with pytest.raises(ValueError):
            stats.paired_differences(old, candidate)
    with pytest.raises(ValueError):
        stats.paired_differences([0.1], [0.1])
    with pytest.raises(ValueError):
        stats.paired_differences({}, {})
    with pytest.raises(ValueError):
        stats.paired_differences({"a": 0.0}, {"a": float("nan")})


def test_frozen_family_alpha_allocation():
    assert 8 * stats.NI_ALPHA + 2 * stats.BENEFIT_ALPHA == 0.05
    assert sum(stats.EXPECTED_PAIR_COUNTS[x] for x in ["all_marginal", "query"]) == 968


def test_perfect_ties_are_not_claimed_to_be_improvement():
    result = stats.classify_performance(_ni(), _benefits())
    assert result["decision"] == "INCONCLUSIVE"
    assert result["all_noninferiority"]
    assert not result["any_material_benefit"]
    assert not result["integration_authorized"]


def test_one_loss_is_uncertain_not_automatically_confident_degradation():
    ni = _ni()
    ni["all_marginal.completion"] = stats.paired_metric_interval([-1.0] + [0.0] * 487, stats.NI_ALPHA)
    result = stats.classify_performance(ni, _benefits(0.1))
    assert result["decision"] == "INCONCLUSIVE"
    assert not result["noninferiority"]["all_marginal.completion"]["confident_degradation"]


def test_confident_degradation_is_distinct_from_inconclusive():
    ni = _ni()
    ni["query.completion"] = stats.paired_metric_interval([-1.0] * 100 + [0.0] * 380, stats.NI_ALPHA)
    assert stats.classify_performance(ni, _benefits(0.1))["decision"] == "DEGRADED"
    ni["query.completion"] = stats.paired_metric_interval([-1.0] * 10 + [0.0] * 470, stats.NI_ALPHA)
    result = stats.classify_performance(ni, _benefits(0.1))
    assert result["decision"] == "INCONCLUSIVE"
    assert not result["all_noninferiority"]


def test_benefit_or_requires_both_positive_bound_and_material_point():
    benefits = _benefits()
    benefits["completion"] = stats.paired_metric_interval([1.0] * 40 + [0.0] * 360, stats.BENEFIT_ALPHA, False)
    assert stats.classify_performance(_ni(), benefits)["decision"] == "PASS"
    # An arbitrarily precise small improvement still misses the declared
    # material threshold.  A positive point estimate alone is also not proof.
    benefits = _benefits(0.01)
    result = stats.classify_performance(_ni(), benefits)
    assert result["decision"] == "INCONCLUSIVE"
    assert not result["benefit"]["completion"]["material_point_gain"]


def test_classifier_refuses_missing_hypotheses_or_wrong_allocations():
    ni, benefits = _ni(), _benefits()
    for field, value in [("n", 479), ("hypothesis_alpha", 0.05), ("tail_alpha", 0.01),
                         ("two_sided", False), ("method", "bootstrap"), ("lower", float("nan"))]:
        bad = deepcopy(ni)
        bad["query.completion"][field] = value
        with pytest.raises(ValueError):
            stats.classify_performance(bad, benefits)
    bad = deepcopy(ni)
    del bad["query.completion"]
    with pytest.raises(ValueError):
        stats.classify_performance(bad, benefits)
    bad = deepcopy(benefits)
    bad["new_unbudgeted_test"] = bad["completion"]
    with pytest.raises(ValueError):
        stats.classify_performance(ni, bad)


def test_nonidentical_means_obey_bernoulli_mgf_majorant():
    # Independent Bernoulli variables with unequal means are a directly
    # enumerable special case of the heterogeneous bounded-mean proof.
    means = [0.0, 0.1, 0.3, 0.8, 1.0]
    average = math.fsum(means) / len(means)
    for lam in [-4.0, -0.25, 0.5, 3.0]:
        product = math.prod(1 - mean + mean * math.exp(lam) for mean in means)
        majorant = (1 - average + average * math.exp(lam)) ** len(means)
        assert product <= majorant
