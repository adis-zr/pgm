"""Demand on an already executed, unsplit macro elimination tape.

No numerical payload is inspected or copied. The caller owns the forward
tables, original source/query binding and the optional construction cutoff.
Only occurrence identities, scopes and consumer links are recognized here.
"""
from dataclasses import dataclass
import hashlib
import json

from pgm.planning.computation import ancestor_closure


SCHEMA = "macro-adjoint-demand-1"


class MacroPlanRefused(Exception):
    def __init__(self, kind, reason):
        self.kind, self.reason = kind, reason
        super().__init__(kind + ": " + reason)


@dataclass(frozen=True, slots=True)
class MacroAdjointPlan:
    target_inputs: frozenset
    needed_steps: frozenset
    member_indices: tuple
    root_indices: frozenset
    metadata_bytes: int
    construction_visits: int
    fingerprint: str
    input_count: int
    step_count: int
    edge_count: int
    input_bindings: tuple
    step_bindings: tuple
    root_bindings: tuple
    cards: tuple
    source_binding: tuple
    reduction_owner: object

    def check(self, mbp, cards, *, guard, source_binding=None, reduction_owner=None):
        """Check cheap identity/shape bindings before any destructive reverse.

        Numerical buffers are identified, never traversed. The owner remains
        responsible for source validation and forbids in-place table mutation.
        """
        visits = 0
        def poll():
            nonlocal visits
            visits += 1; guard()
        poll()
        if (mbp.splits != 0 or tuple(cards) != self.cards
                or reduction_owner is not self.reduction_owner
                or tuple(sorted((source_binding or {}).items())) != self.source_binding
                or len(mbp.inputs) != len(self.input_bindings)
                or len(mbp.fwd) != len(self.step_bindings)
                or len(mbp.scalars) != len(self.root_bindings)):
            raise ValueError("macro demand was reused with a different owner or tape")
        for f, expected in zip(mbp.inputs, self.input_bindings):
            poll()
            if _tensor_binding(f) != expected:
                raise ValueError("macro input binding changed after recognition")
        for (v, bucket, output), (old_v, members, old_output) in zip(mbp.fwd, self.step_bindings):
            poll()
            if v != old_v or len(bucket) != len(members) or _tensor_binding(output) != old_output:
                raise ValueError("macro forward binding changed after recognition")
            for f, expected in zip(bucket, members):
                poll()
                if _tensor_binding(f) != expected:
                    raise ValueError("macro member binding changed after recognition")
        for f, expected in zip(mbp.scalars, self.root_bindings):
            poll()
            if _tensor_binding(f) != expected:
                raise ValueError("macro root binding changed after recognition")
        return visits

    def record(self):
        return dict(schema=SCHEMA, status="READY", fingerprint=self.fingerprint,
                    metadata_bytes=self.metadata_bytes,
                    construction_visits=self.construction_visits,
                    input_count=self.input_count, step_count=self.step_count,
                    edge_count=self.edge_count, target_input_count=len(self.target_inputs),
                    demanded_steps=len(self.needed_steps),
                    demanded_member_adjoints=sum(map(len, self.member_indices)),
                    full_forward_retained=True, global_root_mass_retained=True,
                    reduction_owner_bound=self.reduction_owner is not None,
                    binding_scope="source/query hashes and physical occurrence topology; checked reduction owner by identity; no payload or decoder rehash")


def _tensor_binding(f):
    array = f.M
    layout = None if array is None else (tuple(array.shape), tuple(array.strides), str(array.dtype))
    return id(f), id(array), tuple(f.scope), layout


