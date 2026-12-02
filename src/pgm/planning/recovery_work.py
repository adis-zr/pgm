"""Scope-derived work for the two existing recovery implementations.

These helpers never evaluate a factor or import a numerical executor. Counts
describe a *completed* non-refused execution with strictly positive mantissas;
the owner must establish that precondition and bind the inputs before use.
``mul`` counts scalar value multiplications, including rescaling/alignment;
``reduction_add`` is input entries minus output entries for a sum reduction,
not a claim about NumPy's machine instructions; ``div`` and ``ldexp`` count
their scalar arguments. Sequential broadcast sizes and operand order matter.

The frozen primary diagnostic uses unit weight for those four categories.
It is NOT a complete cost model: source gathering/indexing, value-dependent
checks, Python construction, exact error arithmetic, and array/reduction
implementation overhead are not all priced. ``unit_cost`` is therefore None
and ``complete_model`` is False for nonempty work. A separately declared
partial scheduling heuristic may compare the primary sums; this is never a
whole-cost dominance or elapsed-time guarantee. Auxiliary counts expose some
of the additional work without silently pricing omissions.

Legacy counts include aligned numerator storage, not later sampled division.
Shared counts include normalized responses for every supplied boundary row.
Both exclude the already completed block contraction. Empty demand is a
no-work recovery decision: the enclosing solver still owns global mass work.

Schema 2 bounds two dimensions separately at MAX_INSPECTION_ITEMS: raw retained
snapshot references, and canonical scope/volume inspection. Their sum can reach
twice that limit; this intentionally changes the former single-cap admission.
Canonical volume memo hits and incidence bookkeeping still poll, but are not
counted as new scope payloads. These diagnostics are not Python instruction or
latency counts. The owner must reserve inspection_workspace_bytes before legacy
inspection; standalone callers likewise own that temporary metadata allowance.
"""

from collections.abc import Mapping


SCHEMA = "recovery-scope-work-2"
PRIMARY_CATEGORIES = ("mul", "reduction_add", "div", "ldexp")
MAX_INSPECTION_ITEMS = 1 << 16
MAX_COUNT_BITS = 63
LIMITS = (
    "source gathering/boundary indexing and constructor copies are not fully priced",
    "value-dependent masks, checks and reduction implementations are not fully priced",
    "Python scope/tape/container work and exact error-envelope arithmetic are not priced",
    "chunk-dependent overhead and sampled lookup/division demand are not priced",
)


class WorkRefused(ValueError):
    def __init__(self, reason):
        self.kind = "WORK_COMPARISON"
        self.reason = reason
        super().__init__(reason)


