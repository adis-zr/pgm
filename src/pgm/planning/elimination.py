"""Executable mini-bucket structure, shared by pricing and numerical methods.

This module chooses orders and groups. Execution consumes occurrence IDs;
identical scopes never stand in for the identity of a factor. The plan is
value-independent: arithmetic checks and checked error bounds remain with the
numerical method. Counts describe dense work, not seconds or accuracy.
"""
from dataclasses import dataclass
from hashlib import sha256
from math import inf, prod
from types import MappingProxyType

from .computation import PlanRefused


@dataclass(frozen=True, slots=True)
class MiniGroup:
    inputs: tuple[int, ...]
    output: int
    union: tuple[int, ...]
    scope: tuple[int, ...]
    volume: int
    operation: str


@dataclass(frozen=True, slots=True)
class MiniStep:
    variable: int
    groups: tuple[MiniGroup, ...]


@dataclass(frozen=True, slots=True)
class MiniBucketPlan:
    sources: tuple[tuple[int, ...], ...]
    cards: tuple[tuple[int, int], ...]
    cap: int
    steps: tuple[MiniStep, ...]
    roots: tuple[int, ...]
    sampler_rows: tuple[int, ...]
    memory: object
    metadata_bytes: int
    fingerprint: str

    def __deepcopy__(self, memo):
        # Every field is immutable, including the read-only scalar work counts.
        # Numerical arrays belong to the executor, not this plan.
        memo[id(self)] = self
        return self

    @property
    def order(self):
        return tuple(s.variable for s in self.steps)

    @property
    def tensor_count(self):
        return len(self.sources) + sum(len(s.groups) for s in self.steps)

    def identity(self):
        return (self.sources, self.cards, self.cap, self.steps, self.roots, self.sampler_rows,
                tuple(sorted(self.memory.items())), self.metadata_bytes)

    def bind(self, scopes, cards, cap):
        """Verify a supplied plan without selecting an order or a group."""
        if (tuple(tuple(s) for s in scopes) != self.sources or cap != self.cap
                or any(cards[v] != c for v, c in self.cards)
                or sha256(repr(self.identity()).encode()).hexdigest() != self.fingerprint):
            raise PlanRefused('INVALID_PLAN', 'mini-bucket plan binding changed')
        return self


