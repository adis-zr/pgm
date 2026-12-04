"""Bounded, read-only structural inspection for the public switchboard.

The inspector never constructs an inference model or normalizes a factor. Its
facts can screen a backend; the backend still checks its own applicability.
Numeric tokens are validated lexically, so a positive tiny decimal is never
mistaken for zero because of a floating-point conversion.
"""
from __future__ import annotations

import hashlib
import heapq
import math
from pathlib import Path
import re
import time

from ..runtime.cost_receipts import Sequence


class PlanningRefused(Exception):
    """A typed inspection failure, retaining the inventory when available."""

    def __init__(self, kind, reason, inventory=None, metadata=None):
        self.kind = kind
        self.reason = reason
        self.inventory = inventory if inventory is not None else []
        self.metadata = metadata if metadata is not None else {}
        super().__init__(f"{kind}: {reason}")


_WORDS = re.compile(rb"\S+")
_INT = re.compile(rb"[+]?[0-9]+\Z")
_SIGNED_INT = re.compile(rb"[+-]?[0-9]+\Z")
_DECIMAL = re.compile(rb"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z")
_SPACE = b" \t\r\n\v\f"


class _Context:
    def __init__(self, deadline, memory_bytes):
        self.deadline = deadline
        self.cap = memory_bytes
        self.used = 0
        self.meta = {}
        self.inventory = []

    def fail(self, kind, reason):
        raise PlanningRefused(kind, reason, self.inventory, self.meta)

    def poll(self, stage, deadline=None):
        if time.monotonic() >= (self.deadline if deadline is None else deadline):
            self.fail("DEADLINE", stage)

    def charge(self, amount, stage):
        if amount < 0 or amount > self.cap - self.used:
            self.fail("MEMORY", f"{stage}: {amount} bytes against {self.cap-self.used} remaining")
        self.used += amount