class LegacyLowerBound:
    """Mandatory primary work implied by already bound snapshot unions.

    The owner supplies each eligible snapshot union during its existing input
    hashing pass, after FT scope/value validation. This accumulator does not
    inspect factors, revisit a trace or execute a replay. It owns only O(cards
    + order + targets) metadata and never retains a per-target union. Its
    prospective transient reservation belongs to the preparation owner.
    """
    def __init__(self, cards, boundary, order, targets, step_of, trace_var, *, poll=None):
        if poll is not None and not callable(poll):
            raise WorkRefused("lower-bound poll must be callable")
        self._poll = poll
        self._check_clock()
        for values, name in ((cards, "cards"), (boundary, "boundary"),
                             (order, "order"), (step_of, "step map"),
                             (trace_var, "trace variables")):
            if not isinstance(values, (tuple, list, Mapping)) or len(values) > MAX_INSPECTION_ITEMS:
                raise WorkRefused("bounded lower-bound " + name + " required")
        if targets is not None and (not isinstance(targets, (tuple, list, set, frozenset))
                                    or len(targets) > MAX_INSPECTION_ITEMS):
            raise WorkRefused("bounded lower-bound targets required")
        self.cards = dict(cards) if isinstance(cards, Mapping) else dict(enumerate(cards))
        for v, cardinality in self.cards.items():
            self._check_clock()
            if type(v) is not int or v < 0 or type(cardinality) is not int or cardinality <= 0:
                raise WorkRefused("invalid lower-bound cardinality map")
            self._count(cardinality)
        boundary = tuple(boundary)
        order = tuple(order)
        for values in (boundary, order):
            for v in values:
                self._check_clock()
                if type(v) is not int or v not in self.cards:
                    raise WorkRefused("invalid lower-bound boundary or interior order")
        ordered = set(order)
        if (tuple(sorted(set(boundary))) != boundary
                or len(ordered) != len(order) or set(boundary).intersection(ordered)):
            raise WorkRefused("invalid lower-bound boundary or interior order")
        chosen = order if targets is None else tuple(targets)
        for v in chosen:
            self._check_clock()
            if type(v) is not int or v not in ordered:
                raise WorkRefused("lower-bound targets must be distinct interior variables")
        if len(set(chosen)) != len(chosen):
            raise WorkRefused("lower-bound targets must be distinct interior variables")
        self._ranks = {}
        previous = -1
        for v in order:
            self._check_clock()
            try:
                rank = step_of[v]
                valid = (type(rank) is int and previous < rank < len(trace_var)
                         and type(trace_var[rank]) is int and trace_var[rank] == v)
            except (KeyError, IndexError, TypeError):
                valid = False
            if not valid:
                raise WorkRefused("lower-bound order does not bind to injective ordered trace ranks")
            self._ranks[v] = rank
            previous = rank
        self._boundary = frozenset(boundary)
        self._targets = frozenset(chosen)
        self._seen = set()
        self._primary = {key: 0 for key in PRIMARY_CATEGORIES}
        self._eliminations = 0
        self.boundary_rows = 1
        for v in boundary:
            self._check_clock()
            self.boundary_rows = self._multiply(self.boundary_rows, self.cards[v])
        self._check_clock()

    def _check_clock(self):
        if self._poll is not None:
            self._poll()

    @staticmethod
    def _count(value):
        if type(value) is not int or value < 0 or value.bit_length() > MAX_COUNT_BITS:
            raise WorkRefused("lower-bound work exceeds count domain")
        return value

    @classmethod
    def _multiply(cls, a, b):
        if b and a > ((1 << MAX_COUNT_BITS) - 1) // b:
            raise WorkRefused("lower-bound volume exceeds count domain")
        return cls._count(a * b)

    def observe(self, x, union):
        """Admit one target's union; commit counts only after the full proof."""
        self._check_clock()
        if type(x) is not int or x not in self._targets or x in self._seen:
            raise WorkRefused("lower-bound target is unrequested or already observed")
        if (not isinstance(union, (tuple, list, set, frozenset))
                or len(union) > MAX_INSPECTION_ITEMS):
            raise WorkRefused("bounded lower-bound snapshot union required")
        present = set()
        for v in union:
            self._check_clock()
            if type(v) is not int or v not in self.cards:
                raise WorkRefused("invalid lower-bound snapshot variable")
            present.add(v)
        if x not in present or not self._boundary.issubset(present):
            raise WorkRefused("lower-bound final scope lacks boundary or target")
        pending = dict(self._primary)
        eliminations = 0
        for y in present:
            self._check_clock()
            if y == x or y in self._boundary:
                continue
            if y not in self._ranks or self._ranks[y] <= self._ranks[x]:
                raise WorkRefused("lower-bound final scope has a surviving non-boundary variable")
            # y cannot disappear while another variable is eliminated. At its
            # nonempty bucket, output volume O>=1: reduction=(card[y]-1)*O,
            # rescale multiplication=O and scalar ldexp=1. Products add >=0.
            pending["mul"] += 1
            pending["reduction_add"] += self.cards[y] - 1
            pending["ldexp"] += 1
            eliminations += 1
        entries = self._multiply(self.boundary_rows, self.cards[x])
        # Final FT rescale and aligned storage each multiply all B*card[x]
        # entries and evaluate one scalar ldexp. Final products are omitted.
        pending["mul"] += 2 * entries
        pending["ldexp"] += 2
        for count in pending.values():
            self._count(count)
        self._count(sum(pending.values()))
        total_eliminations = self._count(self._eliminations + eliminations)
        self._check_clock()
        self._primary = pending
        self._eliminations = total_eliminations
        self._seen.add(x)

    def finish(self):
        self._check_clock()
        if self._seen != self._targets:
            raise WorkRefused("lower-bound target coverage is incomplete")
        return dict(schema="legacy-recovery-lower-bound-1", kind="LOWER_BOUND",
                    method="legacy_aligned_numerators",
                    primary_lower_counts=dict(self._primary),
                    declared_primary_lower_bound=self._count(sum(self._primary.values())),
                    guaranteed_replay_eliminations=self._eliminations,
                    requested_variables=len(self._targets), complete_model=False,
                    primary_unit_weights={key: 1 for key in PRIMARY_CATEGORIES},
                    assumptions=["completed execution", "strictly positive mantissas verified by caller",
                                 "actual eligible snapshot union bound in the input hashing pass",
                                 "snapshot union minus later interiors equals boundary plus target"],
                    meaning="lower bound on the declared primary unit sum; not exact work, workspace or time")


