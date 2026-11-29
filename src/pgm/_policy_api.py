"""Private reference-policy adapter for tests and historical comparisons.

This is not a supported user API. Production calls go through pgm.infer.
Reference policies share the same resource and publication boundaries.
"""
from dataclasses import dataclass
from .contracts import InferenceRequest as PublicRequest, InferenceResult


@dataclass(frozen=True)
class InferenceRequest(PublicRequest):
    policy: str = "accepted"

    def __post_init__(self):
        super().__post_init__()
        from .policies import names
        if self.policy not in names():
            raise ValueError("policy must be one of %s" % (", ".join(names()),))


def infer(model=None, *, request=None, budget=20.0, memory_mib=3072,
          epsilon="1/200", delta="1/1000000", seed=1, mode="auto", queries=None,
          policy="accepted") -> InferenceResult:
    if request is not None:
        if model is not None or type(request) is not InferenceRequest:
            raise TypeError("pass a private policy InferenceRequest or a model path")
    else:
        if model is None:
            raise TypeError("a model path is required")
        request = InferenceRequest(model, budget, memory_mib, epsilon, delta, seed, mode, queries, policy)
    from .switchboard import solve
    return solve(request)
