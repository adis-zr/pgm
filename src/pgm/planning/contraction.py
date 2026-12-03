"""Staged exact contraction planning using checked integer-width metadata.

Only the planner owns the live graph and chooses an elimination. After its
numerical execution the driver returns the measured output width. The next
plan stage can therefore retain the established width-sensitive admission
without allowing a numerical kernel to choose its own graph operations.
"""
from dataclasses import dataclass
from math import prod
from .computation import PlanRefused


@dataclass(frozen=True, slots=True)
class ContractionStep:
    variable: int
    inputs: tuple
    output: int
    union: tuple
    scope: tuple
    volume: int
    snapshot: tuple
    arithmetic: str = 'python_int'
    output_bits_bound: int = 0


class ContractionPlanner:
    def __init__(self, scopes, bits, cards, table_cap, byte_cap, *, poll, nonnegative=None):
        self.cards, self.table_cap, self.byte_cap, self.poll = cards, table_cap, byte_cap, poll
        self.live = {i: (tuple(s), b) for i, (s, b) in enumerate(zip(scopes, bits))}
        self.nonnegative = {i: nonnegative is not None and bool(nonnegative[i]) for i in self.live}
        self.nid = len(self.live); self.incident = {}; self.pending = None
        for i, (scope, _) in self.live.items():
            poll()
            for v in scope: self.incident.setdefault(v, set()).add(i)
        self.size = {v: self._size(v) for v in self.incident}

    def _union(self, v):
        return set().union(*(self.live[i][0] for i in self.incident[v]))

    def _size(self, v):
        return prod(self.cards[u] for u in self._union(v) if u != v)

    def next(self):
        self.poll()
        if self.pending is not None: raise PlanRefused('INVALID_PLAN', 'uncommitted contraction stage')
        best = None
        for v, size in self.size.items():
            self.poll()
            bits = sum(self.live[i][1] for i in self.incident[v]) + self.cards[v].bit_length()
            if (size <= self.table_cap and (best is None or size < best[0])
                    and size * self.cards[v] * (bits // 8 + 40) <= self.byte_cap):
                best = size, v
        if best is None: return None
        size, v = best; union = tuple(sorted(self._union(v)))
        bits = sum(self.live[i][1] for i in self.incident[v]) + self.cards[v].bit_length()
        arithmetic = ('uint64' if bits <= 64 and all(self.nonnegative[i] for i in self.incident[v])
                      else 'python_int')
        self.pending = ContractionStep(v, tuple(sorted(self.incident[v])), self.nid,
            union, tuple(u for u in union if u != v), size * self.cards[v], tuple(sorted(self.live)),
            arithmetic, bits)
        return self.pending

    def commit(self, step, scope, bits):
        if step is not self.pending or tuple(scope) != step.scope or type(bits) is not int or bits < 0:
            raise PlanRefused('INVALID_PLAN', 'contraction result does not bind to the admitted step')
        if bits > step.output_bits_bound:
            raise PlanRefused('INVALID_PLAN', 'contraction result exceeds the admitted integer width')
        nonnegative = all(self.nonnegative[i] for i in step.inputs)
        for i in step.inputs:
            for u in self.live[i][0]: self.incident[u].discard(i)
            del self.live[i]
            del self.nonnegative[i]
        del self.incident[step.variable]; del self.size[step.variable]
        self.live[step.output] = (step.scope, bits)
        self.nonnegative[step.output] = nonnegative
        for u in step.scope: self.incident[u].add(step.output)
        self.nid += 1
        for u in step.scope: self.size[u] = self._size(u)
        self.pending = None

    @property
    def roots(self):
        if self.pending is not None: raise PlanRefused('INVALID_PLAN', 'pending contraction stage')
        return tuple(sorted(self.live))
