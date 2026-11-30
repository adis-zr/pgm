"""Checked, query-demanded reverse work on a fixed elimination tape.

This compiler does not remove a forward factor or a normalization obligation.
It only identifies which message adjoints and singleton contractions an existing
bucket program needs. Physical work records are dense operation volumes, not
runtime estimates, minimum treewidth claims, or arithmetic certificates.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
import math
from types import MappingProxyType


SCHEMA = "pgm.bucket-program/1"


class PlanRefused(Exception):
    """An optional plan could not be built within its construction contract."""

    def __init__(self, kind: str, reason: str):
        self.kind = kind
        self.reason = reason
        super().__init__(kind + ": " + reason)


def ancestor_closure(consumer_of: Mapping[int, int | None], seeds, *, poll=None):
    """Least consumer-ancestor closure, including seeds, with checked links.

    Each key names a node and its value names the node consuming it, or None
    at a root. The caller owns admission of the mapping and returned set.
    Invalid links or cycles are programming errors, never silent pruning.
    """
    if poll is not None:
        poll()
    needed = set()
    for seed in seeds:
        path = set()
        node = seed
        while node is not None:
            if poll is not None:
                poll()
            if node in path:
                raise ValueError("cyclic consumer links")
            if node in needed:
                break
            if node not in consumer_of:
                raise ValueError("consumer closure contains an unknown node")
            path.add(node)
            needed.add(node)
            node = consumer_of[node]
    return frozenset(needed)


@dataclass(frozen=True, slots=True)
class BucketStep:
    index: int
    order_index: int
    var: int
    input_ids: tuple[int, ...]
    output_id: int
    union: tuple[int, ...]
    output_scope: tuple[int, ...]
    volume: int
    output_volume: int


@dataclass(frozen=True, slots=True)
class BucketProgram:
    source_scopes: tuple[tuple[int, ...], ...]
    cards: tuple[tuple[int, int], ...]
    order: tuple[int, ...]
    targets: tuple[int, ...]
    retained_scope: tuple[int, ...]
    steps: tuple[BucketStep, ...]
    roots: tuple[int, ...]
    consumer_ids: tuple[int | None, ...]
    needed_steps: frozenset[int]
    needed_message_ids: frozenset[int]
    requested_steps: frozenset[int]
    required_roots: frozenset[int]
    metadata_bytes: int
    fingerprint: str
    work_counts: Mapping[str, int]

    @property
    def source_count(self):
        return len(self.source_scopes)

    def compact_record(self):
        return dict(schema=SCHEMA, fingerprint=self.fingerprint,
                    source_count=self.source_count, step_count=len(self.steps),
                    target_count=len(self.targets), root_count=len(self.roots),
                    full_forward_retained=True, global_mass_retained=True,
                    normalization_retained=True,
                    metadata_bytes=self.metadata_bytes,
                    work_counts=dict(self.work_counts),
                    meaning="symbolic dense work on a fixed tape; no time or accuracy forecast")

    def record(self, *, include_tape=False):
        """Detailed immutable-plan evidence, for bounded mechanism fixtures."""
        result = self.compact_record()
        if include_tape:
            result.update(cards=[list(pair) for pair in self.cards],
                          source_scopes=[list(scope) for scope in self.source_scopes],
                          order=list(self.order), targets=list(self.targets),
                          retained_scope=list(self.retained_scope), roots=list(self.roots),
                          consumer_ids=list(self.consumer_ids),
                          needed_steps=sorted(self.needed_steps),
                          needed_message_ids=sorted(self.needed_message_ids),
                          requested_steps=sorted(self.requested_steps),
                          required_roots=sorted(self.required_roots),
                          steps=[dict(index=s.index, order_index=s.order_index, var=s.var,
                                      input_ids=list(s.input_ids), output_id=s.output_id,
                                      union=list(s.union), output_scope=list(s.output_scope),
                                      volume=s.volume, output_volume=s.output_volume)
                                 for s in self.steps])
        return result


def compile_bucket_program(source_scopes, cards, order, targets=None, *,
                           retained_scope=(), deadline=math.inf, byte_cap=1 << 20,
                           clock: Callable[[], float] | None = None,
                           guard: Callable[[], None] | None = None,
                           max_volume_bits=63):
    """Compile ordered forward buckets and demanded reverse operations once.

    Inputs are bounded sequences (cards may also be a mapping). Source factor
    occurrences and bucket operand order are preserved. Empty buckets follow
    the existing engines' skip convention. Targets outside this tape's order
    are left for the enclosing plan, never recovered by inventing a bucket.

    ``clock`` is injected by the executing engine. A finite deadline requires
    it (or an explicit ``guard``); no independent clock can bypass test clocks.
    The conservative metadata charge includes temporary lists, mappings, sets,
    integer counts and digest work, and is admitted before their allocation.
    A caller may fall back to its unpruned valid program on PlanRefused.
    """
    if (type(byte_cap) is not int or byte_cap < 0
            or type(max_volume_bits) is not int or not 1 <= max_volume_bits <= 4096):
        raise PlanRefused("INVALID_PLAN", "invalid construction cap")
    if (isinstance(deadline, bool) or not isinstance(deadline, (int, float))
            or deadline != deadline):
        raise PlanRefused("INVALID_PLAN", "invalid construction deadline")
    if deadline != math.inf and clock is None and guard is None:
        raise PlanRefused("INVALID_PLAN", "finite deadline needs the engine clock or guard")

    def poll():
        if guard is not None:
            guard()
        if clock is not None and clock() >= deadline:
            raise PlanRefused("DEADLINE", "during bucket-program construction")

    poll()
    charged = 0

    def admit(amount):
        nonlocal charged
        poll()
        if amount < 0 or charged + amount > byte_cap:
            raise PlanRefused("MEMORY", "bucket-program metadata exceeds construction cap")
        charged += amount

    def bounded_sequence(value, label):
        if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
            raise PlanRefused("INVALID_PLAN", label + " must be a bounded sequence")

    bounded_sequence(source_scopes, "source scopes")
    bounded_sequence(order, "elimination order")
    bounded_sequence(retained_scope, "retained scope")
    if targets is not None and not isinstance(targets, (Sequence, set, frozenset)):
        raise PlanRefused("INVALID_PLAN", "targets must be a bounded collection")
    if not isinstance(cards, (Sequence, Mapping)) or isinstance(cards, (str, bytes)):
        raise PlanRefused("INVALID_PLAN", "cardinalities must be a bounded collection")
    nsource = len(source_scopes)
    ntarget = len(order) if targets is None else len(targets)
    # Live/tape indexes and maximum simultaneous temporary collections, before
    # copying anything. This also reserves the consumers' per-call tensor
    # pointer indexes and message-ID sets, compact records and counters. The
    # full charge stays retained even after compiler scratch is released.
    # Per-scope and per-step payloads are added prospectively.
    admit(8192 + 768 * (nsource + len(order)) + 256 * (ntarget + len(retained_scope)))
    known_cards = {}

    def variable(v):
        if type(v) is not int or v < 0:
            raise PlanRefused("INVALID_PLAN", "variable IDs must be nonnegative integers")
        if v not in known_cards:
            try:
                card = cards[v]
            except (KeyError, IndexError, TypeError):
                raise PlanRefused("INVALID_PLAN", "missing cardinality") from None
            if type(card) is not int or card < 1:
                raise PlanRefused("INVALID_PLAN", "cardinalities must be positive integers")
            if card.bit_length() > max_volume_bits:
                raise PlanRefused("FORECAST", "cardinality exceeds symbolic count domain")
            admit(256 + (card.bit_length() + 7) // 8)
            known_cards[v] = card
        return v

    def scope_tuple(scope):
        bounded_sequence(scope, "factor scope")
        admit(512 + 192 * len(scope))
        result = tuple(variable(v) for v in scope)
        if len(set(result)) != len(result):
            raise PlanRefused("INVALID_PLAN", "a scope repeats a variable")
        return result

    sources = tuple(scope_tuple(scope) for scope in source_scopes)
    order_ = tuple(variable(v) for v in order)
    if len(set(order_)) != len(order_):
        raise PlanRefused("INVALID_PLAN", "elimination order repeats a variable")
    retained = tuple(variable(v) for v in retained_scope)
    if len(set(retained)) != len(retained) or set(retained).intersection(order_):
        raise PlanRefused("INVALID_PLAN", "retained and eliminated variables overlap or repeat")
    selected = frozenset(order_ if targets is None else (variable(v) for v in targets))
    # Targets belonging to other blocks are harmless and are intentionally not
    # added as synthetic operations. Actual target IDs are bound below.
    targets_ = tuple(v for v in order_ if v in selected)

    def volume(scope):
        result = 1
        for v in scope:
            poll()
            card = known_cards[v]
            # Check before multiplication, including large rational-free ints.
            if result > ((1 << max_volume_bits) - 1) // card:
                raise PlanRefused("FORECAST", "physical volume exceeds symbolic count domain")
            result *= card
        return result

    tensor_scopes = list(sources)
    consumers = [None] * nsource
    live = list(range(nsource))
    steps = []
    for oi, v in enumerate(order_):
        poll()
        bucket = []
        remaining = []
        for tid in live:
            poll()
            (bucket if v in tensor_scopes[tid] else remaining).append(tid)
        if not bucket:
            continue
        # The union cannot be larger than the sum of already-admitted member
        # scopes. Charge before constructing the union set and sorted tuple.
        scope_entries = sum(len(tensor_scopes[tid]) for tid in bucket)
        admit(1536 + 256 * len(bucket) + 256 * scope_entries)
        union_set = set()
        for tid in bucket:
            for u in tensor_scopes[tid]:
                poll()
                union_set.add(u)
        union = tuple(sorted(union_set))
        out_scope = tuple(u for u in union if u != v)
        outid = nsource + len(steps)
        step = BucketStep(len(steps), oi, v, tuple(bucket), outid, union,
                          out_scope, volume(union), volume(out_scope))
        for tid in bucket:
            if consumers[tid] is not None:
                raise PlanRefused("INVALID_PLAN", "tensor has more than one consumer")
            consumers[tid] = outid
        steps.append(step)
        tensor_scopes.append(out_scope)
        consumers.append(None)
        remaining.append(outid)
        live = remaining
    roots = tuple(live)
    retained_set = set(retained)
    for tid in roots:
        poll()
        if not set(tensor_scopes[tid]).issubset(retained_set):
            raise PlanRefused("INVALID_PLAN", "uneliminated variable missing from retained scope")
    messages = {step.output_id: consumers[step.output_id] for step in steps}
    requested = frozenset(step.index for step in steps if step.var in selected)
    needed_messages = ancestor_closure(messages, (steps[i].output_id for i in sorted(requested)), poll=poll)
    needed_steps = frozenset(tid - nsource for tid in needed_messages)
    required_roots = frozenset(tid for tid in roots if tid in needed_messages)
    # These are whole dense contractions: an input adjoint touches the bucket's
    # volume even if the output tensor is smaller. They deliberately do not
    # claim exact numpy instruction counts or sparse execution work.
    work = dict(forward_buckets=len(steps),
                forward_bag_volume=sum(s.volume for s in steps),
                forward_message_entries=sum(s.output_volume for s in steps),
                full_reverse_buckets=len(steps),
                full_reverse_bag_volume=sum(s.volume for s in steps),
                reverse_buckets=len(needed_steps),
                reverse_bag_volume=sum(s.volume for s in steps if s.index in needed_steps),
                requested_numerators=len(requested),
                numerator_bag_volume=sum(s.volume for s in steps if s.index in requested),
                requested_output_states=sum(known_cards[s.var] for s in steps if s.index in requested),
                full_message_adjoint_count=sum(tid >= nsource for s in steps for tid in s.input_ids),
                full_message_adjoint_bag_volume=sum(s.volume for s in steps for tid in s.input_ids if tid >= nsource),
                message_adjoint_count=sum(tid in needed_messages for s in steps if s.index in needed_steps for tid in s.input_ids),
                message_adjoint_bag_volume=sum(s.volume for s in steps if s.index in needed_steps for tid in s.input_ids if tid in needed_messages),
                root_count=len(roots), required_root_count=len(required_roots))
    if any(value.bit_length() > max_volume_bits for value in work.values()):
        raise PlanRefused("FORECAST", "summed physical work exceeds symbolic count domain")
    # Hash one admitted field at a time. A field can contain the whole scope or
    # tape collection: its temporary repr/encoding is covered by the full
    # metadata charge, not claimed to be constant-space serialization. Factor
    # values remain source-bound by the common query problem and backend.
    digest = sha256()
    for item in (SCHEMA, tuple(sorted(known_cards.items())), sources, order_,
                 targets_, retained, tuple((s.input_ids, s.output_id, s.union) for s in steps)):
        poll()
        digest.update(repr(item).encode("ascii"))
        digest.update(b"\n")
    poll()
    return BucketProgram(sources, tuple(sorted(known_cards.items())), order_, targets_,
                         retained, tuple(steps), roots, tuple(consumers), needed_steps,
                         needed_messages, requested, required_roots, charged,
                         digest.hexdigest(), MappingProxyType(work))
