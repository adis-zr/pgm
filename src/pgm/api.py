"""Supported automatic inference API. Backend and reference-policy flags are private."""
from .contracts import InferenceRequest, InferenceResult


def infer(model=None, *, request=None, budget=20.0, memory_mib=3072,
          epsilon="1/200", delta="1/1000000", seed=1, mode="auto", queries=None) -> InferenceResult:
    """Certified singleton marginals with automatic method selection.

    Specify the question, resource budget and permitted guarantee: ``mode`` is
    ``auto`` (PAC allowed), ``deterministic``, or ``exact``. The switchboard
    chooses the computation; callers never select a scheduling policy or backend.
    """
    if request is not None:
        if model is not None or type(request) is not InferenceRequest:
            raise TypeError("pass a public InferenceRequest or a model path")
    else:
        if model is None:
            raise TypeError("a model path is required")
        request = InferenceRequest(model, budget, memory_mib, epsilon, delta, seed, mode, queries)
    from .switchboard import solve
    return solve(request)
