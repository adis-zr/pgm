"""Shared adapter context (explicit inputs, no module globals) and the cooperative memory ceiling policy."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F
import time
from typing import TYPE_CHECKING

from ..validation.publication import AdapterRefused

if TYPE_CHECKING:
    from ..planning.problem import QueryProblem


@dataclass(frozen=True)
class AdapterContext:
    deadline: float          # absolute monotonic attempt deadline (set by the controller; never reset here)
    epsilon: F
    delta: F                 # this attempt's prospective PAC allowance (the policy's share; zero when not PAC)
    seed: int
    memory_bytes: int
    mode: str                # auto | deterministic | exact (the permitted guarantee)
    structural_route: str = "auto"
    configuration: dict | None = None
    policy: str | None = None
    queries: tuple[tuple[int, int], ...] | None = None  # original coordinates; None means the full nonobserved inventory
    problem: QueryProblem | None = None  # independently reconstructed by the worker
    request_delta: F | None = None  # total request allowance, distinct from this attempt's share
    compute_deadline: float | None = None  # structural numerical boundary; deadline still owns worker return

    def remaining(self) -> float:
        return remaining(self.deadline)

    def bound_problem(self, bound):
        """Use the common problem; direct adapter callers cross the same boundary.

        This compatibility entry does not reinterpret the model or reduce its
        factors. Public workers supply the already admitted immutable object.
        """
        from ..planning.problem import QueryProblem
        total_delta = self.request_delta if self.request_delta is not None else self.delta
        if self.problem is None:
            return QueryProblem.from_bound(bound, queries=self.queries, epsilon=self.epsilon,
                                           request_delta=total_delta, mode=self.mode, seed=self.seed,
                                           memory_bytes=self.memory_bytes,
                                           deadline=self.compute_deadline if self.compute_deadline is not None else self.deadline)
        problem = self.problem
        if (not isinstance(problem, QueryProblem) or dict(problem.binding) != bound.binding
                or problem.queries != self.queries or problem.epsilon != self.epsilon
                or problem.request_delta != total_delta or problem.mode != self.mode
                or problem.seed != self.seed or problem.memory_bytes != self.memory_bytes
                or not 0 <= self.delta <= total_delta):
            raise AdapterRefused("BINDING", "adapter context disagrees with its bound query problem")
        self.remaining()
        return problem


def remaining(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise AdapterRefused("DEADLINE", "absolute attempt deadline reached")
    return remaining


def memory_policy(module, memory_bytes: int) -> None:
    """Only lower declared backend ceilings; never increase an inherited cap."""
    headroom = getattr(module, "PROCESS_HEADROOM_BYTES", 160 << 20)
    usable = max(0, memory_bytes - headroom)
    for name in ("USABLE_BYTES",):
        if hasattr(module, name):
            setattr(module, name, min(getattr(module, name), usable))
    if hasattr(module, "CEX_CAP_BYTES"):
        module.CEX_CAP_BYTES = min(module.CEX_CAP_BYTES, memory_bytes)
    if hasattr(module, "CONSTRUCTOR_BYTES"):
        module.CONSTRUCTOR_BYTES = min(module.CONSTRUCTOR_BYTES, usable)
