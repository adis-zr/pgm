"""Frozen finite-panel performance inference; no inference-engine dependencies.

The statistical assumptions concern independent paired benchmark replications,
not the correctness probability of any PGM answer.  See STATISTICS.md.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal, localcontext
from fractions import Fraction
import math
from numbers import Real


NI_ALPHA = 0.00375
BENEFIT_ALPHA = 0.01
NI_MARGINS = {
    "completion": -0.02,
    "coordinate_coverage": -0.02,
    "complete_variable_coverage": -0.02,
    "time_utility": -0.05,
}
BENEFIT_THRESHOLDS = {"completion": 0.02, "time_utility": 0.05}
EXPECTED_PAIR_COUNTS = {"all_marginal": 488, "query": 480, "benefit": 400}
METHOD = "paired-bounded-kl-gain-loss-v1"


def _number(value, name, lower=None, upper=None):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a finite real number")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be a finite real number")
    if lower is not None and result < lower:
        raise ValueError(f"{name} is below {lower}")
    if upper is not None and result > upper:
        raise ValueError(f"{name} is above {upper}")
    return result


def _count(n):
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ValueError("n must be a positive integer")
    return n


def _alpha(alpha, name):
    value = _number(alpha, name)
    if not 0 < value < 1:
        raise ValueError(f"{name} must lie strictly between zero and one")
    return value


def _outward(value, direction, lower=0.0, upper=1.0):
    """Convert a high-precision bracketing endpoint outwards to binary64."""
    return min(upper, max(lower, math.nextafter(float(value), direction)))


def _decimal_fraction(value):
    return Decimal(value.numerator) / Decimal(value.denominator)


def _kl(x, p):
    if x == 0:
        return -(1 - p).ln()
    if x == 1:
        return -p.ln()
    return x * (x / p).ln() + (1 - x) * ((1 - x) / (1 - p)).ln()


def _kl_bounds_fraction(mean, n, tail_alpha):
    # Decimal arithmetic makes the binary64 endpoint rounding negligible to
    # the root bracketing; nextafter still widens every returned endpoint.
    with localcontext() as context:
        context.prec = 90
        x = _decimal_fraction(mean)
        threshold = -Decimal.from_float(tail_alpha).ln() / n
        if x == 0:
            lo = Decimal(0)
        elif x == 1:
            lo = (-threshold).exp()
        else:
            left, right = Decimal(0), x
            for _ in range(280):
                midpoint = (left + right) / 2
                if _kl(x, midpoint) > threshold:
                    left = midpoint
                else:
                    right = midpoint
            lo = left
        if x == 1:
            hi = Decimal(1)
        elif x == 0:
            hi = 1 - (-threshold).exp()
        else:
            left, right = x, Decimal(1)
            for _ in range(280):
                midpoint = (left + right) / 2
                if _kl(x, midpoint) > threshold:
                    right = midpoint
                else:
                    left = midpoint
            hi = right
        return {
            "lower": _outward(lo, -math.inf),
            "upper": _outward(hi, math.inf),
        }


def kl_bounds(mean, n, tail_alpha):
    """One lower and one upper KL-Chernoff bound, each at tail_alpha.

    ``mean`` is the observed mean of n independent [0, 1] observations;
    they need not have identical distributions.  Each endpoint has its own
    one-sided error allocation.  An observed zero has a positive upper bound.
    """
    x = _number(mean, "mean", 0, 1)
    return _kl_bounds_fraction(Fraction.from_float(x), _count(n), _alpha(tail_alpha, "tail_alpha"))


# The compact spelling is retained as an explicit public alias for the brief.
klbounds = kl_bounds


def paired_differences(baseline, candidate, *, higher_is_better=True):
    """Match bounded metrics by pair identifier; reject missing/extra arms.

    The analyzer remains responsible for binding identifiers to source,
    contract and seed.  Positional zip/truncation is intentionally forbidden.
    """
    if not isinstance(baseline, Mapping) or not isinstance(candidate, Mapping):
        raise ValueError("paired inputs must be mappings indexed by pair identifier")
    if not baseline or set(baseline) != set(candidate):
        raise ValueError("paired inputs must have the same nonempty identifier set")
    if not isinstance(higher_is_better, bool):
        raise ValueError("higher_is_better must be bool")
    result = []
    for key, old in baseline.items():
        old = _number(old, "baseline metric", 0, 1)
        new = _number(candidate[key], "candidate metric", 0, 1)
        result.append(new - old if higher_is_better else old - new)
    return result


def paired_metric_interval(deltas, hypothesis_alpha, two_sided=True):
    """Bound mean candidate benefit using positive and negative paired parts.

    For two-sided intervals four one-sided bounds share hypothesis_alpha;
    for one-sided benefit tests only gain-lower and loss-upper share it.
    Individual paired deltas must lie in [-1, 1].  Source pairing must be
    checked upstream or with paired_differences, never inferred from position.
    """
    if isinstance(deltas, (str, bytes, Mapping)) or not isinstance(deltas, Sequence):
        raise ValueError("deltas must be a nonempty sequence of paired differences")
    if not deltas:
        raise ValueError("deltas must be a nonempty sequence")
    if not isinstance(two_sided, bool):
        raise ValueError("two_sided must be bool")
    alpha = _alpha(hypothesis_alpha, "hypothesis_alpha")
    values = [Fraction.from_float(_number(value, "delta", -1, 1)) for value in deltas]
    n = len(values)
    gain_mean = sum((max(value, 0) for value in values), Fraction()) / n
    loss_mean = sum((max(-value, 0) for value in values), Fraction()) / n
    tail_alpha = alpha / (4 if two_sided else 2)
    gains = _kl_bounds_fraction(gain_mean, n, tail_alpha)
    losses = _kl_bounds_fraction(loss_mean, n, tail_alpha)
    lower = max(-1.0, math.nextafter(gains["lower"] - losses["upper"], -math.inf))
    upper = min(1.0, math.nextafter(gains["upper"] - losses["lower"], math.inf)) if two_sided else None
    # Do not expose unbudgeted opposite endpoints as if they were allocated.
    if not two_sided:
        gains["upper"] = None
        losses["lower"] = None
    return {
        "method": METHOD,
        "n": n,
        "mean": float(gain_mean - loss_mean),
        "lower": lower,
        "upper": upper,
        "gain_mean": float(gain_mean),
        "loss_mean": float(loss_mean),
        "gain_bounds": gains,
        "loss_bounds": losses,
        "hypothesis_alpha": alpha,
        "tail_alpha": tail_alpha,
        "two_sided": two_sided,
    }


def _checked_interval(record, n, alpha, two_sided):
    if not isinstance(record, Mapping):
        raise ValueError("interval must be a mapping")
    if record.get("method") != METHOD or record.get("n") != n:
        raise ValueError("interval method or pair count differs from the frozen protocol")
    if record.get("hypothesis_alpha") != alpha or record.get("two_sided") is not two_sided:
        raise ValueError("interval alpha or sidedness differs from the frozen protocol")
    if record.get("tail_alpha") != alpha / (4 if two_sided else 2):
        raise ValueError("interval tail allocation differs from the frozen protocol")
    mean = _number(record.get("mean"), "interval mean", -1, 1)
    lower = _number(record.get("lower"), "interval lower", -1, 1)
    if lower > mean:
        raise ValueError("interval lower exceeds its observed mean")
    if two_sided:
        upper = _number(record.get("upper"), "interval upper", -1, 1)
        if upper < mean:
            raise ValueError("interval upper is below its observed mean")
    elif record.get("upper") is not None:
        raise ValueError("one-sided interval must not claim an upper confidence bound")
    return record


def classify_performance(noninferiority, benefits):
    """Apply the prospectively frozen eight NI and two OR-benefit gates.

    PASS is statistical performance eligibility only.  All validity gates and
    platform qualification remain separate, mandatory integration decisions.
    """
    expected = {f"{cohort}.{metric}" for cohort in ("all_marginal", "query") for metric in NI_MARGINS}
    if not isinstance(noninferiority, Mapping) or set(noninferiority) != expected:
        raise ValueError("exactly the eight frozen noninferiority hypotheses are required")
    if not isinstance(benefits, Mapping) or set(benefits) != set(BENEFIT_THRESHOLDS):
        raise ValueError("exactly the two frozen benefit hypotheses are required")
    ni_results = {}
    for key in sorted(expected):
        cohort, metric = key.split(".")
        interval = _checked_interval(noninferiority[key], EXPECTED_PAIR_COUNTS[cohort], NI_ALPHA, True)
        margin = NI_MARGINS[metric]
        ni_results[key] = {
            "margin": margin,
            "noninferior": interval["lower"] >= margin,
            "confident_degradation": interval["upper"] < margin,
        }
    benefit_results = {}
    for metric, threshold in BENEFIT_THRESHOLDS.items():
        interval = _checked_interval(benefits[metric], EXPECTED_PAIR_COUNTS["benefit"], BENEFIT_ALPHA, False)
        benefit_results[metric] = {
            "material_threshold": threshold,
            "positive_lower_bound": interval["lower"] > 0,
            "material_point_gain": interval["mean"] >= threshold,
            "supported": interval["lower"] > 0 and interval["mean"] >= threshold,
        }
    all_ni = all(value["noninferior"] for value in ni_results.values())
    any_benefit = any(value["supported"] for value in benefit_results.values())
    degraded = any(value["confident_degradation"] for value in ni_results.values())
    decision = "DEGRADED" if degraded else "PASS" if all_ni and any_benefit else "INCONCLUSIVE"
    return {
        "decision": decision,
        "noninferiority": ni_results,
        "benefit": benefit_results,
        "all_noninferiority": all_ni,
        "any_material_benefit": any_benefit,
        "family_alpha": 0.05,
        "claim_scope": "finite fixed exposed panels; independent paired replications assumed",
        "integration_authorized": False,
    }