def compile_demand(mbp, cards, target_inputs, *, byte_cap, guard, source_binding=None,
                   reduction_owner=None):
    """Pre-admit O(nodes+edges+scope entries) metadata, then bind consumers.

    ``guard`` is supplied by the owner and already includes its single local
    cutoff and absolute compute deadline. Only resource refusal is optional;
    an inconsistent physical tape is a ValueError, never silently pruned.
    """
    if not callable(guard):
        raise ValueError("macro demand requires an owner construction guard")
    visits = 0

    def poll():
        nonlocal visits
        visits += 1
        guard()

    poll()
    if type(byte_cap) is not int or byte_cap < 0 or byte_cap.bit_length() > 63:
        raise ValueError("invalid macro demand byte allowance")
    if byte_cap < 16384:
        raise MacroPlanRefused("MEMORY", "macro demand metadata exceeds admitted headroom")
    if mbp.splits != 0:
        raise ValueError("macro adjoints require an unsplit forward tape")
    inputs, steps, roots = mbp.inputs, mbp.fwd, mbp.scalars
    if any(not isinstance(values, (tuple, list)) for values in (inputs, steps, roots, cards)):
        raise ValueError("macro demand requires bounded physical sequences")
    if not isinstance(target_inputs, (tuple, list, set, frozenset)) or len(target_inputs) > len(inputs):
        raise ValueError("invalid macro target-input inventory")
    if source_binding is not None:
        if (not isinstance(source_binding, dict) or len(source_binding) > 32
                or any(not isinstance(k, str) or len(k) > 128 or not isinstance(v, str)
                       or len(v) != 64 or any(c not in "0123456789abcdef" for c in v)
                       for k, v in source_binding.items())):
            raise ValueError("invalid macro owner source binding")
    edges = axes = 0
    for f in inputs:
        poll(); axes += len(f.scope)
    for step in steps:
        poll()
        if not isinstance(step, (tuple, list)) or len(step) != 3:
            raise ValueError("invalid macro forward step")
        _, bucket, output = step
        if not isinstance(bucket, (tuple, list)) or not bucket:
            raise ValueError("invalid macro forward bucket")
        edges += len(bucket); axes += len(output.scope)
        for f in bucket:
            poll(); axes += len(f.scope)
    # Covers identity and consumer maps, closure/path sets, tuple inventories,
    # source binding, counters and complete JSON/digest scratch concurrently.
    metadata = (16384 + 768 * (len(cards) + len(inputs) + len(steps) + len(roots))
                + 256 * (edges + axes + len(target_inputs)))
    if metadata > byte_cap:
        raise MacroPlanRefused("MEMORY", "macro demand metadata exceeds admitted headroom")
    for card in cards:
        poll()
        if type(card) is not int or card < 1 or card.bit_length() > 63:
            raise ValueError("invalid macro cardinality")
    selected = frozenset(target_inputs)
    if len(selected) != len(target_inputs) or any(type(i) is not int or not 0 <= i < len(inputs) for i in selected):
        raise ValueError("invalid or repeated macro target input")
    objects = {}
    consumers = {}
    scopes = []

    def add(f):
        poll()
        if id(f) in objects:
            raise ValueError("macro tensor occurrence has multiple producers")
        scope = tuple(f.scope)
        previous = -1
        for v in scope:
            poll()
            if type(v) is not int or not previous < v < len(cards):
                raise ValueError("invalid macro tensor scope")
            previous = v
        if f.M is None or tuple(f.M.shape) != tuple(cards[v] for v in scope):
            raise ValueError("macro tensor layout disagrees with its bound scope")
        tid = len(scopes)
        objects[id(f)] = (f, tid)
        consumers[tid] = None
        scopes.append(scope)
        return tid

    for f in inputs:
        add(f)
    physical = []
    for index, (v, bucket, output) in enumerate(steps):
        poll()
        if type(v) is not int or not 0 <= v < len(cards):
            raise ValueError("invalid macro eliminated variable")
        member_ids = []
        union = set()
        for f in bucket:
            poll()
            found = objects.get(id(f))
            if found is None or found[0] is not f or consumers[found[1]] is not None:
                raise ValueError("macro input has no producer or multiple consumers")
            member_ids.append(found[1]); union.update(f.scope)
        if len(set(member_ids)) != len(member_ids):
            raise ValueError("macro bucket repeats a tensor occurrence")
        if v not in union or union - {v} != set(output.scope):
            raise ValueError("macro output scope disagrees with its physical bucket")
        outid = add(output)
        if outid != len(inputs) + index:
            raise ValueError("macro output occurrence order changed")
        for tid in member_ids:
            consumers[tid] = outid
        physical.append((v, tuple(member_ids), outid))
    root_ids = []
    for root in roots:
        poll()
        found = objects.get(id(root))
        if found is None:
            # The forward engine can introduce a factorless scalar root.
            if tuple(root.scope):
                raise ValueError("unproduced non-scalar macro root")
            tid = add(root)
        else:
            if found[0] is not root:
                raise ValueError("macro root identity changed")
            tid = found[1]
        if scopes[tid] or consumers[tid] is not None:
            raise ValueError("macro root is non-scalar or already consumed")
        root_ids.append(tid)
    if len(set(root_ids)) != len(root_ids) or set(root_ids) != {tid for tid, parent in consumers.items() if parent is None}:
        raise ValueError("macro scalar roots do not cover the physical tape")
    ordered_selected = tuple(i for i in range(len(inputs)) if i in selected)
    needed = ancestor_closure(consumers, ordered_selected, poll=poll)
    needed_steps = set(); wanted = []
    for i, (_, members, outid) in enumerate(physical):
        poll()
        if outid in needed: needed_steps.add(i)
        wanted.append(tuple(j for j, tid in enumerate(members) if tid in needed))
    needed_steps = frozenset(needed_steps); wanted = tuple(wanted)
    needed_roots = frozenset(i for i, tid in enumerate(root_ids) if tid in needed)
    input_bindings = tuple(_tensor_binding(f) for f in inputs)
    step_bindings = tuple((v, tuple(_tensor_binding(f) for f in bucket), _tensor_binding(output))
                          for v, bucket, output in steps)
    root_bindings = tuple(_tensor_binding(f) for f in roots)
    owner_binding = tuple(sorted((source_binding or {}).items()))
    poll()
    payload = (SCHEMA, owner_binding, reduction_owner is not None, tuple(cards),
               tuple(scopes), tuple(physical), tuple(root_ids), ordered_selected)
    fingerprint = hashlib.sha256(json.dumps(payload, separators=(",", ":")).encode()).hexdigest()
    poll()
    return MacroAdjointPlan(selected, needed_steps, wanted, needed_roots, metadata,
                            visits, fingerprint, len(inputs), len(steps), edges,
                            input_bindings, step_bindings, root_bindings, tuple(cards), owner_binding,
                            reduction_owner)
