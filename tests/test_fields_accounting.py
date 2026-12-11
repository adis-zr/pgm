"""Prospective allocation, harmonic inversion and refusal/continuation controls."""
from dataclasses import replace
from fractions import Fraction as F
import math
import time

import numpy as np
import pytest

from pgm.algorithms.fields import native, solver
from pgm.backends import response
from pgm.backends.base import AdapterContext
from pgm.model.uai import load_bound
from pgm.planning import fields
from pgm.planning.problem import QueryProblem
from pgm.policies import automatic


@pytest.mark.parametrize("delta", [F(1, 10**6), F(3, 17), F(1, 10**52)])
def test_risk_from_one_site_to_maximum(delta):
    # Independent rational Taylor lower bounds, also check ln(2)/2 < .347.
    exp = lambda x: sum(x**i / math.factorial(i) for i in range(13))
    assert exp(F(694, 1000)) > 2
    for k in range(1, 129):
        r = fields.risk(delta / 8, k)
        assert r["tail_events"] == 4*k*2*16
        bound = 1/(2 * exp(F(1))**r["burn_exponent"]) + 128*k/exp(F(1))**r["ell"]
        assert bound <= delta/8
        assert bound + delta/8 + delta * (automatic.RISK_SHARES["block"] +
                                             automatic.RISK_SHARES["quotient"]) <= delta
        if delta == F(1, 10**6) and k in (1, 64, 128):
            assert (r["burn_exponent"], r["ell"]) == (18, {1:21, 64:25, 128:26}[k])


def test_zero_and_unbounded_exponents_refuse():
    for delta in (F(0), F(1, 2**1000)):
        with pytest.raises(ValueError):
            fields.risk(delta, 1)


def test_reciprocal_conservative_direction_and_signed_support():
    n, eta, ell = 4096, F(3, 7), 24
    ticks = np.zeros((1, 4, 2), np.uint64)
    truth = [F(x, 10) for x in [1, 2, 3, 4]]
    h = np.full((1, 4), native.COEF//2, dtype=np.int64)
    for a, p in enumerate(truth):
        for j, v in enumerate((p, 1-p)):
            # Alternate between signed observations on both sides of v.
            ticks[0, a, j] = sum((n//2) * math.ceil(native.Q/(v + t + F(3, 4)))
                                  for t in (F(-1, 8), F(1, 8)))
    data = solver.score(ticks, n, eta, ell, h, [5])
    assert sum(data["points_ticks"]["5"]) == solver.GRID
    for a, p in enumerate(truth):
        l, u = data["lower_ticks"][0][a], data["upper_ticks"][0][a]
        assert l <= solver.GRID*p <= u
        x = data["points_ticks"]["5"][a]
        assert max(u-x, x-l) <= data["radius_ticks"]
    ticks[0, 3, 1] = 0
    with pytest.raises(ValueError, match="statistic"):
        solver.score(ticks, n, eta, ell, h, [5])


def fixture(tmp_path, ratio=1):
    path = tmp_path / "model.uai"
    path.write_text("MARKOV 2 4 4 1 2 0 1 16 " + str(ratio) + " 1"*15)
    bound = load_bound(path)
    problem = QueryProblem.from_bound(bound, queries=((1, 2),), epsilon=F(1, 100),
        request_delta=F(1, 10**6), mode="auto", seed=101, memory_bytes=512 << 20,
        deadline=time.monotonic()+5)
    return bound, problem


@pytest.mark.parametrize("ratio,reason", [(0, "positive"), (4, "non-weak"), (17, "range")])
def test_method_refusal_preserves_separate_legacy_risk(tmp_path, monkeypatch, ratio, reason):
    bound, problem = fixture(tmp_path, ratio)
    spec = fields.instruction(problem)
    ctx = AdapterContext(deadline=time.monotonic()+5, mode="auto",
        epsilon=problem.epsilon, delta=problem.request_delta/4, seed=problem.seed,
        memory_bytes=problem.memory_bytes, queries=problem.queries, problem=problem,
        policy="automatic", request_delta=problem.request_delta, configuration={"joint_field": spec})
    def fallback(b, p, c, delta):
        assert b is bound and p == problem and c == ctx
        assert delta + F(spec["allocated_delta"]) == c.delta
        return dict(outcome="LEGACY", mechanism={})
    monkeypatch.setattr(response, "_legacy", fallback)
    result = response.run(bound, ctx)
    assert result["outcome"] == "LEGACY"
    assert reason in result["mechanism"]["joint_field"]["reason"]
    with pytest.raises(response.AdapterRefused, match="suballocation"):
        response.run(bound, replace(ctx, delta=ctx.delta*2))


@pytest.mark.parametrize("stage", ["source folding", "burn", "sampling", "proof transport", "recovery"])
def test_stage_cutoff_withholds_rows_and_closes_chain(tmp_path, monkeypatch, stage):
    bound, problem = fixture(tmp_path)
    native.build()
    live = []
    close = native.Chain.close
    def observed_close(chain):
        close(chain)
        live.append(chain.handle)
    monkeypatch.setattr(native.Chain, "close", observed_close)
    poll = solver._poll
    monkeypatch.setattr(solver, "_poll", lambda deadline, where:
                        poll(-1 if where == stage else deadline, where))
    out = solver.solve(bound, problem, fields.instruction(problem), time.monotonic()+5)
    assert not out["answers"] and not out["positive_mass_witness"]
    assert out["mechanism"]["joint_field"]["refusal_kind"] == "DEADLINE"
    assert live == ([] if stage == "source folding" else [None])


def test_keep_easy_and_short_requests(tmp_path):
    _, p = fixture(tmp_path)
    first = [dict(backend="response")]
    meta = dict(max_cardinality=4, hard_zero_entries=0)
    request = type("Request", (), {"policy":"automatic", "mode":"auto"})
    assert fields.select(meta, p, request, first, deadline=time.monotonic()+0.1) == first
    assert "forecast" in meta["joint_field"]["reason"]
    easy = [dict(backend="structural"), *first]
    assert fields.select(meta, p, request, easy, deadline=time.monotonic()+10) == easy
    for invalid in [replace(p, cards=(3, 4)), replace(p, memory_bytes=1),
                    replace(p, scopes=((0, 1, 2),)), replace(p, mode="exact")]:
        with pytest.raises(ValueError):
            fields.instruction(invalid)