class _Tokens:
    def __init__(self, path, context):
        self.path = Path(path)
        self.context = context
        self.chunk_size = min(65536, max(128, context.cap // 128))
        self.max_token_chars = min(65536, max(128, context.cap // 64))
        self.digest = hashlib.sha256()
        self.bytes_read = 0
        self._iterator = self._tokens()

    def _tokens(self):
        carry = b""
        try:
            with self.path.open("rb") as stream:
                while True:
                    self.context.poll("while reading source bytes")
                    block = stream.read(self.chunk_size)
                    if not block:
                        if carry:
                            yield carry
                        return
                    self.digest.update(block)
                    self.bytes_read += len(block)
                    data = carry + block
                    carry = b""
                    for match in _WORDS.finditer(data):
                        token = match.group()
                        if len(token) > self.max_token_chars:
                            self.context.fail("BITS", "numeric/source token exceeds admitted character count")
                        if match.end() == len(data) and data[-1:] not in _SPACE:
                            carry = token
                            break
                        yield token
        except OSError as exc:
            self.context.fail("INVALID_TASK", f"cannot read {self.path.name}: {exc}")

    def next(self, what):
        self.context.poll("while parsing " + what)
        try:
            return next(self._iterator)
        except StopIteration:
            self.context.fail("INVALID_TASK", "truncated " + what)

    def integer(self, what, limit=None):
        token = self.next(what)
        if not _INT.fullmatch(token):
            self.context.fail("INVALID_TASK", "invalid integer for " + what)
        significant = token.lstrip(b"+0") or b"0"
        if len(significant) > 19:
            self.context.fail("BITS", "integer exceeds 63-bit inspection domain: " + what)
        value = int(significant)
        if value > (1 << 63) - 1:
            self.context.fail("BITS", "integer exceeds 63-bit inspection domain: " + what)
        if limit is not None and value > limit:
            self.context.fail("INVALID_TASK", "out-of-range " + what)
        return value

    def finish(self):
        self.context.poll("at source end")
        if next(self._iterator, None) is not None:
            self.context.fail("INVALID_TASK", "unexpected trailing source token")


def _number(token, context):
    """Return (exactly_zero, conservative numerator+denominator bit estimate)."""
    if token.isdigit():
        # Most external factor tables contain many literal 0/1 entries.
        # Their lexical validation and the SAME conservative payload estimate
        # need no regular expression, exponent split or decimal reconstruction.
        zero = not token.strip(b"0")
        negative = False
        bits = 4 * (len(token) + 1)
    elif b"/" in token:
        parts = token.split(b"/")
        if len(parts) != 2 or not all(_SIGNED_INT.fullmatch(p) for p in parts):
            context.fail("INVALID_TASK", "invalid rational factor value")
        numerator, denominator = parts
        num = numerator.lstrip(b"+-0")
        den = denominator.lstrip(b"+-0")
        if not den:
            context.fail("INVALID_TASK", "zero rational denominator")
        negative = numerator.startswith(b"-") != denominator.startswith(b"-")
        zero = not num
        bits = 4 * (max(1, len(num)) + len(den))
    else:
        if not _DECIMAL.fullmatch(token):
            context.fail("INVALID_TASK", "invalid decimal factor value")
        # Decimal points without exponents do not require case folding or
        # exponent parsing.  The regex above still defines the accepted grammar.
        if b"e" in token or b"E" in token:
            mantissa, separator, exponent = token.lower().partition(b"e")
        else:
            mantissa, separator, exponent = token, b"", b""
        exponent_value = 0
        if separator:
            significant = exponent.lstrip(b"+-0") or b"0"
            if len(significant) > 9:
                context.fail("BITS", "decimal exponent exceeds admitted rational bit estimate")
            exponent_value = int(significant) * (-1 if exponent.startswith(b"-") else 1)
        digits = mantissa.lstrip(b"+-").replace(b".", b"")
        zero = not digits.strip(b"0")
        negative = mantissa.startswith(b"-")
        fractional_digits = len(mantissa.partition(b".")[2])
        bits = 4 * (max(1, len(digits)) + abs(exponent_value - fractional_digits) + 1)
    if negative and not zero:
        context.fail("INVALID_TASK", "negative factor value")
    if bits > min(1 << 20, max(128, context.cap // 16)):
        context.fail("BITS", "factor value exceeds admitted rational bit estimate")
    return zero, bits


def _evidence(path, explicit, cards, context):
    if not explicit and not path.exists():
        return {}, hashlib.sha256(b"0").hexdigest(), 0
    tokens = _Tokens(path, context)
    count = tokens.integer("evidence count", len(cards))
    context.charge(count * 112, "evidence map")
    evidence = {}
    for _ in range(count):
        variable = tokens.integer("evidence variable", len(cards)-1)
        state = tokens.integer("evidence state", cards[variable]-1)
        if variable in evidence:
            context.fail("INVALID_TASK", "duplicate evidence variable")
        evidence[variable] = state
    tokens.finish()
    return evidence, tokens.digest.hexdigest(), tokens.bytes_read


class _SupportHint:
    """Exact lexical-support hint, not an inference or reduction certificate.

    Evidence-compatible positive rows reveal a missing free-variable state or
    a complete bijection on two equal domains. The backend must independently
    check and perform any proposed reduction on the bound rational source.
    """

    def __init__(self, scope, cards, evidence, context):
        self.context = context
        # Masks and temporary shifted bits are admitted before allocation.
        self.charge = 256 + len(scope) * 192 + sum(
            6 * ((cards[v] + 7) // 8 + 32) for v in scope if v not in evidence)
        context.charge(self.charge, "optional exact support-hint masks")
        self.free = []
        self.observed = []
        stride = 1
        for v in reversed(scope):
            context.poll("optional support-hint axes")
            if v in evidence:
                self.observed.append((stride, cards[v], evidence[v]))
            else:
                self.free.append((stride, cards[v], (1 << cards[v]) - 1))
            stride *= cards[v]
        self.masks = [0] * len(self.free)
        self.pair_card = (self.free[0][1] if len(self.free) == 2
                          and self.free[0][1] == self.free[1][1] else None)
        self.positive = 0
        self.active = bool(self.free)

    def observe(self, index, positive):
        if not positive or not self.active:
            return
        for axis, (stride, card, state) in enumerate(self.observed):
            if not axis % 64:
                self.context.poll("optional support-hint evidence")
            if (index // stride) % card != state:
                return
        self.positive += 1
        complete = True
        for axis, (stride, card, full) in enumerate(self.free):
            if not axis % 64:
                self.context.poll("optional support-hint free states")
            if self.masks[axis] != full:
                self.masks[axis] |= 1 << ((index // stride) % card)
            complete &= self.masks[axis] == full
        if complete and (self.pair_card is None or self.positive > self.pair_card):
            self.active = False

    def finish(self):
        restricted = any(mask != axis[2] for mask, axis in zip(self.masks, self.free))
        bijective = (self.pair_card is not None and self.positive == self.pair_card
                     and not restricted)
        self.context.used -= self.charge
        return restricted, bijective


def _structure(cards, evidence, scopes, source_entries, context, query_variables=None):
    n = len(cards)
    context.charge(n * 512 + 128, "structural graph vertices and union-find")
    parent = list(range(n))
    sizes = [1] * n

    def find(v):
        while parent[v] != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v

    def union(u, v):
        u, v = find(u), find(v)
        if u == v:
            return False
        if sizes[u] < sizes[v]:
            u, v = v, u
        parent[v] = u
        sizes[u] += sizes[v]
        return True

    factor_forest = True
    pairwise = all(len(scope) <= 2 for scope in scopes)
    edges = set()
    for scope in scopes:
        context.poll("while inspecting factor graph")
        if len(scope) > 1:
            for v in scope[1:]:
                if not union(scope[0], v):
                    factor_forest = False
        if pairwise and len(scope) == 2:
            edge = (min(scope), max(scope))
            if edge not in edges:
                context.charge(192, "unique pair edge and adjacency")
                edges.add(edge)
    free = []
    for v in range(n):
        if (v & 255) == 0:
            context.poll("while listing free variables")
        if v not in evidence:
            free.append(v)
    groups = {}
    for v in free:
        if (v & 255) == 0:
            context.poll("while grouping components")
        groups.setdefault(find(v), []).append(v)
    result = dict(forest_factor_graph=factor_forest, pairwise_forest=False,
                  effective_pairwise=pairwise, component_sizes=[len(g) for g in groups.values()],
                  binary_pairwise=False, binary_pairwise_bipartite=False, bipartition_sizes=[], stream_work=None,
                  stream_native_admissible=False)
    if not pairwise:
        return result
    adjacency = {v: [] for v in free}
    for edge_index, (u, v) in enumerate(edges):
        if (edge_index & 255) == 0:
            context.poll("while building pair adjacency")
        adjacency[u].append(v)
        adjacency[v].append(u)
    result["simple_edges"] = len(edges)
    result["pairwise_forest"] = len(edges) == len(free) - len(groups)
    if any(cards[v] != 2 for v in free):
        return result
    result["binary_pairwise"] = True
    colors = {}
    pairs = []
    selected = None
    projection_charge = len(cards)*96 + len(groups)*2048 + 256
    if query_variables is not None:
        if context.used + projection_charge <= context.cap:
            context.charge(projection_charge, "stream query membership and retained cost records")
            selected = set(query_variables).intersection(free)
        else:
            result["stream_query_forecast_refusal"] = "MEMORY: optional mask forecast unavailable"
    if selected is not None and len(selected) == len(free):
        selected = None
    projection = [] if selected is not None else None
    valid = True
    work = source_entries
    native_memory = 0
    query_memory = 0
    event_max = 0
    native_ok = True
    for start in free:
        if start in colors:
            continue
        colors[start] = 0
        stack = [start]
        counts = [0, 0]
        sides = [[], []] if projection is not None else None
        while stack:
            context.poll("while checking bipartiteness")
            v = stack.pop()
            counts[colors[v]] += 1
            if sides is not None:
                sides[colors[v]].append(v)
            for w in adjacency[v]:
                if w not in colors:
                    colors[w] = 1 - colors[v]
                    stack.append(w)
                elif colors[w] == colors[v]:
                    valid = False
        m, k = sorted(counts)
        pairs.append([m, k])
        if m > 62:
            native_ok = False
            work = None
            continue
        if sides is not None:
            from .stream_cost import arithmetic_counts
            # Match stream._prepare: sorted sides, swapping only if the first
            # is larger; equal sides keep the color rooted at the smallest ID.
            aa, bb = map(sorted, sides)
            if len(aa) > len(bb):
                aa, bb = bb, aa
            projection.append(arithmetic_counts(m, k,
                [i for i, v in enumerate(aa) if v in selected],
                [i for i, v in enumerate(bb) if v in selected]))
        if work is not None:
            work += (1 << m) * (8 * (m + k) + 4)
        treebase = 1 << m.bit_length()
        event = (2*k+1)*(2*treebase) + (1 << m)*((2*k+1)*(treebase.bit_length()+1)+8*k+2*m+8)
        memory = 2*k*(2*treebase*16+128) + 4*m*k*8 + 256*(m+k+1)
        query_memory = max(query_memory, memory + (m+k+24 if projection is not None and not projection[-1]["full_component"] else 0))
        event_max = max(event_max, event)
        native_memory = max(native_memory, memory)
        native_ok &= (k <= 2**28 and m*k <= ((1 << 31)-1)//4 and event < 1 << 64
                      and memory <= min(512 << 20, context.cap))
    result.update(binary_pairwise_bipartite=valid, bipartition_sizes=pairs,
                  stream_work=work if valid else None,
                  stream_native_admissible=bool(valid and native_ok),
                  stream_native_memory_bytes=native_memory,
                  stream_native_event_bound=event_max)
    if projection is not None and valid and native_ok:
        result["stream_query_forecast"] = dict(
            components=projection, query_variables=sorted(selected),
            full_arithmetic=sum(p["full_arithmetic"] for p in projection),
            retained_arithmetic=sum(p["retained_arithmetic"] for p in projection),
            full_scheduling_units=sum(p["full_scheduling_units"] for p in projection),
            projected_scheduling_units=sum(p["projected_scheduling_units"] for p in projection),
            native_memory_bytes=query_memory,
            native_admissible=query_memory <= min(512 << 20, context.cap),
            source_preparation="unchanged; invariance recognition is separately charged inside execution and excluded from this arithmetic forecast",
            memory="legacy full workspace plus query mask and counters; optional invariance metadata is separately admitted with legacy fallback",
            role="scheduling heuristic from exact legacy arithmetic ratio; adaptive arithmetic-only upper bound, not a whole-work, time or accuracy guarantee")
    return result


def _forecast_order(cards, evidence, scopes, source_entries, context, deadline, heuristic, query_variables=None):
    """Incremental elimination priorities with bounded stale-heap storage.

    A min-product score changes only for neighbors of the eliminated vertex.
    Weighted min-fill additionally changes at neighbors of those neighbors,
    because new fill edges can join two of their incident vertices. Neither
    score is a correctness certificate; both orders use identical physical
    work and memory pricing after selecting each elimination.
    """
    context.poll("before optional physical forecast", deadline)
    base_charge = context.used
    retained_charge = len(cards) * (160 if query_variables is not None else 64) + 2048
    context.charge(retained_charge, "retained physical order and forecast record")
    complete = False
    try:
        free = [v for v in range(len(cards)) if v not in evidence]
        selected = None if query_variables is None else set(query_variables).intersection(free)
        if selected is not None and len(selected) == len(free):
            selected = None
        result = _forecast_heap(cards, free, scopes, source_entries, context, deadline, heuristic, selected)
        complete = True
        return result
    finally:
        # Every temporary graph, heap and scoring array belongs to this pass.
        # A successful result keeps only its complete order/summary charge.
        context.used = base_charge + (retained_charge if complete else 0)


def _forecast_heap(cards, free, scopes, source_entries, context, deadline, heuristic, selected=None):
    if heuristic not in {"min_product", "weighted_min_fill"}:
        raise ValueError("unknown physical order heuristic")
    context.charge(len(free) * 256, "optional primal graph vertices")
    adj = {v: set() for v in free}
    for scope in scopes:
        context.poll("optional source cliques", deadline)
        for u in scope:
            context.poll("optional source clique row", deadline)
            for v in scope:
                if u != v and v not in adj[u]:
                    context.charge(64, "optional primal graph edge")
                    adj[u].add(v)
    order, sp, so, mp, mo = [], 0, 0, 0, 0
    # Only query-aware forecasts retain separator pointers. They are temporary,
    # admitted before allocation, and never weaken global forward work pricing.
    query_buckets = [] if selected is not None else None
    max_volume = (1 << 63) - 1
    # At most this many stale/current heap entries can coexist. Rebuilding
    # shares the existing score tuples and has a separately admitted pointer
    # array; it never grows with the number of eliminated vertices.
    heap_capacity = 2 * len(free) + 1
    context.charge(heap_capacity * 256 + len(free) * 192 + 256,
                   "priority tuples, current keys, touched set and heap rebuild scratch")
    scores = 0
    pair_visits = 0
    rebuilds = 0
    peak_heap = 0

    def score(v):
        nonlocal scores, pair_visits
        context.poll("optional order candidate", deadline)
        scores += 1
        neighbors = adj[v]
        volume = cards[v]
        for i, u in enumerate(neighbors):
            if not i % 64:
                context.poll("optional order product", deadline)
            volume *= cards[u]
            if volume > max_volume:
                volume = max_volume + 1
                break
        if heuristic == "min_product":
            return volume, v
        fill = 0
        # The scratch allowance above covers a neighbor pointer list.
        ordered = sorted(neighbors)
        for i, u in enumerate(ordered):
            context.poll("optional min-fill row", deadline)
            for w in ordered[i+1:]:
                pair_visits += 1
                if not pair_visits % 64:
                    context.poll("optional min-fill pair", deadline)
                if w not in adj[u]:
                    fill += cards[u] * cards[w]
        return fill, volume, v

    keys = {v: score(v) for v in free}
    heap = list(keys.values())
    heapq.heapify(heap)
    peak_heap = len(heap)

    def push(key):
        nonlocal heap, rebuilds, peak_heap
        if len(heap) >= heap_capacity:
            context.poll("optional priority heap rebuild", deadline)
            heap = list(keys.values())
            heapq.heapify(heap)
            rebuilds += 1
        heapq.heappush(heap, key)
        peak_heap = max(peak_heap, len(heap))

    while adj:
        context.poll("optional heap elimination", deadline)
        key = heapq.heappop(heap)
        v = key[-1]
        if v not in keys or key != keys[v]:
            continue
        product = key[-2]
        if product > max_volume:
            reason = ("every remaining elimination bag exceeds the 63-bit inspection forecast"
                      if heuristic == "min_product" else
                      "selected weighted-min-fill bag exceeds the 63-bit inspection forecast")
            context.fail("FORECAST", reason)
        del keys[v]
        out = product // cards[v]
        sp += product; so += out; mp = max(mp, product); mo = max(mo, out)
        neighbors = adj[v]
        if query_buckets is not None:
            context.charge(128 + 8 * len(neighbors), "query forecast bucket and separator pointers")
            query_buckets.append((v, product, tuple(neighbors)))
        for u in neighbors:
            context.poll("optional fill admission", deadline)
            for pair_index, w in enumerate(neighbors):
                if not pair_index % 64:
                    context.poll("optional fill edge admission", deadline)
                if u != w and w not in adj[u]:
                    context.charge(64, "optional fill edge")
                    adj[u].add(w)
            adj[u].discard(v)
        del adj[v]
        order.append(v)
        touched = set(neighbors)
        if heuristic == "weighted_min_fill":
            for u in neighbors:
                context.poll("optional min-fill affected vertices", deadline)
                touched.update(adj[u])
        for u in sorted(touched):
            if u in keys:
                keys[u] = score(u)
                push(keys[u])
    states = sum(cards[v] for v in free)
    # Same physical payload expression as the existing HP forecast, documented
    # here without importing its native/scipy stack. This is an estimate only.
    estimated_bytes = 10 * (so + source_entries + 2*mo + 2*mp) + (64 << 20) + 1200*states
    result = dict(order=order, sum_product=sp, max_product=mp, sum_output=so,
                max_output=mo, source_entries=source_entries, states=states,
                native_bytes_estimate=estimated_bytes,
                order_heuristic=heuristic,
                order_search=dict(score_evaluations=scores, fill_pair_visits=pair_visits,
                                  heap_capacity=heap_capacity, peak_heap_entries=peak_heap,
                                  heap_rebuilds=rebuilds),
                note="scope-only physical forecast; not a support-size or runtime certificate")
    if query_buckets is not None:
        # The full order and its conservative all-output price are complete.
        # Query discounting is optional: its local resource refusal must not
        # discard that incumbent. The caller still re-admits returned work
        # against the real execution deadline and memory allowance.
        try:
            context.charge(448 * len(free) + 1024, "query forecast rank, consumer map and reverse closure")
            rank = {v: i for i, v in enumerate(order)}
            consumer = {}
            for v, product, separator in query_buckets:
                context.poll("query forecast consumer links", deadline)
                consumer[v] = min(separator, key=rank.__getitem__) if separator else None
            from .computation import ancestor_closure
            needed = ancestor_closure(consumer, selected,
                poll=lambda: context.poll("query forecast shared reverse closure", deadline))
            reverse = 0
            count = 0
            for v, product, separator in query_buckets:
                context.poll("query forecast reverse ancestor closure", deadline)
                if v in needed:
                    reverse += product
                    count += 1
            discount = dict(full_sum_product=sp, forward_volume=sp,
                            selected_reverse_volume=reverse, query_reverse_buckets=count,
                            query_variables=sorted(selected),
                            sum_product=(sp + reverse + 1) // 2,
                            query_dependency_plan=dict(
                                schema="bucket-demand-closure-1", forward_buckets=len(query_buckets),
                                reverse_buckets=count, omitted_reverse_buckets=len(query_buckets)-count,
                                all_forward_retained=True, global_mass_required=True,
                                lowering="free-variable forest; native observed unit buckets are outside this volume proxy"),
                            query_work_note="forward-equivalent scheduling units: ceil((full forward + selected reverse)/2); heuristic only; full memory retained")
        except PlanningRefused as exc:
            if exc.kind not in {"DEADLINE", "MEMORY"}:
                raise
            result["query_discount_refusal"] = dict(
                kind=exc.kind, reason=exc.reason[:240], retained="full_work_forecast")
        else:
            # Commit the discounted price and its query identity together.
            # Incomplete closure metadata never accompanies the full price.
            result.update(discount)
    return result


def _forecast(cards, evidence, scopes, source_entries, context, deadline, query_variables=None):
    """Same min-product order/tie-break as the full-scan reference, incrementally maintained."""
    return _forecast_order(cards, evidence, scopes, source_entries, context, deadline, "min_product", query_variables)


def _model_forecast_inputs(model, context):
    context.poll("in-memory physical forecast entry")
    cards = model["cards"]
    evidence = model.get("evidence", {})
    scopes = []
    entries = 0
    context.charge(len(model["factors"]) * 80, "in-memory forecast scope records")
    for factor in model["factors"]:
        context.poll("in-memory forecast source scope")
        context.charge(len(factor["scope"]) * 16, "in-memory forecast source scope entries")
        scope = tuple(v for v in factor["scope"] if v not in evidence)
        scopes.append(scope)
        entries += math.prod(cards[v] for v in scope)
    return cards, evidence, scopes, entries


def forecast_model(model, *, deadline, memory_bytes, query_variables=None):
    """Price a validated in-memory model using the inspector's same order rule.

    This internal helper is for a backend that has already validated the exact
    source or performed a checked reduction. It constructs only an admitted
    temporary graph, never numerical inference tables. Refusals belong to the
    optional plan; they do not establish anything about posterior mass.
    """
    context = _Context(deadline, memory_bytes)
    args = _model_forecast_inputs(model, context)
    incumbent = _forecast(*args, context, deadline, query_variables)
    return _planned_refinement(args, incumbent, deadline, memory_bytes, query_variables)


def _planned_refinement(args, incumbent, deadline, memory_bytes, query_variables):
    # Bound the optional search by the incumbent's work forecast and the
    # existing planning deadline. No execution allowance is consumed later.
    from ..policies.experimental import NATIVE_ROWS_PER_SECOND
    until = min(deadline, time.monotonic() + min(0.5, incumbent["sum_product"] / NATIVE_ROWS_PER_SECOND))
    context = _Context(until, memory_bytes)
    return _refine_inputs(args, incumbent, context, until, memory_bytes, query_variables)


def refine_native_order(model, incumbent, *, deadline, memory_bytes, query_variables=None):
    """Try a bounded weighted-min-fill order without losing a complete plan.

    The caller supplies an already admitted min-product plan and a search
    deadline that reserves its execution allowance. Both orders are priced by
    exactly the same physical-volume expression. An optional failure preserves
    the incumbent; the caller must re-admit the selected plan against the real
    execution deadline. No rational/native operation-count comparison occurs.
    """
    context = _Context(deadline, memory_bytes)
    return _refine_inputs(None, incumbent, context, deadline, memory_bytes, query_variables, model=model)


def _refine_inputs(args, incumbent, context, deadline, memory_bytes, query_variables, model=None):
    started = time.monotonic()
    try:
        context.charge(4096, "optional order refinement diagnostic")
    except PlanningRefused:
        # Even the optional refusal record would exceed its own allowance.
        # Keep the caller-owned complete plan without allocating a replacement.
        return incumbent
    result = dict(incumbent)
    info = dict(heuristic="weighted_min_fill", status="REFUSED", selected="incumbent",
                incumbent_sum_product=incumbent["sum_product"],
                incumbent_native_bytes=incumbent["native_bytes_estimate"])
    candidate = None
    try:
        if args is None:
            args = _model_forecast_inputs(model, context)
        candidate = _forecast_order(*args, context, deadline, "weighted_min_fill", query_variables)
        info["candidate"] = {key: candidate[key] for key in (
            "sum_product", "max_product", "sum_output", "max_output", "native_bytes_estimate", "order_search")}
        if candidate["native_bytes_estimate"] > memory_bytes:
            info.update(kind="MEMORY", reason="optional order exceeds native memory headroom")
        elif (candidate["sum_product"], candidate["native_bytes_estimate"]) < (
                incumbent["sum_product"], incumbent["native_bytes_estimate"]):
            result = candidate
            info.update(status="SELECTED", selected="weighted_min_fill")
        else:
            info.update(status="NO_IMPROVEMENT")
    except (PlanningRefused, TimeoutError, MemoryError) as exc:
        info.update(kind=getattr(exc, "kind", "MEMORY" if isinstance(exc, MemoryError) else "DEADLINE"),
                    reason=str(exc)[:240])
    finally:
        candidate = None
    info["elapsed_s"] = time.monotonic() - started
    result["order_refinement"] = info
    return result


def inspect_model(path, evidence_path=None, *, deadline=math.inf, memory_bytes=3 << 30, forecast=True, query_variables=None,
                  compete=False, requested_queries=None, mode='auto'):
    """Inspect a UAI model without constructing its rational factor tables.

    Missing implicit evidence is the canonical byte string ``b'0'``. Explicit
    evidence paths must exist. ``inventory`` includes observed coordinates;
    ``unobserved_inventory`` matches the existing modern backend convention.
    Optional forecast failure is recorded and does not reject a valid input.
    ``forecast=False`` skips the optional min-product physical forecast (a
    policy that never uses it does not pay for it); the structural facts and
    the binding are unaffected.
    """
    if isinstance(memory_bytes, bool) or not isinstance(memory_bytes, int) or memory_bytes <= 0:
        raise PlanningRefused("INVALID_TASK", "memory_bytes must be a positive integer")
    if deadline is None:
        deadline = math.inf
    if isinstance(deadline, bool) or not isinstance(deadline, (int, float)) or math.isnan(deadline):
        raise PlanningRefused("INVALID_TASK", "deadline must be an absolute monotonic timestamp")
    context = _Context(deadline, memory_bytes)
    started = time.monotonic()
    usage = Sequence('source')
    context.meta['inspection_resources'] = usage.record
    context.poll("inspection entry")
    context.charge(16384 + min(65536, max(128, memory_bytes//128))*6,
                   "streamed parser buffers")
    tokens = _Tokens(path, context)
    kind = tokens.next("UAI kind")
    if kind not in (b"BAYES", b"MARKOV"):
        context.fail("INVALID_TASK", "UAI kind must be BAYES or MARKOV")
    n = tokens.integer("variable count")
    context.charge(n * 64, "cardinality array")
    cards = []
    for _ in range(n):
        card = tokens.integer("cardinality")
        if card < 1:
            context.fail("INVALID_TASK", "cardinality must be positive")
        cards.append(card)
    context.meta.update(kind=kind.decode("ascii"), source_kind=kind.decode("ascii"),
                        cards=cards, max_cardinality=max(cards, default=0), maxcard=max(cards, default=0))
    evidence_file = Path(evidence_path) if evidence_path is not None else Path(str(path)+".evid")
    evidence, evidence_hash, evidence_bytes = _evidence(evidence_file, evidence_path is not None, cards, context)
    context.meta["evidence"] = evidence
    coordinate_count = sum(cards)
    context.charge(coordinate_count * 144, "original coordinate inventory")
    inventory = context.inventory
    unobserved = []
    for v, card in enumerate(cards):
        for a in range(card):
            if (a & 255) == 0:
                context.poll("while constructing original query inventory")
            q = (v, a)
            inventory.append(q)
            if v not in evidence:
                unobserved.append(q)
    nf = tokens.integer("factor count")
    context.charge(nf * 160, "factor scope records")
    scopes, conditioned = [], []
    for _ in range(nf):
        size = tokens.integer("factor arity", n)
        context.charge(size * 96, "scope variables and duplicate check")
        scope = tuple(tokens.integer("factor variable", n-1) for _ in range(size))
        if len(set(scope)) != len(scope):
            context.fail("INVALID_TASK", "duplicate variable in factor scope")
        scopes.append(scope)
        conditioned.append(tuple(v for v in scope if v not in evidence))
    source_entries = zeros = max_bits = max_table = effective_entries = 0
    rational_factors = None
    if compete:
        from .competition import eligible
        if eligible(cards, scopes, evidence):
            from fractions import Fraction
            rational_factors = []
            constants = {b'0': Fraction(0), b'1': Fraction(1)}
    restricted_factors = bijective_factors = 0
    support_hint_refusal = None
    support_hint_peak_bytes = 0
    for scope in scopes:
        rational_values = [] if rational_factors is not None else None
        count = tokens.integer("factor table length")
        product = 1
        for v in scope:
            context.poll("while validating table shape")
            product *= cards[v]
            if product > count:
                context.fail("INVALID_TASK", "factor table length differs from scope cardinalities")
        if product != count:
            context.fail("INVALID_TASK", "factor table length differs from scope cardinalities")
        source_entries += count
        max_table = max(max_table, count)
        effective_entries += math.prod(cards[v] for v in scope if v not in evidence)
        # Existing backends materialize all Fraction entries. Admit their
        # minimum object footprint before consuming a potentially huge table.
        context.charge(count * 96, "source rational-table object estimate")
        support_hint = None
        if forecast and support_hint_refusal is None:
            try:
                # Separate optional ownership: mandatory source admission is
                # never charged for masks it can evict before the next value.
                hint_context = _Context(deadline, context.cap - context.used)
                support_hint = _SupportHint(scope, cards, evidence, hint_context)
                support_hint_peak_bytes = max(support_hint_peak_bytes, context.used + hint_context.used)
            except PlanningRefused as exc:
                if exc.kind != "MEMORY":
                    raise
                # An optional representation hint cannot refuse a valid input.
                # charge() fails before allocating or changing the live charge.
                support_hint_refusal = dict(kind=exc.kind, reason=exc.reason)
        for index in range(count):
            token = tokens.next("factor value")
            zero, bits = _number(token, context)
            zeros += zero
            max_bits = max(max_bits, bits)
            payload = (bits + 7) // 8
            if support_hint is not None and support_hint.context.used > context.cap - context.used - payload:
                support_hint_refusal = dict(kind="MEMORY", reason="optional support masks released before mandatory source payload admission")
                support_hint = None
            context.charge(payload, "source rational payload estimate")
            if rational_values is not None:
                rational_values.append(constants[token] if token in constants else Fraction(token.decode('ascii')))
            if support_hint is not None:
                support_hint.observe(index, not zero)
                support_hint_peak_bytes = max(support_hint_peak_bytes, context.used + support_hint.context.used)
        if support_hint is not None:
            restricted, bijective = support_hint.finish()
            support_hint = None
            restricted_factors += restricted
            bijective_factors += bijective
        if rational_factors is not None:
            rational_factors.append(dict(scope=scope, values=rational_values))
    tokens.finish()
    context.meta.update(binding=dict(model_sha256=tokens.digest.hexdigest(), evidence_sha256=evidence_hash),
                        source_bytes=tokens.bytes_read, evidence_bytes=evidence_bytes,
                        inventory=inventory, unobserved_inventory=unobserved,
                        scopes=scopes, conditioned_scopes=conditioned, n_factors=nf,
                        source_entries=source_entries, effective_entries=effective_entries,
                        max_table_entries=max_table, max_input_bits_estimate=max_bits,
                        hard_zero_entries=zeros, zero_fraction=zeros/source_entries if source_entries else 0.0,
                        support_reduction_hint=bool(restricted_factors or bijective_factors),
                        support_restricted_factors=restricted_factors,
                        support_bijective_factors=bijective_factors,
                        support_hint_evaluated=bool(forecast),
                        support_hint_refusal=support_hint_refusal,
                        support_hint_peak_bytes=support_hint_peak_bytes,
                        max_arity=max(map(len, scopes), default=0),
                        max_effective_arity=max(map(len, conditioned), default=0))
    usage.advance('structure', dict(source_bytes=tokens.bytes_read, factors=nf,
                  entries=source_entries, coordinates=coordinate_count,
                  rational_values=source_entries if rational_factors is not None else 0,
                  support_hints=bool(forecast), restricted_factors=restricted_factors,
                  bijective_factors=bijective_factors))
    context.meta.update(_structure(cards, evidence, conditioned, source_entries, context, query_variables))
    usage.advance('signed_candidate', dict(variables=n, factors=nf))
    base_charge = context.used
    signed = None
    if rational_factors is not None:
        from .competition import signed_candidate
        until = min(deadline, time.monotonic() + min(.1, max(0, deadline-time.monotonic()) / 20))
        signed = signed_candidate(dict(cards=cards, evidence=evidence, factors=rational_factors),
                                  context.meta, requested_queries, until, max(0, context.cap-base_charge))
        context.meta['complete_competition'] = {k:v for k,v in signed.items() if k != 'instructions'}
        if signed.get('status') == 'PLANNED':
            context.meta['_signed_candidate'] = signed
            context.charge(signed['estimate']['query_plan']['descriptor_bytes'] + 8192,
                           'retained signed evidence instructions and costs')
            base_charge = context.used
        rational_factors = rational_values = None
    usage.advance('alternative_search', dict(status=signed.get('status') if signed else 'NOT_REQUESTED',
                  plan_fingerprint=(signed.get('estimate', {}).get('query_plan', {}).get('fingerprint')
                                    if signed else None)))
    remaining = max(0.0, deadline-time.monotonic())
    forecast_deadline = min(deadline, time.monotonic()+min(0.1*remaining, 0.5))
    if signed is not None and signed.get('status') == 'PLANNED':
        from .competition import EXPLORATION_FRACTION, COMMON_PHASES, exploration_budget
        # All optional graph search, including the first order, shares this
        # absolute cutoff. Its complete signed competitor is already retained.
        search_allowance = exploration_budget(signed, max(0, deadline-time.monotonic()), memory_bytes)
        if search_allowance is not None:
            # The compiled enclosure route cannot satisfy strict exactness.
            # Its construction has no possible beneficiary under that contract.
            if mode == 'exact':
                search_allowance = 0.0
                forecast = False
            forecast_deadline = min(forecast_deadline, time.monotonic()+search_allowance)
            context.meta['complete_competition']['exploration'] = dict(
                budget_s=search_allowance, fraction=EXPLORATION_FRACTION,
                avoidable_seconds=sum(v for k,v in signed['cost']['phases_seconds'].items() if k not in COMMON_PHASES),
                beneficiary='complete signed-evidence plan', deadline_monotonic=forecast_deadline,
                contract_veto=mode=='exact')
        else:
            context.meta['complete_competition']['exploration_refusal'] = 'no affordable signed beneficiary; retain legacy physical planning opportunity'
    search_started = time.monotonic()
    if not forecast:
        context.meta["physical_volume"] = None
        context.meta["forecast_refusal"] = dict(kind="NOT_REQUESTED", reason="the selected policy performs no optional physical forecast")
    else:
      try:
        context.meta["physical_volume"] = _forecast(cards, evidence, conditioned,
                                                     effective_entries, context, forecast_deadline, query_variables)
        context.meta["physical_volume"] = _planned_refinement(
            (cards, evidence, conditioned, effective_entries), context.meta["physical_volume"],
            forecast_deadline, max(1, context.cap-base_charge), query_variables)
        context.meta["forecast_refusal"] = None
      except PlanningRefused as exc:
        context.meta["physical_volume"] = None
        context.meta["forecast_refusal"] = dict(kind=exc.kind, reason=exc.reason)
      finally:
        context.used = base_charge
    context.meta["native_forecast"] = context.meta["physical_volume"]
    if 'complete_competition' in context.meta:
        context.meta['complete_competition']['graph_search_s'] = time.monotonic()-search_started
    usage.advance('finalize', dict(requested=forecast,
                  forecast_refusal=context.meta.get('forecast_refusal'),
                  sum_product=(context.meta['physical_volume']['sum_product']
                               if context.meta['physical_volume'] is not None else None)))
    context.meta["native_work"] = (2 * context.meta["physical_volume"]["sum_product"]
                                   if context.meta["physical_volume"] is not None else None)
    context.meta["native_forecast_memory_bytes"] = (context.meta["physical_volume"]["native_bytes_estimate"]
                                                    if context.meta["physical_volume"] is not None else None)
    context.meta["inspection_memory_estimate_bytes"] = max(context.used, support_hint_peak_bytes)
    usage.advance(None)
    context.meta["inspection_s"] = time.monotonic()-started
    context.poll("after inspection")
    return context.meta
