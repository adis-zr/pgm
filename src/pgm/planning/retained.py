"""Retained-query execution tapes compiled alongside their operation prices."""
from dataclasses import dataclass
from hashlib import sha256
from .computation import PlanRefused


@dataclass(frozen=True, slots=True)
class ReplayStep:
    variable: int
    inputs: tuple
    output: int
    union: tuple
    scope: tuple
    volume: int


@dataclass(frozen=True, slots=True)
class ReplayPlan:
    target: int
    snapshot: int
    source_indices: tuple
    source_scopes: tuple
    cards: tuple
    provenance: tuple
    boundary: tuple
    steps: tuple
    roots: tuple
    union: tuple
    ranks: tuple
    snapshot_signature: tuple
    fingerprint: str

    @classmethod
    def create(cls, *args):
        return cls(*args, sha256(repr(args).encode()).hexdigest())

    def identity(self):
        return (self.target, self.snapshot, self.source_indices, self.source_scopes,
                self.cards, self.provenance, self.boundary, self.steps, self.roots,
                self.union, self.ranks, self.snapshot_signature)

    @property
    def metadata_bytes(self):
        return 4096 + 512 * (len(self.source_indices) + len(self.cards) + len(self.ranks) + sum(len(s) + len(p) + 1 for s, p in self.snapshot_signature) + sum(len(s) for s in self.source_scopes) + sum(len(s.inputs) + len(s.union) + 8 for s in self.steps))

    def bind(self, block, target, cards, trace, step_of):
        if (sha256(repr(self.identity()).encode()).hexdigest() != self.fingerprint
                or target != self.target or tuple(block.scope) != self.boundary
                or tuple(sorted(block.facs)) != self.provenance
                or any(cards[v] != c for v, c in self.cards)
                or any(step_of.get(v) != rank for v, rank in self.ranks)):
            raise PlanRefused('INVALID_PLAN', 'retained recovery binding changed')
        if not 0 <= self.snapshot < len(trace):
            raise PlanRefused('INVALID_PLAN', 'retained recovery snapshot missing')
        snapshot = trace[self.snapshot]
        if tuple((tuple(f.scope), tuple(sorted(f.facs))) for f in snapshot) != self.snapshot_signature:
            raise PlanRefused('INVALID_PLAN', 'retained recovery snapshot occurrences changed')
        sources = [snapshot[i] for i in self.source_indices]
        if (tuple(f.scope for f in sources) != self.source_scopes
                or any(not f.facs <= block.facs for f in sources)):
            raise PlanRefused('INVALID_PLAN', 'retained recovery source occurrences changed')
        return sources


def compile_replay(block, target, cards, trace, order, ranks, *, poll, byte_cap=64 << 20):
    from . import recovery_work as W
    reserve = W.inspection_workspace_bytes(cards, trace, poll=poll)
    if reserve > byte_cap:
        raise PlanRefused('MEMORY', 'retained recovery metadata exceeds allowance')
    plans = []
    W.compile_retained(block, (target,), cards, trace, order, ranks, poll=poll, capture=plans)
    return plans[0]