def compile_mini_bucket(scopes, cards, cap, *, deadline=inf, clock=None,
                        byte_cap=64 << 20):
    """The historical min-result-size / stable first-fit policy, once.

    Memory prices and the executable tape come from the same walk. Prospective
    admission includes temporary indexes, scopes and identity serialization.
    A refusal never authorizes execution to choose a different partition.
    """
    if type(cap) is not int or cap < 1 or type(byte_cap) is not int or byte_cap < 0:
        raise PlanRefused('INVALID_PLAN', 'invalid mini-bucket construction cap')
    if deadline != inf and clock is None:
        raise PlanRefused('INVALID_PLAN', 'finite planning deadline needs a clock')
    charged = 0

    def poll():
        if clock is not None and clock() >= deadline:
            raise PlanRefused('DEADLINE', 'mini-bucket planning')

    def admit(n):
        nonlocal charged
        poll()
        if charged + n > byte_cap:
            raise PlanRefused('MEMORY', 'mini-bucket metadata exceeds allowance')
        charged += n

    admit(8192 + 1024 * len(scopes))
    sources = []
    known = {}
    for sc in scopes:
        admit(512 + 256 * len(sc))
        sc = tuple(sc)
        if len(set(sc)) != len(sc) or tuple(sorted(sc)) != sc:
            raise PlanRefused('INVALID_PLAN', 'mini-bucket scopes must be sorted and unique')
        for v in sc:
            if type(v) is not int or v < 0 or type(cards[v]) is not int or cards[v] < 1:
                raise PlanRefused('INVALID_PLAN', 'invalid variable or cardinality')
            known[v] = cards[v]
        sources.append(sc)
    sources = tuple(sources)
    # Scalar source factors are global obligations too.
    live = list(range(len(sources)))
    tensor_scopes = list(sources)
    vars_ = sorted(known)
    steps = []
    roots = [i for i, sc in enumerate(sources) if not sc]
    live = [i for i in live if tensor_scopes[i]]
    fwd = logs = mx = splits = peak = 0
    created = []; rec = []; scalar_steps = set()
    while vars_:
        poll()
        best = None
        for v in vars_:
            poll()
            nb = set().union(*(set(tensor_scopes[i]) for i in live if v in tensor_scopes[i])) - {v}
            size = prod(cards[u] for u in nb)
            if best is None or size < best[0]:
                best = size, v
        v = best[1]; vars_.remove(v)
        bucket = [i for i in live if v in tensor_scopes[i]]
        live = [i for i in live if v not in tensor_scopes[i]]
        bucket.sort(key=lambda i: -len(tensor_scopes[i]))
        groups = []
        for tid in bucket:
            poll()
            sc = tensor_scopes[tid]
            for g in groups:
                union = g[0] | set(sc)
                if prod(cards[x] for x in union) <= cap:
                    g[0] = union; g[1].append(tid); break
            else:
                groups.append([set(sc), [tid]])
        splits += len(groups) - 1
        ops = []
        for gi, (union, members) in enumerate(groups):
            admit(1536 + 512 * (len(union) + len(members)))
            union = tuple(sorted(union)); scope = tuple(u for u in union if u != v)
            volume = prod(cards[u] for u in union); msz = volume // cards[v]
            oid = len(tensor_scopes); tensor_scopes.append(scope)
            ops.append(MiniGroup(tuple(members), oid, union, scope, volume, 'sum' if gi == 0 else 'max'))
            if scope: live.append(oid)
            else: roots.append(oid)
            peak = max(peak, volume * 16); mx = max(mx, msz)
            si = len(rec); created.append(msz)
            msizes = [prod(cards[u] for u in tensor_scopes[i]) for i in members]
            rec.append((si, len(members), msizes))
            if not scope: scalar_steps.add(si)
            fwd += msz * 8
            if gi == 0: logs += sum(msizes) * 8
        steps.append(MiniStep(v, tuple(ops)))
    rev_live = 0; pref = sum(created) + len(scalar_steps)
    for si, _, sizes in reversed(rec):
        poll()
        rev_live = max(rev_live, (pref + sum(sizes) + max(sizes + [0])) * 8)
        pref -= 1 if si in scalar_steps else created[si]
    # Compile fixed conditional rows where their full representation fits a
    # bounded retained allowance. This is independent of model names/values.
    # The numerical executor must obey this selection; it cannot repartition.
    row_cap = 64 << 20
    row_bytes = 0; row_steps = []
    for index in sorted(range(len(steps)), key=lambda i: steps[i].groups[0].volume):
        step = steps[index]; volume = step.groups[0].volume
        charge = 16 * volume + 16 * (volume // cards[step.variable])
        if row_bytes + charge <= row_cap:
            row_steps.append(index); row_bytes += charge
    memory = MappingProxyType(dict(sampler_row_bytes=row_bytes,forward_bytes=fwd, log_bytes=logs, max_table=mx,
        splits=splits, steps=len(steps), peak_step_bytes=peak,
        reverse_live_bytes=rev_live, max_k=max([k for _, k, _ in rec] + [1])))
    args = (sources, tuple(sorted(known.items())), cap, tuple(steps), tuple(roots), tuple(sorted(row_steps)), memory, charged)
    p = MiniBucketPlan(*args, '')
    digest = sha256(repr(p.identity()).encode()).hexdigest()
    poll()
    return MiniBucketPlan(*args, digest)


def dense_traffic(program):
    """Declared array-entry traffic proxy for this exact ordered program.

    Includes growing broadcast products, reduction and the existing range /
    rescaling scans. A timing forecast may use it; no guarantee depends on it.
    """
    scopes = list(program.sources)
    cards = dict(program.cards)
    work = 0; groups = 0
    for step in program.steps:
        for g in step.groups:
            union = set()
            for index, tid in enumerate(g.inputs):
                union.update(scopes[tid])
                if index: work += 3 * prod(cards[v] for v in union)
            work += g.volume + 11 * prod(cards[v] for v in g.scope)
            scopes.append(g.scope); groups += 1
    return work, groups


@dataclass(frozen=True)
class ReverseLifetime:
    release_forward: bool
    peak_bytes: int
    retained_forward_bytes: int


@dataclass(frozen=True)
class SamplerMaterialization:
    steps: frozenset
    until: float
    fallback: str = 'direct_same_law'


def plan_sampler_materialization(program, started, deadline):
    """Bound an optional representation using the shared construction reserve.

    The fixed log-table sampler already defines the checked proposal. Complete
    row tables execute the identical law; an unfinished optional row is dropped
    and the recorded direct-law continuation remains available. Orders, groups,
    uniforms, truncation and risk allocations do not change on this edge.
    """
    from ..runtime.deadlines import publication_reserve
    steps = frozenset(program.sampler_rows) if program is not None else frozenset()
    return SamplerMaterialization(steps, min(deadline, started + publication_reserve(deadline-started)))


def plan_reverse_lifetime(releasing_peak, forward_bytes, byte_cap, *, fallback_possible):
    """Keep reusable forward messages through an optional reverse transaction.

    Charging the entire forward inventory on top of the releasing simulation
    is conservative: some messages already occur in that simulation's peak.
    If it does not fit, retain the original releasing schedule.
    """
    if any(type(x) is not int or x < 0 for x in (releasing_peak, forward_bytes, byte_cap)):
        raise ValueError('invalid reverse lifetime byte count')
    keep = fallback_possible and releasing_peak + forward_bytes <= byte_cap
    return ReverseLifetime(not keep, releasing_peak + (forward_bytes if keep else 0), forward_bytes if keep else 0)
