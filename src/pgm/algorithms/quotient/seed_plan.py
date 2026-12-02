"""Structural seed planning, independent of the numerical seed executor.

The admitted schedule owns no numerical table. It preserves source occurrences,
source axis layouts, stable grouping, scalar roots and release points. Its work
counts describe physical visits, not elapsed time or a numerical certificate.
The numerical checker still checks every executed group and conditional row.
"""
from dataclasses import dataclass
import hashlib
import math

from . import coarse_envelope as CE
from . import residual_max_envelope as RM

COUNT_BYTES = 16
SCHEMA = "pgm.seed-plan/1"


@dataclass(frozen=True, slots=True)
class Source:
    tid: int
    role: str
    index: int
    layout: tuple
    axes: tuple
    volume: int


@dataclass(frozen=True, slots=True)
class Group:
    inputs: tuple
    axes: tuple
    output: int
    output_axes: tuple
    operation: str
    volume: int
    prefix_volumes: tuple


@dataclass(frozen=True, slots=True)
class Stage:
    variable: int
    bucket: tuple
    groups: tuple
    output_bytes: int
    family_bytes: int
    scratch_bytes: int
    live_after_bytes: int


def _signature(model):
    # Bind the checked canonical owner and its actual ordered source containers.
    # This is structural validation, never authentication of arbitrary values.
    return (tuple(model.cards), tuple((id(row), len(row)) for row in model.psi),
            tuple((tuple(sc), id(vals), len(vals)) for sc, vals in model.factors))


def group_occurrences(occurrences, cards, volume_cap, fanin, poll):
    """The one structural grouping rule used by seed and witness planners.

    Input records are (stable ID, sorted axes, volume). Equal scopes and values
    never merge occurrences. No table values or numerical executor are used.
    """
    bucket = sorted(occurrences, key=lambda item: (-item[2], item[0]))
    groups = []
    for bi, (tid, axes, volume) in enumerate(bucket):
        if bi % 64 == 0: poll('while grouping source occurrences')
        best = None
        for gi, (union, inputs) in enumerate(groups):
            if gi % 256 == 0: poll('while comparing group scopes')
            combined = tuple(sorted(set(union) | set(axes)))
            size = math.prod(cards[v] for v in combined)
            if size <= volume_cap and len(inputs) < fanin and (best is None or size < best[0]):
                best = size, gi, combined
        if best is None:
            if volume > volume_cap:
                raise CE.Refused('VOLUME', 'an individual source exceeds the group volume cap')
            groups.append((axes, [tid]))
        else:
            _, gi, combined = best
            groups[gi] = combined, groups[gi][1] + [tid]
    return tuple(item[0] for item in bucket), groups


class SeedPlan:
    """Owned immutable schedule; closing drops its model and metadata references."""
    def __init__(self, model, order, profile, sources, stages, budget, charge,
                 source_bytes, peak_bytes, retained_bytes, work):
        self._owner = model
        self._binding = _signature(model)
        self._cards = tuple(model.cards)
        self._order = tuple(order)
        self._profile = (profile['V_seed'], profile['fanin'])
        self._sources = tuple(sources)
        self._stages = tuple(stages)
        self._budget = budget
        self._charge = charge
        self.source_bytes = source_bytes
        self.peak_execution_bytes = peak_bytes
        self.retained_bytes = retained_bytes
        self._work = tuple(sorted(work.items()))
        self.fingerprint = self._digest()
        self.closed = False

    def _digest(self):
        return hashlib.sha256(repr((SCHEMA, self._cards, self._order,
            self._profile, self._sources, self._stages, self._charge, self.source_bytes,
            self.peak_execution_bytes, self.retained_bytes, self._work)).encode()).hexdigest()

    def validate(self, model, order, profile, budget, clock):
        clock.poll('before consuming the seed plan')
        if (self.closed or self._owner is not model or self._budget is not budget
                or self._binding != _signature(model) or self._order != tuple(order)
                or self._profile != (profile['V_seed'], profile['fanin'])
                or self.fingerprint != self._digest()):
            raise CE.Defect('seed plan has a stale owner, layout, profile or schedule')
        clock.poll('after validating the seed plan')

    @property
    def metadata_bytes(self):
        return self._charge

    @property
    def order(self):
        if self.closed:
            raise CE.Defect('closed seed plan')
        return self._order

    @property
    def sources(self):
        if self.closed:
            raise CE.Defect('closed seed plan')
        return self._sources

    def stage(self, index, variable):
        if self.closed or index >= len(self._stages):
            raise CE.Defect('seed execution exceeded its admitted schedule')
        stage = self._stages[index]
        if stage.variable != variable:
            raise CE.Defect('seed execution order differs from its plan')
        return stage

    def record(self):
        return dict(schema=SCHEMA, fingerprint=self.fingerprint,
                    stages=len(self._stages), sources=len(self._sources),
                    metadata_bytes=self.metadata_bytes, source_bytes=self.source_bytes,
                    peak_execution_bytes=self.peak_execution_bytes,
                    retained_conditionals_bytes=self.retained_bytes,
                    work=dict(self._work), seconds_estimate=None,
                    global_source_inventory_retained=True,
                    meaning='physical schedule and named-container storage; no time or RSS guarantee')

    def close(self):
        if not self.closed:
            self.closed = True
            self._sources = self._stages = self._order = self._cards = ()
            self._binding = self._owner = None
            self._budget.release(self.metadata_bytes)