def shared_forward_lower_bound(cards, boundary, order, source_union, *, poll=None):
    """Mandatory forward primary work for complete boundary materialization.

    The caller supplies the union from its existing validated source-scope
    pass and owns temporary metadata. This does not compile a tape, inspect
    values, or establish positivity. A present interior variable survives to
    its own nonempty elimination bucket: with output volume O>=1, reduction
    contributes (card-1)*O and output rescaling contributes O multiplications.
    Shared exp2 is auxiliary work, so no scalar primary operation is added.
    """
    if poll is not None and not callable(poll):
        raise WorkRefused("shared lower-bound poll must be callable")

    def check_clock():
        if poll is not None:
            poll()

    def count(value):
        if type(value) is not int or value < 0 or value.bit_length() > MAX_COUNT_BITS:
            raise WorkRefused("shared lower-bound work exceeds count domain")
        return value

    def multiply(a, b):
        if b and a > ((1 << MAX_COUNT_BITS) - 1) // b:
            raise WorkRefused("shared lower-bound volume exceeds count domain")
        return count(a * b)

    check_clock()
    for values, name in ((cards, "cards"), (boundary, "boundary"), (order, "order")):
        if not isinstance(values, (tuple, list, Mapping)) or len(values) > MAX_INSPECTION_ITEMS:
            raise WorkRefused("bounded shared lower-bound " + name + " required")
    if (not isinstance(source_union, (tuple, list, set, frozenset))
            or len(source_union) > MAX_INSPECTION_ITEMS):
        raise WorkRefused("bounded shared lower-bound source union required")
    cards = dict(cards) if isinstance(cards, Mapping) else dict(enumerate(cards))
    for v, cardinality in cards.items():
        check_clock()
        if type(v) is not int or v < 0 or type(cardinality) is not int or cardinality <= 0:
            raise WorkRefused("invalid shared lower-bound cardinality map")
        count(cardinality)
    boundary, order = tuple(boundary), tuple(order)
    for values in (boundary, order):
        for v in values:
            check_clock()
            if type(v) is not int or v not in cards:
                raise WorkRefused("invalid shared lower-bound boundary or interior order")
    ordered, bound = set(order), set(boundary)
    if tuple(sorted(bound)) != boundary or len(ordered) != len(order) or bound.intersection(ordered):
        raise WorkRefused("invalid shared lower-bound boundary or interior order")
    present = set()
    for v in source_union:
        check_clock()
        if type(v) is not int or v not in cards or (v not in bound and v not in ordered):
            raise WorkRefused("invalid shared lower-bound source variable")
        if v in ordered:
            present.add(v)
    rows = 1
    for v in boundary:
        check_clock()
        rows = multiply(rows, cards[v])
    reductions = 0
    for v in present:
        check_clock()
        reductions = count(reductions + cards[v] - 1)
    # Check the unscaled sum as well as each scaled component and its sum.
    count(len(present) + reductions)
    primary = dict(mul=multiply(rows, len(present)),
                   reduction_add=multiply(rows, reductions), div=0, ldexp=0)
    total = count(sum(primary.values()))
    check_clock()
    return dict(schema="shared-recovery-lower-bound-1", kind="LOWER_BOUND",
                method="shared_conditional_responses", primary_lower_counts=primary,
                declared_primary_lower_bound=total, boundary_rows=rows,
                guaranteed_forward_steps=len(present), complete_model=False,
                primary_unit_weights={key: 1 for key in PRIMARY_CATEGORIES},
                assumptions=["completed full boundary materialization with nonempty response demand",
                             "strictly positive mantissas verified by caller",
                             "actual source union bound in the validated source-scope pass",
                             "each present interior variable has a nonempty forward bucket"],
                meaning="lower bound on the declared primary unit sum; not exact work, workspace or time")


