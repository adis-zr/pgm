"""The shared, source-bound meaning of an inference request.

This is a conservative query representation, not a relevance-pruned model.
Every original factor remains necessary until an independently checked
reduction accounts for its influence, normalization and positive mass.  In
particular a BAYES header alone does not establish normalized CPT semantics.
The descriptor keeps no factor tables and never alters the bound model.

Admission accounts for the descriptor *in addition* to retained inspection or
parse estimates.  These are conservative object estimates, not measured RSS;
the existing process supervisor remains the physical-memory guard.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
from pathlib import Path
import time

from .features import PlanningRefused


SCHEMA = "query-problem-1"


class _Guard:
    def __init__(self, deadline, cap, metadata=None, inventory=None):
        self.deadline, self.cap = deadline, cap
        self.metadata = {} if metadata is None else metadata
        self.inventory = [] if inventory is None else inventory
        self.steps = 0
        self.poll(force=True)

    def fail(self, kind, reason):
        raise PlanningRefused(kind, reason, inventory=self.inventory, metadata=self.metadata)

    def poll(self, force=False):
        self.steps += 1
        if (force or self.steps % 256 == 0) and time.monotonic() >= self.deadline:
            self.fail("DEADLINE", "while compiling the shared query problem")

    def admit(self, retained, added):
        if type(self.cap) is not int or self.cap <= 0:
            self.fail("INVALID_TASK", "query problem requires a positive byte allowance")
        if type(retained) is not int or retained < 0:
            self.fail("INVALID_TASK", "invalid retained query-problem charge")
        if retained > self.cap or added > self.cap - retained:
            self.fail("MEMORY", "query problem descriptor exceeds remaining admitted headroom")


def _integer(value, guard, *, positive=False):
    guard.poll()
    if type(value) is not int or (positive and value <= 0):
        guard.fail("INVALID_TASK", "query problem requires integer domains and coordinates")
    return value


@dataclass(frozen=True, slots=True)
class QueryProblem:
    """Immutable original-coordinate semantics, shared by every method.

    ``queries is None`` means all nonobserved coordinates.  An explicit empty
    query is distinct and still requires a global positive-mass witness.
    ``query_variables`` is the nonobserved target mask, not a relevance claim.
    Attempt deadlines and prospective per-backend risk shares are deliberately
    excluded: ``request_delta`` binds the original public confidence contract.
    """

    cards: tuple[int, ...]
    evidence: tuple[tuple[int, int], ...]
    scopes: tuple[tuple[int, ...], ...]
    conditioned_scopes: tuple[tuple[int, ...], ...]
    queries: tuple[tuple[int, int], ...] | None
    query_variables: tuple[int, ...] | None
    requested_coordinates: tuple[tuple[int, int], ...]
    binding: tuple[tuple[str, str], ...]
    epsilon: Fraction
    request_delta: Fraction
    mode: str
    seed: int
    memory_bytes: int
    fingerprint: str
    descriptor_charge_bytes: int
    requested_variable_count: int
    evidence_conditioned_factor_count: int

    @classmethod
    def from_metadata(cls, meta, request, *, deadline, memory_bytes):
        guard = _Guard(deadline, memory_bytes, meta, meta.get("unobserved_inventory"))
        scopes = meta.get("scopes")
        if scopes is None:
            if meta.get("n_factors") != 0:
                guard.fail("INVALID_TASK", "original factor scopes are missing from query inspection")
            scopes = ()
        if not isinstance(scopes, (tuple, list)):
            guard.fail("INVALID_TASK", "original factor scopes must be a sequence")
        if "n_factors" in meta and meta["n_factors"] != len(scopes):
            guard.fail("INVALID_TASK", "factor count differs from the original scope inventory")
        return cls._compile(meta.get("cards"), meta.get("evidence", {}), scopes,
                            meta.get("binding"), request.queries, request.epsilon,
                            request.delta, request.mode, request.seed, memory_bytes,
                            meta.get("inspection_memory_estimate_bytes", 0), guard)

    @classmethod
    def from_bound(cls, bound, *, queries, epsilon, request_delta, mode, seed,
                   memory_bytes, deadline):
        guard = _Guard(deadline, memory_bytes, inventory=bound.inventory)
        factors = bound.model.get("factors", ())
        # Count existing objects without traversing or copying rational tables.
        entries = axes = 0
        for factor in factors:
            guard.poll()
            entries += len(factor["values"])
            axes += len(factor["scope"])
        try:
            source_bytes = Path(bound.path).stat().st_size
            evidence_path = Path(str(bound.path) + ".evid")
            evidence_bytes = evidence_path.stat().st_size if evidence_path.exists() else 0
        except OSError:
            # Direct adapters also accept in-memory BoundModel fixtures.  The
            # object estimate remains charged when no on-disk source exists.
            source_bytes = evidence_bytes = 0
        coordinates = 0
        for card in bound.cards:
            coordinates += _integer(card, guard, positive=True)
        retained = (4096 + 12 * (source_bytes + evidence_bytes) + 160 * entries
                    + 256 * coordinates + 128 * axes + 320 * len(factors))
        # The temporary list of references is admitted before constructing it.
        guard.admit(retained, 64 + 16 * len(factors))
        def original_scopes():
            for factor in factors:
                guard.poll()
                yield factor["scope"]
        scopes = tuple(original_scopes())
        return cls._compile(bound.cards, bound.evidence, scopes, bound.binding,
                            queries, epsilon, request_delta, mode, seed,
                            memory_bytes, retained + 64 + 16 * len(factors), guard)

    @classmethod
    def _compile(cls, cards, evidence, scopes, binding, queries, epsilon,
                 request_delta, mode, seed, memory_bytes, retained, guard):
        if not isinstance(cards, (tuple, list)) or not isinstance(scopes, (tuple, list)):
            guard.fail("INVALID_TASK", "query problem requires original cardinalities and scopes")
        if not isinstance(evidence, dict):
            guard.fail("INVALID_TASK", "query problem requires an evidence mapping")
        if (not isinstance(binding, dict) or len(binding) != 2
                or "model_sha256" not in binding or "evidence_sha256" not in binding):
            guard.fail("BINDING", "query problem requires the canonical model and evidence binding")
        for value in binding.values():
            if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
                guard.fail("BINDING", "query problem source hashes must be lowercase SHA-256 digests")
        if queries is not None and not isinstance(queries, (tuple, list)):
            guard.fail("INVALID_TASK", "queries must be an original-coordinate sequence")
        try:
            epsilon, request_delta = Fraction(epsilon), Fraction(request_delta)
        except (TypeError, ValueError, ZeroDivisionError) as error:
            guard.fail("INVALID_TASK", "invalid query error contract: " + str(error)[:100])
        if not 0 < epsilon <= 1 or not 0 <= request_delta < 1:
            guard.fail("INVALID_TASK", "invalid query error or confidence allowance")
        if mode not in {"auto", "exact", "deterministic"}:
            guard.fail("INVALID_TASK", "query problem mode does not match the confidence contract")
        _integer(seed, guard)
        total = free = axes = 0
        for variable, card in enumerate(cards):
            total += _integer(card, guard, positive=True)
            if variable not in evidence:
                free += card
        for variable, state in evidence.items():
            _integer(variable, guard); _integer(state, guard)
            if not 0 <= variable < len(cards) or not 0 <= state < cards[variable]:
                guard.fail("INVALID_TASK", "evidence outside the original model domain")
        for scope in scopes:
            guard.poll()
            if not isinstance(scope, (tuple, list)):
                guard.fail("INVALID_TASK", "factor scope must be a variable sequence")
            axes += len(scope)
        count = free if queries is None else len(queries)
        if count > total:
            guard.fail("INVALID_TASK", "query inventory exceeds the original coordinate domain")
        # Charge duplicate-check sets, temporary lists, all immutable tuples,
        # hashing buffers and the requested-coordinate inventory together.
        numeric_bytes = sum((x.bit_length() + 7) // 8 for x in
                            (epsilon.numerator, epsilon.denominator,
                             request_delta.numerator, request_delta.denominator, seed))
        added = (8192 + 128 * len(cards) + 224 * len(evidence) + 160 * len(scopes)
                 + 128 * axes + 224 * count + 4 * numeric_bytes)
        guard.admit(retained, added)
        immutable_cards = tuple(cards)
        evidence_items = []
        for variable in range(len(cards)):
            guard.poll()
            if variable in evidence:
                evidence_items.append((variable, evidence[variable]))
        immutable_evidence = tuple(evidence_items)
        immutable_scopes, conditioned = [], []
        conditioned_count = 0
        for scope in scopes:
            seen, copied, free_scope = set(), [], []
            for variable in scope:
                _integer(variable, guard)
                if not 0 <= variable < len(cards) or variable in seen:
                    guard.fail("INVALID_TASK", "invalid or repeated variable in original factor scope")
                seen.add(variable); copied.append(variable)
                if variable not in evidence:
                    free_scope.append(variable)
            immutable_scopes.append(tuple(copied)); conditioned.append(tuple(free_scope))
            conditioned_count += len(copied) != len(free_scope)
        if queries is None:
            original_queries = None
            coordinates = []
            for variable, card in enumerate(cards):
                if variable not in evidence:
                    for state in range(card):
                        guard.poll()
                        coordinates.append((variable, state))
            query_variables = None
            requested_variable_count = len(cards) - len(evidence)
        else:
            coordinates, seen, variables = [], set(), set()
            for pair in queries:
                guard.poll()
                if not isinstance(pair, (tuple, list)) or len(pair) != 2:
                    guard.fail("INVALID_TASK", "queries must be original (variable, state) pairs")
                variable, state = pair
                _integer(variable, guard); _integer(state, guard)
                if not 0 <= variable < len(cards) or not 0 <= state < cards[variable]:
                    guard.fail("INVALID_TASK", "query outside the original model domain")
                coordinate = (variable, state)
                if coordinate in seen:
                    guard.fail("INVALID_TASK", "duplicate original query coordinate")
                seen.add(coordinate); coordinates.append(coordinate)
                variables.add(variable)
            original_queries = tuple(coordinates)
            selected_variables = []
            for variable in range(len(cards)):
                guard.poll()
                if variable in variables and variable not in evidence:
                    selected_variables.append(variable)
            query_variables = tuple(selected_variables)
            requested_variable_count = len(variables)
        coordinates = tuple(coordinates)
        immutable_scopes, conditioned = tuple(immutable_scopes), tuple(conditioned)
        immutable_binding = tuple(sorted(binding.items()))
        digest = hashlib.sha256()

        def integer(value):
            guard.poll()
            payload = abs(value).to_bytes(max(1, (value.bit_length() + 7) // 8), "big")
            digest.update(b"-" if value < 0 else b"+")
            digest.update(len(payload).to_bytes(8, "big")); digest.update(payload)

        def sequence(values):
            integer(len(values))
            for value in values:
                integer(value)

        digest.update(SCHEMA.encode("ascii"))
        for key, value in immutable_binding:
            digest.update(key.encode("ascii")); digest.update(value.encode("ascii"))
        sequence(immutable_cards)
        integer(len(immutable_evidence))
        for pair in immutable_evidence:
            sequence(pair)
        integer(len(immutable_scopes))
        for scope in immutable_scopes:
            sequence(scope)
        digest.update(b"all_nonobserved" if original_queries is None else b"explicit")
        if original_queries is not None:
            integer(len(original_queries))
            for pair in original_queries:
                sequence(pair)
        for value in (epsilon.numerator, epsilon.denominator, request_delta.numerator,
                      request_delta.denominator, seed, memory_bytes):
            integer(value)
        digest.update(mode.encode("ascii"))
        guard.poll(force=True)
        return cls(immutable_cards, immutable_evidence, immutable_scopes, conditioned,
                   original_queries, query_variables, coordinates, immutable_binding,
                   epsilon, request_delta, mode, seed, memory_bytes, digest.hexdigest(), added,
                   requested_variable_count, conditioned_count)

    def compact_record(self):
        """Small JSON-safe provenance; do not repeat graph or inventory arrays."""
        return dict(schema=SCHEMA, fingerprint=self.fingerprint,
                    query_kind="all_nonobserved" if self.queries is None else "explicit",
                    requested_coordinate_count=len(self.requested_coordinates),
                    requested_variable_count=self.requested_variable_count,
                    retained_factor_count=len(self.scopes),
                    evidence_conditioned_factor_count=self.evidence_conditioned_factor_count,
                    representation="all_original_factors_with_conditioned_scopes",
                    reduction="identity", original_state_mapping="identity",
                    global_positive_mass_required=True,
                    normalization_scope="entire_evidence_conditioned_model",
                    epsilon=str(self.epsilon), request_delta=str(self.request_delta),
                    mode=self.mode, seed=self.seed, memory_bytes=self.memory_bytes,
                    descriptor_charge_bytes=self.descriptor_charge_bytes)