def compile_seed_plan(model, order, profile, budget, clock):
    """Plan the existing deterministic SUM/MAX schedule once, before conversion."""
    charged = 0

    def reserve(n):
        nonlocal charged
        clock.poll('while planning the seed')
        charged += budget.charge(n, 'seed plan metadata and recognition scratch')

    try:
        cards = model.cards
        n = len(cards)
        axes_count = n + sum(len(sc) for sc, _ in model.factors)
        reserve(8192 + 256 * (n + len(model.factors)) + 128 * axes_count)
        if (any(type(k) is not int or k < 1 for k in cards)
                or len(order) != n or any(type(v) is not int for v in order)
                or set(order) != set(range(n))):
            raise CE.Defect('seed plan needs a complete valid elimination order')
        V, fanin = profile['V_seed'], profile['fanin']
        if type(V) is not int or V < 1 or type(fanin) is not int or not 1 <= fanin <= 16:
            raise CE.Defect('invalid seed plan volume/fan-in profile')
        sources = []
        for v, k in enumerate(cards):
            if v % 256 == 0: clock.poll('while binding seed source unaries')
            if len(model.psi[v]) != k:
                raise CE.Defect('seed unary layout differs from its domain')
            sources.append(Source(v, 'unary', v, (v,), (v,), k))
        for i, (layout, values) in enumerate(model.factors):
            if i % 256 == 0: clock.poll('while binding seed source factors')
            layout = tuple(layout)
            if (len(set(layout)) != len(layout) or
                    any(type(v) is not int or not 0 <= v < n for v in layout)):
                raise CE.Defect('invalid seed source axes')
            volume = math.prod(cards[v] for v in layout)
            if volume != len(values):
                raise CE.Defect('seed source layout differs from its table')
            sources.append(Source(n + i, 'factor', i, layout, tuple(sorted(layout)), volume))
        if any(source.volume > V for source in sources):
            raise CE.Refused('VOLUME', 'a seed source exceeds its admitted volume cap')
        active = {s.tid: (s.axes, s.volume) for s in sources}
        next_tid = len(sources)
        source_bytes = sum(RM.ENTRY_BYTES * s.volume + 128 for s in sources)
        live = peak = source_bytes
        stages = []
        work = dict(source_conversion_entries=sum(s.volume for s in sources),
                    product_entries=0, normalization_entries=0, sum_additions=0,
                    max_comparisons=0, group_checker_entries=0,
                    seed_count_entries=0, seed_checker_entries=0,
                    terminal_scalar_messages=0)
        for variable in order:
            scratch_charge = 1024 + 256 * len(active) + 256 * sum(len(axes) for axes, _ in active.values())
            reserve(scratch_charge)
            bucket, groups = group_occurrences(
                [(tid, axes, volume) for tid, (axes, volume) in active.items() if variable in axes],
                cards, V, fanin, clock.poll)
            if not bucket:
                raise CE.Defect('seed plan variable has no source unary or message')
            reserve(1024 + sum(512 + 128 * (len(axes) + len(inputs)) for axes, inputs in groups))
            planned = []
            output_bytes = family_bytes = scratch_bytes = 0
            for gi, (axes, inputs) in enumerate(groups):
                volume = math.prod(cards[v] for v in axes)
                out_axes = tuple(v for v in axes if v != variable)
                operation = 'sum' if gi == 0 else 'max'
                prefixes, prefix = [], set()
                for tid in inputs:
                    prefix.update(active[tid][0])
                    prefixes.append(math.prod(cards[v] for v in prefix))
                planned.append(Group(tuple(inputs), axes, next_tid, out_axes,
                                     operation, volume, tuple(prefixes)))
                next_tid += 1
                output_bytes += RM.ENTRY_BYTES * (volume // cards[variable]) + 128
                scratch_bytes = max(scratch_bytes, 2 * RM.ENTRY_BYTES * volume)
                work['product_entries'] += sum(prefixes[1:])
                work['normalization_entries'] += volume
                work['group_checker_entries'] += volume
                work['sum_additions' if gi == 0 else 'max_comparisons'] += volume - volume // cards[variable]
                if gi == 0:
                    family_bytes = (RM.ENTRY_BYTES + COUNT_BYTES) * volume + 256
                    work['seed_count_entries'] += volume
                    work['seed_checker_entries'] += volume
            peak = max(peak, live + output_bytes + family_bytes + scratch_bytes)
            live -= sum(RM.ENTRY_BYTES * active[tid][1] + 128 for tid in bucket)
            for tid in bucket:
                del active[tid]
            for group in planned:
                if group.output_axes:
                    out_volume = group.volume // cards[variable]
                    active[group.output] = group.output_axes, out_volume
                    live += RM.ENTRY_BYTES * out_volume + 128
                else:
                    work['terminal_scalar_messages'] += 1
            live += COUNT_BYTES * planned[0].volume + 256
            stages.append(Stage(variable, tuple(bucket), tuple(planned), output_bytes,
                                family_bytes, scratch_bytes, live))
            groups = planned = bucket = None
            budget.release(scratch_charge)
            charged -= scratch_charge
        if active:
            raise CE.Defect('seed plan left unconsumed source occurrences')
        clock.poll('after compiling the seed plan')
        return SeedPlan(model, order, profile, sources, stages, budget, charged,
                        source_bytes, peak, live, work)
    except BaseException:
        budget.release(charged)
        raise