class _Inspection:
    def __init__(self, cards, *, poll=None):
        self.visits = self.reference_visits = 0
        self.volumes = {}
        if poll is not None and not callable(poll):
            raise WorkRefused("inspection poll must be callable")
        self.poll = poll
        self.touch(0)
        self.touch(len(cards))
        self.cards = dict(cards) if isinstance(cards, Mapping) else dict(enumerate(cards))
        if any(type(v) is not int or v < 0 or type(c) is not int or c <= 0
               for v, c in self.cards.items()):
            raise WorkRefused("invalid cardinality map")

    def touch(self, count=1):
        if self.poll is not None:
            self.poll()
        self.visits += count
        if self.visits > MAX_INSPECTION_ITEMS:
            raise WorkRefused("scope inspection limit exceeded")

    def touch_reference(self, count=1):
        self.touch(0)
        self.reference_visits += count
        if self.reference_visits > MAX_INSPECTION_ITEMS:
            raise WorkRefused("raw snapshot reference limit exceeded")

    def scope(self, raw):
        if not isinstance(raw, (tuple, list)):
            raise WorkRefused("scope must be an ordered sequence")
        self.touch(len(raw) + 1)
        scope = tuple(raw)
        if (any(type(v) is not int or v not in self.cards for v in scope)
                or tuple(sorted(set(scope))) != scope):
            raise WorkRefused("unsorted, repeated or unknown scope variable")
        return scope

    def volume(self, scope):
        scope = tuple(sorted(scope))
        if scope in self.volumes:
            self.touch(0)
            return self.volumes[scope]
        self.touch(len(scope) + 1)
        value = 1
        for v in scope:
            value *= self.cards[v]
            if value.bit_length() > MAX_COUNT_BITS:
                raise WorkRefused("dense volume exceeds count domain")
        self.volumes[scope] = value
        return value

    def reduced_volume(self, scope, value):
        # The parent union was already inspected. Deleting its eliminated
        # variable derives this volume exactly, without another card product.
        if scope not in self.volumes:
            self.touch(len(scope) + 1)
            self.volumes[scope] = value
        elif self.volumes[scope] != value:
            raise WorkRefused("inconsistent derived scope volume")
        return value


def inspection_workspace_bytes(cards, trace_ft, *, poll=None):
    """Prospective temporary metadata bound; no factor arrays are copied.

    Count every raw reference before allocating the identity memo or incidence
    maps. Source scope payloads are overcharged even when references repeat.
    Canonical computed-scope storage is bounded by the separate scope cap.
    The enclosing owner reserves this amount and releases it after inspection.
    """
    if poll is not None:
        poll()
    if len(cards) > MAX_INSPECTION_ITEMS or len(trace_ft) > MAX_INSPECTION_ITEMS:
        raise WorkRefused("workspace input inspection limit exceeded")
    references = scope_items = maximum = 0
    for snapshot in trace_ft:
        if poll is not None:
            poll()
        maximum = max(maximum, len(snapshot))
        if references + len(snapshot) > MAX_INSPECTION_ITEMS:
            raise WorkRefused("raw snapshot reference limit exceeded")
        for factor in snapshot:
            if poll is not None:
                poll()
            references += 1
            if references > MAX_INSPECTION_ITEMS:
                raise WorkRefused("raw snapshot reference limit exceeded")
            if len(factor.scope) > MAX_INSPECTION_ITEMS:
                raise WorkRefused("scope inspection limit exceeded")
            scope_items += len(factor.scope)
    # Across all demanded replays, each initial occurrence can enter at most
    # one bucket product, and at most n^2 generated messages can do so. Every
    # canonical intermediate scope has at most n variables. Cap storage by
    # the work admission that must succeed before a new cache entry exists.
    n = len(cards)
    units = min(MAX_INSPECTION_ITEMS,
                scope_items + (n + 1) * (references + n * n) + 4 * n + len(trace_ft))
    return (65536 + 512 * units + 256 * (references + scope_items)
            + 1024 * (len(cards) + len(trace_ft) + maximum))


