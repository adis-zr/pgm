"""Adapt the accepted batched support closure to native marginal contraction.

No new reduction mathematics is introduced here.  ``support_closure`` retains
every factor occurrence and proves ``w(D(y)) = scalar * w_reduced(y)``.  The
positive scalar cancels in singleton probabilities; this marginal-only adapter
records it and never reports it as the normalizer.  A nonempty support closure
is not a positive-mass witness.  The checked executor still has to supply one.

The byte forecast precedes the retained constructor, whose own count-based
checks and deadline polls remain in force.  These are conservative construction
admission estimates, not an allocator-level proof; request RSS supervision is
the final memory boundary.
"""
from __future__ import annotations

from fractions import Fraction
import sys
import time

from ...planning.features import PlanningRefused
from ..block import support_closure as SC


VERSION = "accepted-batched-closure-scout-1"


def _poll(deadline, where):
    if time.monotonic() >= deadline:
        raise PlanningRefused("DEADLINE", where)


def _preflight(model, deadline, byte_ceiling):
    """Bound row copies, pair maps, decoder maps and dense output before entry.

    Domain and factor sizes are already known from the validated input.  The
    estimate deliberately assumes every source row remains positive and every
    possible factor pair contributes a bijection.  No source-value magnitude
    is converted to floating point.
    """
    _poll(deadline, "support closure scout entry")
    cards = model["cards"]
    if type(byte_ceiling) is not int or byte_ceiling < 0:
        raise ValueError("support closure byte ceiling must be nonnegative")
    estimate = 8192
    # The retained constructor serializes each cancelled scalar using decimal
    # integer strings. Its caller must respect the interpreter's current limit
    # without changing that process-global setting. A product's bit length is
    # at most the sum of its factors' bit lengths. Requiring <= 3*limit bits is
    # a conservative sufficient condition for each decimal numerator and
    # denominator to fit (log10(2) < 1/3).
    decimal_limit = sys.get_int_max_str_digits()
    scalar_num_bits = scalar_den_bits = 0
    for v, card in enumerate(cards):
        _poll(deadline, "support closure domain forecast")
        if type(card) is not int or card < 1:
            raise ValueError("invalid cardinality")
        estimate += 1024 + card * 768
        if estimate > byte_ceiling:
            raise PlanningRefused("MEMORY", "support closure domains exceed scout headroom")
    for v, state in model.get("evidence", {}).items():
        if type(v) is not int or not 0 <= v < len(cards) or type(state) is not int or not 0 <= state < cards[v]:
            raise ValueError("invalid evidence")
    for factor in model["factors"]:
        _poll(deadline, "support closure row forecast")
        scope, values = factor["scope"], factor["values"]
        estimate += 256 + 96 * len(scope)
        if estimate > byte_ceiling:
            raise PlanningRefused("MEMORY", "support closure scope validation exceeds scout headroom")
        size = 1
        seen = set()
        largest = 1
        for v in scope:
            _poll(deadline, "support closure scope forecast")
            if type(v) is not int or not 0 <= v < len(cards) or v in seen:
                raise ValueError("invalid factor scope")
            seen.add(v)
            size *= cards[v]
            largest = max(largest, cards[v])
        if size != len(values):
            raise ValueError("factor shape mismatch")
        arity = len(scope)
        # Simultaneous sparse row dictionaries, substituted rows, temporary
        # pair projections and materialized dense output. Fraction weights are
        # shared by the retained constructor; positive scalar growth is charged
        # separately using the exact source integer bit lengths below.
        estimate += 1024 + len(values) * (1024 + 128 * arity)
        estimate += (arity * (arity - 1) // 2) * (256 + 384 * largest)
        if estimate > byte_ceiling:
            raise PlanningRefused("MEMORY", "support closure rows and pair maps exceed scout headroom")
        max_num_bits = max_den_bits = 0
        for i, value in enumerate(values):
            if not i % 512:
                _poll(deadline, "support closure rational forecast")
            if not isinstance(value, (int, Fraction)):
                raise ValueError("nonnegative exact rational source values required")
            # Canonical Fraction denominators are positive, so their exact
            # numerator sign is the same check without generic numeric dispatch.
            negative = value.numerator < 0 if type(value) is Fraction else value < 0
            if negative:
                raise ValueError("nonnegative exact rational source values required")
            max_num_bits = max(max_num_bits, value.numerator.bit_length())
            max_den_bits = max(max_den_bits, value.denominator.bit_length())
        scalar_num_bits += max_num_bits
        scalar_den_bits += max_den_bits
        if decimal_limit and max(scalar_num_bits, scalar_den_bits) > 3 * decimal_limit:
            raise PlanningRefused("BITS", "support closure decimal scalar forecast exceeds the interpreter's integer-string limit")
        # The cancelled scalar contains at most one source weight per factor.
        # This covers several simultaneous products and their serialized form.
        estimate += 4 * (max_num_bits + max_den_bits)
        if estimate > byte_ceiling:
            raise PlanningRefused("MEMORY", "support closure rational products exceed scout headroom")
    return estimate


def reduce(model, deadline=None, *, byte_ceiling):
    """Return the structural reducer's shape using the retained batched engine.

    ``REDUCED`` does not assert positive mass. ``ZERO_EVIDENCE`` is returned only
    for the accepted constructor's exact contradiction proof. A refusal raises
    ``PlanningRefused`` so the caller retains its original admitted candidate.
    """
    started = time.monotonic()
    deadline = float("inf") if deadline is None else deadline
    estimate = _preflight(model, deadline, byte_ceiling)
    try:
        closure = SC.compile_closure(model, deadline, byte_ceiling)
    except SC.ZeroEvidence as exc:
        _poll(deadline, "support closure zero-evidence return")
        return dict(status="ZERO_EVIDENCE", reason=str(exc), model=None, decoder=None,
                    stats=dict(version=VERSION, status="ZERO_EVIDENCE", elapsed_s=time.monotonic()-started,
                               preflight_bytes=estimate, byte_ceiling=byte_ceiling))
    except SC.ClosureRefused as exc:
        reason = str(exc)
        kind = "DEADLINE" if time.monotonic() >= deadline or "deadline" in reason or "allowance" in reason else "MEMORY" if "estimate" in reason or "ceiling" in reason or "workspace" in reason else "FORECAST"
        raise PlanningRefused(kind, reason) from exc
    _poll(deadline, "support closure decoder entry")
    scalar = closure["scalar"]
    if not isinstance(scalar, (int, Fraction)) or scalar <= 0:
        raise ValueError("support closure returned an invalid scalar")
    reduced = closure["reduced_model"]
    decoder = []
    for original, card in enumerate(model["cards"]):
        _poll(deadline, "support closure decoder construction")
        representative, mapping = closure["decoders"][original]
        if representative is None:
            if set(mapping) != {None} or type(mapping[None]) is not int or not 0 <= mapping[None] < card:
                raise ValueError("support closure returned an invalid fixed decoder")
            decoder.append(dict(kind="fixed", state=mapping[None], cardinality=card))
            continue
        states = closure["rep_states"][representative]
        variable = closure["rid"][representative]
        if (type(variable) is not int or not 0 <= variable < len(reduced["cards"])
                or len(states) != reduced["cards"][variable] or set(mapping) != set(states)):
            raise ValueError("support closure returned an incomplete representative decoder")
        state_map = [None] * card
        for i, state in enumerate(states):
            if not i % 512:
                _poll(deadline, "support closure state map construction")
            target = mapping[state]
            if type(target) is not int or not 0 <= target < card or state_map[target] is not None:
                raise ValueError("support closure decoder is not injective")
            state_map[target] = i
        decoder.append(dict(kind="alias", variable=variable, state_map=state_map))
    certificate = dict(version=VERSION, scalar=str(scalar),
                       rule="w(D(y)) = scalar * w_reduced(y); the positive scalar cancels in marginals",
                       positive_mass="not established by a nonempty support closure",
                       exact_local_entry_checks=closure["stats"]["exact_local_entry_checks"],
                       substitution_proof=dict(closure["stats"]["substitution_proof"]))
    stats = dict(closure["stats"], version=VERSION, preflight_bytes=estimate,
                 remaining_variables=len(reduced["cards"]), elapsed_s=time.monotonic()-started)
    _poll(deadline, "support closure scout return")
    return dict(status="REDUCED", model=reduced, decoder=decoder,
                stats=stats, certificate=certificate)
