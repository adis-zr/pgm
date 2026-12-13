"""Checked original-joint response estimator. See documentation/certified_fields.

The worker controls the absolute cutoff, including burn, OS randomness,
all-site recovery and witness transport. No field parameters survive a call.
"""
import base64
from fractions import Fraction as F
from hashlib import sha256
from io import BytesIO
import math
import time
import zlib

import numpy as np

from pgm.algorithms.fields import native, spectral
from pgm.planning.fields import CLOCK
from pgm.runtime.progress import phase

GRID = 1 << 40


def _poll(deadline, stage):
    if not time.monotonic() < deadline:
        raise TimeoutError("joint field " + stage)


def folded(bound, deadline):
    """Slice once in source order, orient by original id and combine exactly."""
    tabs = {}
    for factor in bound.model["factors"]:
        _poll(deadline, "source folding")
        scope, values = factor["scope"], factor["values"]
        if len(scope) > 2 or min(values) <= 0:
            raise ValueError("requires strictly positive unary, pair and constant factors")
        left = tuple(i for i in scope if i not in bound.evidence)
        # All constants and observed-only factors have strictly positive mass.
        if not left:
            continue
        table = np.asarray(values, dtype=object).reshape((4,)*len(scope))
        table = table[tuple(bound.evidence.get(i, slice(None)) for i in scope)]
        key = tuple(sorted(left))
        if left != key:
            table = table.T
        if key in tabs:
            table = tabs[key] * table
        if any(max(x.numerator.bit_length(), x.denominator.bit_length()) > 2048
               for x in table.flat):
            raise ValueError("folded coefficient bit limit")
        tabs[key] = table
    return tabs


def _balanced(bounds):
    """Exact simplex projection, then minimax dyadic point in the projected box."""
    lower, upper = zip(*bounds)
    if not (all(0 <= a <= b <= GRID for a, b in bounds)
            and sum(lower) <= GRID <= sum(upper)):
        raise ValueError("empty joint-field probability box")
    lo = [max(a, GRID - sum(upper) + b) for a, b in bounds]
    hi = [min(b, GRID - sum(lower) + a) for a, b in bounds]

    def box(e):
        return ([max(a, b-e) for a, b in zip(lo, hi)],
                [min(b, a+e) for a, b in zip(lo, hi)])

    low, high = 0, max(b-a for a, b in zip(lo, hi))
    while low < high:
        trial = (low+high)//2
        left, right = box(trial)
        if all(a <= b for a, b in zip(left, right)) and sum(left) <= GRID <= sum(right):
            high = trial
        else:
            low = trial+1
    p, right = box(low)
    deficit = GRID-sum(p)
    for a in range(4):
        step = min(deficit, right[a]-p[a])
        p[a] += step
        deficit -= step
    if deficit or any(not (a <= x <= b and max(b-x, x-a) <= low)
                      for x, a, b in zip(p, lo, hi)):
        raise ValueError("joint-field rounding inconsistency")
    return lo, hi, p, low


def score(ticks, count, eta, ell, h, sites):
    """Invert upward-rounded reciprocal sums in integer grid units."""
    if (count not in CLOCK or not 0 < eta <= 1 or ell <= 0
            or ticks.shape != (len(sites), 4, 2) or ticks.dtype != np.uint64
            or not 0 < int(ticks.min()) <= int(ticks.max()) <= count*(5*native.Q+2)):
        raise ValueError("joint-field statistic domain")
    numerator = (count - F(ell)/eta) * native.Q * GRID
    if numerator <= 0:
        return None
    lows, highs, points, radius = [], [], {}, 0
    for s, site in enumerate(sites):
        box = []
        for a in range(4):
            # Both the quarter shift and every support coefficient divide GRID.
            shift = GRID//4 + int(h[s, a])*(GRID//native.COEF)
            endpoints = [max(0, numerator.numerator //
                             (numerator.denominator * int(v)) - shift)
                         for v in ticks[s, a]]
            box.append((endpoints[0], GRID-endpoints[1]))
        lo, hi, p, r = _balanced(box)
        points[str(site)] = p
        lows.append(lo)
        highs.append(hi)
        radius = max(radius, r)
    return dict(points_ticks=points, radius_ticks=radius, lower_ticks=lows, upper_ticks=highs)


def _pack(**arrays):
    stream = BytesIO()
    if "coefficients" in arrays:
        np.save(stream, arrays["coefficients"], allow_pickle=False)
    else:
        np.savez(stream, **arrays)
    return base64.b64encode(zlib.compress(stream.getvalue(), level=1)).decode("ascii")