def shared_inspection_workspace_bytes(program, cards=None, *, poll=None):
    """Bound the shared counter's temporary canonical scopes and indexes."""
    if poll is not None:
        poll()
    if program is None:
        raise WorkRefused("shared kernel has no completed bound program")
    n, sources, steps = len(program.cards), len(program.source_scopes), len(program.steps)
    global_n = n if cards is None else len(cards)
    order, targets = len(program.order), len(program.targets)
    if any(count > MAX_INSPECTION_ITEMS for count in (n, global_n, sources, steps, order, targets)):
        raise WorkRefused("shared workspace input inspection limit exceeded")
    # Sources and their validation, forward prefixes, outputs, reverse suffix
    # prefixes, at most two new child-adjoint unions per message, and scalar.
    # All other per-program pointers/containers are covered by its metadata.
    units = min(MAX_INSPECTION_ITEMS,
                (n + 1) * (4 * sources + 5 * steps + 1)
                + 2 * (sources + steps + order + targets) + n)
    # _Inspection accepts a global cardinality superset and copies it even
    # though the tape itself references only its local variables.
    return 65536 + 512 * units + 2 * program.metadata_bytes + 1024 * global_n


def _record(method, primary, auxiliary, inspection, *, no_work=False):
    inspection.touch(0)
    primary_cost = sum(primary.values())
    if any(type(v) is not int or v < 0 or v.bit_length() > MAX_COUNT_BITS
           for v in (*primary.values(), *auxiliary.values(), primary_cost)):
        raise WorkRefused("summed work exceeds count domain")
    return dict(schema=SCHEMA, method=method, primary_counts=primary,
                auxiliary_counts=auxiliary,
                declared_primary_cost=primary_cost,
                primary_unit_weights={key: 1 for key in PRIMARY_CATEGORIES},
                unit_cost=0 if no_work else None, complete_model=no_work,
                comparison_limits=[] if no_work else list(LIMITS),
                assumptions=[] if no_work else ["completed execution", "strictly positive mantissas verified by caller"],
                inspection_visits=inspection.visits + inspection.reference_visits,
                inspection_scope_visits=inspection.visits,
                inspection_reference_visits=inspection.reference_visits,
                inspection_limits=dict(scopes=MAX_INSPECTION_ITEMS,
                                       references=MAX_INSPECTION_ITEMS,
                                       combined=2 * MAX_INSPECTION_ITEMS),
                meaning="derived scalar array-operation volumes, not measured instructions or seconds")


def _empty(method, inspection):
    return _record(method, {key: 0 for key in PRIMARY_CATEGORIES}, {}, inspection, no_work=True)


def _product(scopes, inspection):
    if not scopes:
        raise WorkRefused("empty numerical product is unsupported")
    union = set(scopes[0])
    count = 0
    for scope in scopes[1:]:
        inspection.touch(0)
        union.update(scope)
        count += inspection.volume(union)
    return tuple(sorted(union)), count


