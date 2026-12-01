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
"""

from collections.abc import Mapping


SCHEMA = "recovery-scope-work-1"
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


class _Inspection:
    def __init__(self, cards, *, poll=None):
        self.visits = 0
        if poll is not None and not callable(poll):
            raise WorkRefused("inspection poll must be callable")
        self.poll = poll
        self.touch(0)
        self.cards = dict(cards) if isinstance(cards, Mapping) else dict(enumerate(cards))
        self.touch(len(self.cards))
        if any(type(v) is not int or v < 0 or type(c) is not int or c <= 0
               for v, c in self.cards.items()):
            raise WorkRefused("invalid cardinality map")

    def touch(self, count=1):
        if self.poll is not None:
            self.poll()
        self.visits += count
        if self.visits > MAX_INSPECTION_ITEMS:
            raise WorkRefused("scope inspection limit exceeded")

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
        self.touch(len(scope) + 1)
        value = 1
        for v in scope:
            value *= self.cards[v]
            if value.bit_length() > MAX_COUNT_BITS:
                raise WorkRefused("dense volume exceeds count domain")
        return value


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
                inspection_visits=inspection.visits,
                meaning="derived scalar array-operation volumes, not measured instructions or seconds")


def _empty(method, inspection):
    return _record(method, {key: 0 for key in PRIMARY_CATEGORIES}, {}, inspection, no_work=True)


def _product(scopes, inspection):
    if not scopes:
        raise WorkRefused("empty numerical product is unsupported")
    union = set(scopes[0])
    count = 0
    for scope in scopes[1:]:
        inspection.touch(len(scope) + 1)
        union.update(scope)
        count += inspection.volume(union)
    return tuple(sorted(union)), count


def legacy_work(block, targets, cards, trace_ft, trace_var, step_of, *, poll=None):
    """Count current per-target replay through aligned numerator storage.

    ``trace_ft`` is the actual retained FT snapshot sequence; provenance and
    input order follow recover_query_table_float exactly. Its numerical arrays
    are not inspected here. Unsupported layouts refuse rather than guessing.
    """
    inspect = _Inspection(cards, poll=poll)
    interior = tuple(block.interior)
    inspect.touch(len(interior))
    if len(set(interior)) != len(interior):
        raise WorkRefused("aliased or repeated interior variables")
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

    for x in chosen:
        inspect.touch(len(trace_ft[indices[x]]))
        live = [inspect.scope(f.scope) for f in trace_ft[indices[x]] if f.facs <= block.facs]
        for index in sorted(indices[u] for u in interior if indices[u] > indices[x]):
            v = trace_var[index]
            inspect.touch(sum(len(scope) + 1 for scope in live))
            bucket = [scope for scope in live if v in scope]
            if not bucket:
                continue
            live_entries = sum(inspect.volume(scope) for scope in live)
            live = [scope for scope in live if v not in scope]
            union, products = _product(bucket, inspect)
            output = tuple(u for u in union if u != v)
            # Conservative ndarray payload reserve: retain all current inputs,
            # four full product buffers and four reduced/rescaled buffers.
            # Boolean masks are overcharged as floats. This does not price
            # retained traces, the Q output, Python objects or NumPy internals.
            a["replay_peak_array_entries"] = max(a["replay_peak_array_entries"],
                live_entries + 4 * inspect.volume(union) + 4 * inspect.volume(output))
            p["mul"] += products
            p["reduction_add"] += inspect.volume(union) - inspect.volume(output)
            a["exponent_integer_add"] += len(bucket)
            a["replay_eliminations"] += 1
            rescale(output)
            live.append(output)
        union, products = _product(live, inspect)
        if set(union) != set(boundary) | {x}:
            raise WorkRefused("replay output does not match boundary plus target")
        a["replay_peak_array_entries"] = max(a["replay_peak_array_entries"],
            sum(inspect.volume(scope) for scope in live) + 8 * inspect.volume(union))
        p["mul"] += products
        a["exponent_integer_add"] += len(live)
        rescale(union)
        entries = inspect.volume(union)
        p["mul"] += entries                 # exponent alignment into Q
        p["ldexp"] += 1                     # one scalar alignment scale
        a["output_writes"] += entries
    a["replay_array_reserve_bytes"] = 8 * a["replay_peak_array_entries"]
    record = _record("legacy_aligned_numerators", p, a, inspect)
    record["replay_array_reserve_scope"] = (
        "conservative live-input/product/sum/rescale/mask payload; excludes retained "
        "trace, final output table, Python metadata and NumPy internal workspace")
    return record


def _checked_tape(program, inspect):
    if program is None:
        raise WorkRefused("shared kernel has no completed bound program")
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
    inspect.touch(len(steps) + nsource)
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