def _observe(chain, spec, record, h, deadline):
    burn, stride, sites = record["burn"], spec["stride"], spec["sites"]
    phase("field.burn")
    remaining = burn
    while remaining:
        _poll(deadline, "burn")
        steps = min(60_000, remaining)
        chain.run(steps, False)
        remaining -= steps
        record["burn_completed"] = burn-remaining
    phase("field.sample")
    done = 0
    eta = F(record["eta"])
    for count in spec["checkpoints"]:
        while done < count:
            _poll(deadline, "sampling")
            batch = min(128, count-done)
            chain.run(stride, True, batch)
            done += batch
            record["observations"] = done
        ticks = chain.sums()
        record.setdefault("tick_history", []).append([count, ticks.tolist()])
        data = score(ticks, count, eta, spec["ell"], h, sites)
        worst = data["radius_ticks"] if data else GRID
        record["history"].append([count, worst])
        if data and F(worst, GRID) <= F(spec["epsilon"]):
            record["reciprocal_sum_ticks"] = ticks.tolist()
            record["radius_ticks"] = worst
            return data
    raise ValueError("joint-field observation grid exhausted")


def _compute(bound, problem, spec, deadline, record):
    start = time.monotonic()
    free, sites = spec["free"], spec["sites"]
    n = len(free)
    phase("field.coefficients")
    tabs = folded(bound, deadline)
    u, pairs, c, h, B = native.arrays(bound.cards, free, tabs, sites, deadline=deadline)
    record.update(B=B, coefficient_sha256=sha256(c.tobytes()).hexdigest(),
                  padding_ticks=h.tolist(), history=[], point_scale=GRID)
    at = time.monotonic()
    phase("field.spectral")
    m, proof, witness, stats = spectral.construct(bound.cards, free, tabs, deadline=deadline)
    if not 0 < m <= 1 or F(proof["m"]) != m:
        raise ValueError("invalid checked gap")
    g = m/n
    scaled = spec["stride"]*g
    eta = scaled/(1+scaled)
    burn = math.ceil((F(347, 1000)*B+spec["burn_exponent"])/g)
    record.update(margin_m=str(m), proof=proof, gap_method="rowgeom",
                  groups=[[i] for i in free], spectral_work=stats,
                  eta=str(eta), burn=burn)
    if spec["ell"] >= eta * CLOCK[-1]:
        raise ValueError("no positive confidence numerator within reporting clock")
    _poll(deadline, "native setup")
    chain = native.Chain(u, pairs, c, h, sites, free)
    before_sampling = time.monotonic()
    try:
        build = chain.metadata
        record.update(native_build=build, binary_sha256=build["binary_sha256"],
                      random_source=("Linux " if build["platform"] == "linux" else "macOS ")
                      + build["random_source"] + ", independent uniform bits, request seed unused")
        data = _observe(chain, spec, record, h, deadline)
    finally:
        record["random_uint64_consumed"] = chain.words_used()
        chain.close()
    updates = burn + spec["stride"]*record["observations"]
    if record["random_uint64_consumed"] < updates:
        raise ValueError("joint-field entropy accounting")
    phase("field.recovery")
    recovery = time.monotonic()
    _poll(deadline, "proof transport")
    record.update(updates=updates, gram_b64=_pack(**witness), coefficients_b64=_pack(coefficients=c))
    # The certified internal four-label family is wider than a partial query.
    # Keep sufficient statistics for replay, never expose unrequested points.
    wanted = set(problem.requested_coordinates)
    rows = []
    for j, site in enumerate(sites):
        for a, value in enumerate(data["points_ticks"][str(site)]):
            if (site, a) in wanted:
                rows.append(dict(variable=site, state=a, guarantee="PAC",
                                 lo=str(F(data["lower_ticks"][j][a], GRID)),
                                 hi=str(F(data["upper_ticks"][j][a], GRID)),
                                 point=str(F(value, GRID))))
    if len(rows) != sum(v not in bound.evidence for v, _ in wanted):
        raise ValueError("joint-field original inventory mismatch")
    _poll(deadline, "recovery")
    record["phase_seconds"] = dict(folding_and_coefficients=at-start,
        gap_and_setup=before_sampling-at, burn_integration_inversion=recovery-before_sampling,
        recovery_transport=time.monotonic()-recovery)
    return rows


def solve(bound, problem, instruction, deadline):
    """Only reached after validation of the independently rebuilt instruction."""
    start = time.monotonic()
    record = dict(instruction, status="REFUSE", method_id="joint-field-innovation-v1",
                  problem_fingerprint=problem.fingerprint)
    result = dict(binding=bound.binding, mechanism={"joint_field": record},
                  positive_mass_witness=False, answers=[], outcome="FIELD_REFUSED")
    try:
        rows = _compute(bound, problem, instruction, deadline, record)
    except (ValueError, ArithmeticError, TimeoutError, MemoryError, OSError) as exc:
        kind = ("DEADLINE" if isinstance(exc, TimeoutError) else
                "MEMORY" if isinstance(exc, MemoryError) else "FIELD_REFUSED")
        record.update(refusal_kind=kind, reason=str(exc)[:240])
    else:
        result.update(outcome="COMPLETE", positive_mass_witness=True, answers=rows)
        record["status"] = "CERTIFIED"
    record["total_inside_s"] = time.monotonic()-start
    return result