def compile_retained(block, targets, cards, trace_ft, trace_var, step_of, *, poll=None, capture=None):
    """Count current per-target replay through aligned numerator storage.

    ``trace_ft`` is the actual retained FT snapshot sequence; provenance and
    input order follow recover_query_table_float exactly. Its numerical arrays
    are not inspected here. Unsupported layouts refuse rather than guessing.
    """
    inspect = _Inspection(cards, poll=poll)
    inspect.touch(len(block.interior))
    interior = tuple(block.interior)
    if len(set(interior)) != len(interior):
        raise WorkRefused("aliased or repeated interior variables")
    if targets is not None:
        if not isinstance(targets, (tuple, list, set, frozenset)):
            raise WorkRefused("targets must be a bounded collection")
        inspect.touch(len(targets))
    chosen = interior if targets is None else tuple(targets)
    if (any(type(v) is not int or v not in interior for v in chosen)
            or len(set(chosen)) != len(chosen)):
        raise WorkRefused("targets must be distinct block interior variables")
    if not chosen:
        return _empty("legacy_aligned_numerators", inspect)
    boundary = inspect.scope(block.scope)
    if set(boundary).intersection(interior):
        raise WorkRefused("boundary and interior overlap")
    indices = {}
    for v in interior:
        index = step_of.get(v)
        if (type(index) is not int or index < 0 or index >= len(trace_ft)
                or index >= len(trace_var) or trace_var[index] != v):
            raise WorkRefused("interior does not bind to the retained trace")
        indices[v] = index
    if len(set(indices.values())) != len(indices):
        raise WorkRefused("multiple interior variables share a trace step")
    p = {key: 0 for key in PRIMARY_CATEGORIES}
    a = dict(rescale_entries=0, rescale_rows=0, rescale_calls=0,
             max_scan_entries=0, min_scan_entries=0, ft_range_scan_entries=0,
             frexp=0, exponent_integer_add=0, output_writes=0,
             replay_eliminations=0, requested_variables=len(chosen),
             replay_peak_array_entries=0)

    def rescale(scope):
        volume = inspect.volume(scope)
        p["mul"] += volume
        p["ldexp"] += 1
        a["rescale_entries"] += volume
        a["max_scan_entries"] += volume
        a["min_scan_entries"] += volume
        a["ft_range_scan_entries"] += volume
        a["rescale_rows"] += 1
        a["rescale_calls"] += 1
        a["frexp"] += 1
        a["exponent_integer_add"] += 1

    # Retained FT identity is immutable during this synchronous inspection.
    # This memo reuses only its payload/provenance check. Each appearance in a
    # snapshot still receives a distinct monotonically ordered occurrence ID.
    sources = {}
    later_steps = sorted(indices.values())
    for x in chosen:
        live = {}
        source_indices = []; source_scopes = []; operations = []
        incident = {}
        next_id = 0
        live_entries = 0

        def append(scope, volume):
            nonlocal next_id, live_entries
            inspect.touch(0)
            tid = next_id
            next_id += 1
            live[tid] = (scope, volume)
            live_entries += volume
            if live_entries.bit_length() > MAX_COUNT_BITS:
                raise WorkRefused("live payload exceeds count domain")
            for v in scope:
                inspect.touch(0)
                incident.setdefault(v, {})[tid] = None

        snapshot = trace_ft[indices[x]]
        if inspect.reference_visits + len(snapshot) > MAX_INSPECTION_ITEMS:
            raise WorkRefused("raw snapshot reference limit exceeded")
        for source_index, f in enumerate(snapshot):
            inspect.touch_reference()
            key = id(f)
            if key not in sources:
                included = f.facs <= block.facs
                scope = inspect.scope(f.scope) if included else None
                sources[key] = (f, scope, inspect.volume(scope) if included else None)
            original, scope, volume = sources[key]
            if original is not f:
                raise WorkRefused("retained factor identity changed during inspection")
            if scope is not None:
                source_indices.append(source_index); source_scopes.append(scope)
                append(scope, volume)
        for index in later_steps:
            inspect.touch(0)
            if index <= indices[x]:
                continue
            v = trace_var[index]
            # Dict insertion order equals the numerical live-list order:
            # initial occurrences, minus consumed IDs, plus appended messages.
            bucket_ids = tuple(incident.get(v, ()))
            if not bucket_ids:
                continue
            bucket = [live[tid][0] for tid in bucket_ids]
            union, products = _product(bucket, inspect)
            output = tuple(u for u in union if u != v)
            union_volume = inspect.volume(union)
            output_volume = inspect.reduced_volume(output, union_volume // inspect.cards[v])
            # Conservative ndarray payload reserve: retain all current inputs,
            # four full product buffers and four reduced/rescaled buffers.
            # Boolean masks are overcharged as floats. This does not price
            # retained traces, the Q output, Python objects or NumPy internals.
            a["replay_peak_array_entries"] = max(a["replay_peak_array_entries"],
                live_entries + 4 * union_volume + 4 * output_volume)
            p["mul"] += products
            p["reduction_add"] += union_volume - output_volume
            a["exponent_integer_add"] += len(bucket)
            a["replay_eliminations"] += 1
            rescale(output)
            for tid in bucket_ids:
                scope, volume = live.pop(tid)
                live_entries -= volume
                for u in scope:
                    inspect.touch(0)
                    del incident[u][tid]
            if capture is not None:
                from .retained import ReplayStep
                operations.append(ReplayStep(v, bucket_ids, next_id, union, output, union_volume))
            append(output, output_volume)
        final_scopes = [scope for scope, _ in live.values()]
        union, products = _product(final_scopes, inspect)
        if set(union) != set(boundary) | {x}:
            raise WorkRefused("replay output does not match boundary plus target")
        a["replay_peak_array_entries"] = max(a["replay_peak_array_entries"],
            live_entries + 8 * inspect.volume(union))
        p["mul"] += products
        a["exponent_integer_add"] += len(live)
        rescale(union)
        entries = inspect.volume(union)
        p["mul"] += entries                 # exponent alignment into Q
        p["ldexp"] += 1                     # one scalar alignment scale
        a["output_writes"] += entries
        if capture is not None:
            from .retained import ReplayPlan
            capture.append(ReplayPlan.create(x, indices[x], tuple(source_indices),
                tuple(source_scopes), tuple((u, inspect.cards[u]) for u in sorted(set(union) | set(interior))),
                tuple(sorted(block.facs)), boundary, tuple(operations), tuple(live), union,
                tuple(sorted(indices.items())),
                tuple((tuple(f.scope), tuple(sorted(f.facs))) for f in snapshot)))
    a["replay_array_reserve_bytes"] = 8 * a["replay_peak_array_entries"]
    record = _record("legacy_aligned_numerators", p, a, inspect)
    record["replay_array_reserve_scope"] = (
        "conservative live-input/product/sum/rescale/mask payload; excludes retained "
        "trace, final output table, Python metadata and NumPy internal workspace")
    return record


def legacy_work(*args, **kwargs):
    """Compatibility pricing entry point into the shared retained compiler."""
    return compile_retained(*args, **kwargs)


def _checked_tape(program, inspect):
    if program is None:
        raise WorkRefused("shared kernel has no completed bound program")
    inspect.touch(sum(len(getattr(program, key)) for key in (
        "cards", "source_scopes", "order", "targets", "steps", "roots", "consumer_ids",
        "requested_steps", "needed_steps", "needed_message_ids", "required_roots")))
    program_cards = dict(program.cards)
    if (len(program_cards) != len(program.cards) or program.retained_scope
            or any(type(v) is not int or type(c) is not int
                   or v not in inspect.cards or inspect.cards[v] != c
                   for v, c in program_cards.items())):
        raise WorkRefused("shared program cards or retained scope disagree")
    scopes = [inspect.scope(s) for s in program.source_scopes]
    referenced = set(program.order) | set(program.targets)
    referenced.update(v for scope in scopes for v in scope)
    if not referenced.issubset(program_cards):
        raise WorkRefused("program omits a referenced cardinality")
    nsource = len(scopes)
    live = list(range(nsource))
    steps = list(program.steps)
    consumers = [None] * nsource
    next_step = 0
    if len(set(program.order)) != len(program.order):
        raise WorkRefused("repeated elimination variable")
    for oi, v in enumerate(program.order):
        if type(v) is not int or v not in inspect.cards:
            raise WorkRefused("invalid elimination variable")
        inspect.touch(sum(len(scopes[i]) + 1 for i in live))
        bucket = tuple(i for i in live if v in scopes[i])
        if not bucket:
            continue
        if next_step >= len(steps):
            raise WorkRefused("program omits a forward bucket")
        step = steps[next_step]
        union, _ = _product([scopes[i] for i in bucket], inspect)
        output = tuple(u for u in union if u != v)
        outid = nsource + next_step
        if (step.index != next_step or step.order_index != oi or step.var != v
                or step.input_ids != bucket or step.output_id != outid
                or step.union != union or step.output_scope != output
                or step.volume != inspect.volume(union)
                or step.output_volume != inspect.volume(output)):
            raise WorkRefused("program differs from ordered physical buckets")
        for i in bucket:
            consumers[i] = outid
        consumers.append(None)
        scopes.append(output)
        live = [i for i in live if i not in bucket] + [outid]
        next_step += 1
    if (next_step != len(steps) or tuple(live) != program.roots
            or any(scopes[i] for i in live) or tuple(consumers) != program.consumer_ids):
        raise WorkRefused("program has incomplete steps, non-scalar roots or wrong consumers")
    if (len(set(program.targets)) != len(program.targets)
            or any(type(v) is not int or v not in program.order for v in program.targets)):
        raise WorkRefused("program targets do not belong to its order")
    requested = frozenset(s.index for s in steps if s.var in program.targets)
    if len(requested) != len(program.targets):
        raise WorkRefused("requested variable has no physical bucket")
    needed = set()
    for index in requested:
        node = steps[index].output_id
        while node is not None and node not in needed:
            inspect.touch()
            needed.add(node)
            node = consumers[node]
    if (program.requested_steps != requested or program.needed_message_ids != needed
            or program.needed_steps != {i - nsource for i in needed}
            or program.required_roots != set(live).intersection(needed)):
        raise WorkRefused("program demand closure is inconsistent")
    return scopes, steps, nsource


def shared_work(program, cards, boundary_rows, *, poll=None):
    """Count one complete boundary-materialized SharedBlock execution.

    Source scopes are the program's *boundary-restricted* scopes. Empty demand
    means the caller skips response recovery entirely, not that an empty query
    sent to SharedBlock.responses would itself skip its forward mass work.
    """
    inspect = _Inspection(cards, poll=poll)
    if type(boundary_rows) is not int or boundary_rows <= 0:
        raise WorkRefused("boundary row count must be a positive integer")
    if program is None:
        raise WorkRefused("shared kernel has no completed bound program")
    if not program.targets:
        return _empty("shared_conditional_responses", inspect)
    scopes, steps, nsource = _checked_tape(program, inspect)
    p = {key: 0 for key in PRIMARY_CATEGORIES}
    a = dict(rescale_entries=0, rescale_rows=0, rescale_calls=0,
             max_scan_entries=0, min_scan_entries=0, log2=0, exp2=0,
             floor=0, ceil=0, exponent_float_add_sub=0, range_integer_add=0,
             source_copy_entries=0, output_writes=0, forward_steps=len(steps),
             reverse_steps=len(program.needed_steps), requested_variables=len(program.targets),
             root_seeds=len(program.required_roots), child_adjoints=0)

    def rescale(scope):
        volume = inspect.volume(scope)
        p["mul"] += volume
        a["rescale_entries"] += volume
        a["max_scan_entries"] += volume
        a["min_scan_entries"] += volume
        a["rescale_rows"] += 1
        a["rescale_calls"] += 1
        a["log2"] += 2
        a["exp2"] += 1
        a["floor"] += 1
        a["ceil"] += 1
        a["range_integer_add"] += 1
        a["exponent_float_add_sub"] += 1

    for scope in scopes[:nsource]:
        a["source_copy_entries"] += inspect.volume(scope)
        rescale(scope)
    for step in steps:
        _, products = _product([scopes[i] for i in step.input_ids], inspect)
        p["mul"] += products
        p["reduction_add"] += step.volume - step.output_volume
        a["range_integer_add"] += len(step.input_ids) - 1
        a["exponent_float_add_sub"] += len(step.input_ids)
        rescale(step.output_scope)
    roots = program.roots
    k = len(roots)
    p["mul"] += k + 2 * max(0, k - 1)  # root from ones, both prefix/suffix chains
    a["range_integer_add"] += max(0, k - 1)
    a["exponent_float_add_sub"] += k
    rescale(())
    for i, root in enumerate(roots):
        if root in program.required_roots:
            p["mul"] += int(i > 0) + int(i + 1 < k)
            a["exponent_float_add_sub"] += 1
            rescale(())
    for step in reversed(steps):
        if step.index not in program.needed_steps:
            continue
        inputs = [scopes[i] for i in step.input_ids]
        _, prefix = _product(inputs, inspect)
        _, suffix = _product(list(reversed(inputs)), inspect)
        p["mul"] += prefix + suffix
        a["range_integer_add"] += len(inputs)  # bucket ranges plus derivative
        if step.index in program.requested_steps:
            states = inspect.cards[step.var]
            p["mul"] += step.volume
            p["reduction_add"] += step.volume - states
            p["div"] += states
            p["ldexp"] += states
            a["exponent_float_add_sub"] += 2
            a["output_writes"] += states
        for i, tid in enumerate(step.input_ids):
            if tid not in program.needed_message_ids or not scopes[tid]:
                continue
            terms = [step.output_scope]
            if i:
                terms.append(tuple(sorted(set().union(*map(set, inputs[:i])))))
            if i + 1 < len(inputs):
                terms.append(tuple(sorted(set().union(*map(set, inputs[i + 1:])))))
            _, products = _product(terms, inspect)
            p["mul"] += products
            p["reduction_add"] += step.volume - inspect.volume(scopes[tid])
            a["exponent_float_add_sub"] += 2
            a["child_adjoints"] += 1
            rescale(scopes[tid])
    # Calls/steps are execution structure, not per-row scalar volumes.
    structural = {key: a[key] for key in ("rescale_calls", "forward_steps", "reverse_steps",
                                        "requested_variables", "root_seeds", "child_adjoints")}
    p = {key: value * boundary_rows for key, value in p.items()}
    a = {key: value * boundary_rows for key, value in a.items()}
    a.update(structural)
    a["boundary_rows"] = boundary_rows
    return _record("shared_conditional_responses", p, a, inspect)
