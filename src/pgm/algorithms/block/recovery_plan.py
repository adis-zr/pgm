"""Bound recovery lowerings and a declared partial scheduling heuristic.

The existing sampler, weights, normalizer, risk family and publication are not
called or changed here. Artifacts have explicit normalization semantics. A
structural comparison retains its missing cost categories. The separately
named common-core heuristic is neither an elapsed-time estimate nor a claim
of whole-work dominance; all resource and numerical admission stays explicit.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json
import math
import sys

import numpy as np

from pgm.algorithms.block import integrated as I
from pgm.algorithms.block import recovery_work as W
from pgm.algorithms.quotient import coarse_envelope as CE
from pgm.algorithms.quotient import reservation as RV


ALIGNED = "aligned_numerator_table"
CONDITIONAL = "conditional_response_table"
NONE = "no_interior_recovery"
SCHEMA = "pgm.recovery-demand/2"
HEURISTIC = "recovery-common-core-1"


class RecoveryRefused(Exception):
    def __init__(self, kind, reason):
        self.kind, self.reason = kind, reason
        super().__init__(kind + ": " + reason)


class _Clock:
    def __init__(self, deadline):
        if type(deadline) not in (int, float) or not math.isfinite(deadline):
            raise RecoveryRefused("INVALID_PLAN", "finite absolute construction deadline required")
        self.deadline = deadline

    def poll(self, where):
        if I.tnow() >= self.deadline:
            raise RecoveryRefused("DEADLINE", where)


def _hash_name(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _binding(value):
    if not isinstance(value, dict) or not value or len(value) > 32:
        raise RecoveryRefused("BINDING", "exact source binding is required")
    if any(not isinstance(k, str) or len(k) > 128 or not _hash_name(v) for k, v in value.items()):
        raise RecoveryRefused("BINDING", "source binding must contain named SHA-256 digests")
    return tuple(sorted(value.items()))


def _json_hash(value):
    return hashlib.sha256(json.dumps(value, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


def _ft_hash(ft, clock, cards, *, with_positivity=False):
    """Validate/hash one table; optionally return its exact zero-entry property.

    The optional Boolean describes the supplied mantissas, not sampled support
    or a population assumption. No evidence escapes before the full hash does.
    """
    if type(with_positivity) is not bool:
        raise RecoveryRefused("INVALID_PLAN", "positivity capture flag must be Boolean")
    clock.poll("recovery table binding")
    if not isinstance(ft.M, np.ndarray) or ft.M.dtype != np.dtype("float64"):
        raise RecoveryRefused("BINDING", "recovery requires binary64 input tables")
    if not ft.M.flags.c_contiguous:
        raise RecoveryRefused("UNSUPPORTED", "optional recovery binding requires contiguous input tables")
    if (any(type(v) is not int or not 0 <= v < len(cards) for v in ft.scope)
            or tuple(sorted(set(ft.scope))) != tuple(ft.scope)
            or ft.M.shape != tuple(cards[v] for v in ft.scope)
            or type(ft.e) is not int or abs(ft.e) >= 1 << 50
            or type(ft.R) is not int or not 0 <= ft.R <= I.RANGE_BUDGET
            or not isinstance(ft.rho, F) or ft.rho < 0):
        raise RecoveryRefused("BINDING", "recovery factor axes, shape or enclosure metadata are invalid")
    smallest, largest = math.inf, 0.0
    strictly_positive = True
    for index, value in enumerate(ft.M.flat):
        value = float(value)
        if not math.isfinite(value) or value < 0:
            raise RecoveryRefused("BINDING", "recovery factors must have finite nonnegative mantissas")
        if value > 0:
            smallest, largest = min(smallest, value), max(largest, value)
        else:
            strictly_positive = False
        if index % 1024 == 0:
            clock.poll("recovery mantissa validation")
    if largest and (not 1 <= largest < 2 or smallest < math.ldexp(1.0, -ft.R)):
        raise RecoveryRefused("BINDING", "recovery mantissa scaling/range witness is invalid")
    digest = hashlib.sha256()
    digest.update(json.dumps((tuple(ft.scope), tuple(ft.M.shape), int(ft.e),
                              str(ft.rho), ft.R, tuple(ft.interior), sorted(ft.facs)),
                             separators=(",", ":")).encode())
    raw = memoryview(ft.M).cast("B")
    for start in range(0, len(raw), 65536):
        clock.poll("recovery table digest")
        digest.update(raw[start:start + 65536])
    result = digest.hexdigest()
    return (result, strictly_positive) if with_positivity else result


def _input_hash(block, factors, targets, trace_ft, trace_var, step_of, clock, cards,
                *, snapshot_observer=None, with_positivity=False):
    """Bind the complete inventory, preserving the digest-only default seam."""
    if type(with_positivity) is not bool:
        raise RecoveryRefused("INVALID_PLAN", "positivity capture flag must be Boolean")
    memo = {}
    strictly_positive = True

    def table(ft):
        nonlocal strictly_positive
        key = id(ft)
        if key not in memo:
            if with_positivity:
                digest, positive = _ft_hash(ft, clock, cards, with_positivity=True)
                memo[key] = digest
                strictly_positive = strictly_positive and positive
            else:
                memo[key] = _ft_hash(ft, clock, cards)
        return memo[key]

    records = [table(block), [table(f) for f in factors]]
    for x in targets:
        clock.poll("recovery trace binding")
        at = step_of[x]
        if snapshot_observer is None:
            snapshot = [table(f) for f in trace_ft[at] if f.facs <= block.facs]
        else:
            snapshot = []
            union = set()
            for index, f in enumerate(trace_ft[at]):
                if index % 256 == 0:
                    clock.poll("legacy lower-bound snapshot union")
                if f.facs <= block.facs:
                    snapshot.append(table(f))
                    union.update(f.scope)
            if snapshot_observer(x, union) is False:
                snapshot_observer = None
        later = [(step_of[u], trace_var[step_of[u]]) for u in block.interior if step_of[u] > at]
        records.append((x, at, snapshot, sorted(later)))
    result = _json_hash(records)
    return (result, strictly_positive) if with_positivity else result


@dataclass(frozen=True, slots=True)
class RecoveryDemand:
    source_binding: tuple
    query_fingerprint: str
    reduction_fingerprint: str
    cards: tuple
    boundary: tuple
    order: tuple
    targets: tuple
    columns: tuple
    kernel_columns: tuple
    input_fingerprint: str
    fingerprint: str
    boundary_rows: int
    metadata_bytes: int

    def check(self, source_binding, query_fingerprint):
        if _binding(source_binding) != self.source_binding or query_fingerprint != self.query_fingerprint:
            raise RecoveryRefused("BINDING", "recovery source/query contract changed")


class RecoveryArtifact:
    """An owned read-only table. Array views must not outlive this artifact."""
    def __init__(self, demand, representation, data, rhos, record, owner):
        self.demand, self.representation = demand, representation
        self._data, self.rhos, self.record, self._owner = data, tuple(rhos), record, owner
        if data is not None:
            data.flags.writeable = False

    def values(self, *, source_binding, query_fingerprint, demand_fingerprint, representation):
        if self._owner.closed:
            raise RecoveryRefused("BINDING", "recovery artifact has been closed")
        self.demand.check(source_binding, query_fingerprint)
        if demand_fingerprint != self.demand.fingerprint:
            raise RecoveryRefused("BINDING", "recovery block/reduction/boundary demand changed")
        if representation != self.representation:
            raise RecoveryRefused("REPRESENTATION", "normalized responses and aligned numerators are distinct")
        return self._data

    def close(self):
        self._data = self.demand = None
        self.rhos = ()
        self.record = None
        return self._owner.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class RecoveryPlan:
    def __init__(self, demand, block, factors, trace_ft, trace_var, step_of,
                 shared, comparison, budget, retained_byte_cap, max_response_error, deadline, owner, replays=()):
        self.demand, self.block, self.factors = demand, block, factors
        self.trace_ft, self.trace_var, self.step_of = trace_ft, trace_var, step_of
        self.shared, self.comparison, self.budget = shared, comparison, budget
        self.retained_byte_cap, self.max_response_error = retained_byte_cap, max_response_error
        self.deadline = deadline
        self._owner = owner
        self.replays = {p.target: p for p in replays}

    def _verify(self, clock, source_binding, query_fingerprint, demand_fingerprint):
        if self._owner.closed:
            raise RecoveryRefused("BINDING", "recovery plan has been closed")
        self.demand.check(source_binding, query_fingerprint)
        if demand_fingerprint != self.demand.fingerprint:
            raise RecoveryRefused("BINDING", "recovery block/reduction/boundary demand changed")
        if self.demand.targets and _input_hash(self.block, self.factors, self.demand.targets,
                self.trace_ft, self.trace_var, self.step_of, clock, self.demand.cards) != self.demand.input_fingerprint:
            raise RecoveryRefused("BINDING", "bound block, source factors or recovery trace changed")

    def materialize(self, *, source_binding, query_fingerprint, demand_fingerprint, deadline,
                    lowering="automatic", chunk_rows=64):
        """Build one complete artifact, or release all its construction state.

        Explicit CONDITIONAL is an experimental request, never evidence that
        a partial structural cost vector dominates whole construction cost.
        """
        clock = _Clock(deadline)
        if deadline > self.deadline:
            raise RecoveryRefused("INVALID_PLAN", "recovery materialization cannot extend the admitted absolute deadline")
        self._verify(clock, source_binding, query_fingerprint, demand_fingerprint)
        demand = self.demand
        if lowering not in ("automatic", ALIGNED, CONDITIONAL):
            raise RecoveryRefused("INVALID_PLAN", "unknown recovery lowering")
        if type(chunk_rows) is not int or chunk_rows < 1:
            raise RecoveryRefused("INVALID_PLAN", "positive integer chunk size required")
        selected = NONE if not demand.targets else (ALIGNED if lowering == "automatic" else lowering)
        if selected == CONDITIONAL and self.shared is None:
            raise RecoveryRefused("INCOMPARABLE", "a bound shared execution program was not constructed")
        if selected == CONDITIONAL:
            program = self.shared.program
            if (program is None or program.fingerprint != self.comparison.get("shared_program_fingerprint")
                    or tuple(self.shared.cols) != demand.kernel_columns or tuple(self.shared.bvars) != demand.boundary
                    or tuple(self.shared.order) != demand.order or tuple(self.shared.cards) != demand.cards):
                raise RecoveryRefused("BINDING", "shared execution program no longer matches the bound demand")
        rows, columns = demand.boundary_rows, len(demand.columns)
        payload = 0 if selected == NONE else 8 * rows * columns
        retained = payload + demand.metadata_bytes + 8192 + 256 * columns
        if retained > self.retained_byte_cap:
            raise RecoveryRefused("MEMORY", "completed recovery artifact exceeds retained-byte allowance")
        data = None
        owner = RV.Owner(self.budget, "recovery artifact")
        with RV.Txn(self.budget, clock, "recovery materialization") as txn:
            token = txn.reserve(retained, "recovery table and bound artifact metadata")
            try:
                record = dict(representation=selected, demand_fingerprint=demand.fingerprint,
                              experimental_explicit=selected == CONDITIONAL,
                              automatic_incumbent_retained=lowering == "automatic" and selected == ALIGNED,
                              comparison=self.comparison, completed=False,
                              completed_boundary_rows=0, completed_chunks=0,
                              table_entries_written=0, retained_bytes=retained)
                if selected == NONE:
                    rhos = []
                elif selected == CONDITIONAL:
                    sb = self.shared
                    kernel_index = {coordinate: j for j, coordinate in enumerate(demand.kernel_columns)}
                    kernel_positions = tuple(kernel_index[coordinate] for coordinate in demand.columns)
                    response_error = 2 * sb.rho_f + self.block.rho + 4 * I.UF
                    if response_error > self.max_response_error:
                        raise RecoveryRefused("ARITHMETIC", "shared response widening exceeds the declared allowance")
                    # Full kernel scratch, enumerator, returned responses/root/
                    # exponents, and the persistent output coexist. Source
                    # copies/tape remain charged to the plan's owner.
                    per_row = sb.bytes_per_sample + 8 * (len(demand.boundary) + columns + 4)
                    headroom = self.budget.cap - self.budget.live - sb.fixed_workspace_bytes
                    used = min(chunk_rows, rows, max(0, headroom // max(1, per_row)))
                    if used < 1:
                        raise RecoveryRefused("MEMORY", "one boundary row does not fit construction headroom")
                    scratch = txn.reserve(sb.fixed_workspace_bytes + used * per_row,
                                          "recovery shared chunk and enumerator workspace")
                    data = np.empty((rows, columns), dtype=np.float64)
                    totals = dict(calls=0, rows=0, forward_steps=0, reverse_steps=0,
                                  root_seeds=0, child_adjoints=0, numerators=0, symbolic_rebuilds=0)
                    for start in range(0, rows, used):
                        clock.poll("shared recovery boundary enumeration")
                        stop = min(rows, start + used)
                        boundary = np.empty((stop - start, len(demand.boundary)), dtype=np.int64)
                        for row, flat in enumerate(range(start, stop)):
                            for axis in range(len(demand.boundary) - 1, -1, -1):
                                card = demand.cards[demand.boundary[axis]]
                                boundary[row, axis] = flat % card
                                flat //= card
                        values, root, exponent = sb.responses(boundary, deadline)
                        counts = dict(sb.last_execution_counts or {})
                        if not counts.get("completed") or counts.get("rows") != stop - start:
                            raise RecoveryRefused("EXECUTION", "shared kernel did not complete the bound rows")
                        expected = dict(calls=1, forward_steps=len(program.steps),
                                        reverse_steps=len(program.needed_steps),
                                        root_seeds=len(program.required_roots),
                                        child_adjoints=program.work_counts["message_adjoint_count"],
                                        numerators=len(program.requested_steps), symbolic_rebuilds=0)
                        if any(counts.get(key) != value for key, value in expected.items()):
                            raise RecoveryRefused("EXECUTION", "completed operations disagree with the bound shared tape")
                        for key in totals:
                            totals[key] += counts[key]
                        # The certificate keeps the incumbent target/state
                        # order, which can differ from the reverse tape order.
                        # Column copies do no arithmetic and make no second
                        # complete boundary table.
                        for destination, source in enumerate(kernel_positions):
                            data[start:stop, destination] = values[:, source]
                        record["completed_boundary_rows"] += stop - start
                        record["completed_chunks"] += 1
                        record["table_entries_written"] += (stop - start) * columns
                        boundary = values = root = exponent = None
                    record.update(execution_counts=totals, chunk_rows=used,
                                  response_error_bound=str(response_error),
                                  numerical_contract="existing SharedBlock rho_f; normalized values require no second division")
                    if self.comparison.get("operation_counts_admissible"):
                        record["completed_tape_derived_primary_counts"] = dict(self.comparison["shared"]["primary_counts"])
                        record["derived_counts_meaning"] = "scope-derived logical scalar volumes for verified completed tape/rows; not instrumented NumPy instructions"
                    rhos = [sb.rho_f] * columns
                    txn.release(scratch)
                else:
                    legacy = self.comparison.get("legacy") or {}
                    replay_bytes = (legacy.get("auxiliary_counts") or {}).get("replay_array_reserve_bytes")
                    if type(replay_bytes) is not int:
                        raise RecoveryRefused("INCOMPARABLE", "legacy replay workspace was not bounded")
                    scratch = txn.reserve(65536 + replay_bytes + 1024 * (len(demand.order) + columns),
                                          "recovery legacy replay workspace")
                    data = np.empty((rows, columns), dtype=np.float64)
                    rhos = [F(0)] * columns
                    output_positions = {coordinate: j for j, coordinate in enumerate(demand.columns)}
                    stats = {"query_work": 0}
                    completed = 0
                    for x in demand.targets:
                        clock.poll("legacy recovery target")
                        if x not in self.replays:
                            raise RecoveryRefused("INVALID_PLAN", "retained recovery target has no executable tape")
                        response = I.recover_query_table_float(self.block, x, demand.cards,
                            self.trace_ft, self.trace_var, self.step_of, deadline, stats, program=self.replays[x])
                        if response is None:
                            raise RecoveryRefused("MEMORY", "legacy retained elimination exceeded its table cap")
                        scale = math.ldexp(1.0, response.e - self.block.e)
                        for state in range(demand.cards[x]):
                            col = response.M[..., state].reshape(-1) * scale
                            positive = col[col > 0]
                            if (not np.all(np.isfinite(col)) or
                                    (positive.size and float(positive.min()) < math.ldexp(1.0, -1000))):
                                raise RecoveryRefused("ARITHMETIC", "legacy alignment leaves the admitted normal range")
                            destination = output_positions[x, state]
                            data[:, destination] = col
                            rhos[destination] = response.rho
                            completed += 1
                            record["table_entries_written"] += rows
                        response = col = positive = None
                    error = 2 * max(rhos, default=F(0)) + self.block.rho + 4 * I.UF
                    if error > self.max_response_error:
                        raise RecoveryRefused("ARITHMETIC", "legacy response widening exceeds the declared allowance")
                    record.update(completed_boundary_rows=rows, completed_targets=len(demand.targets),
                                  legacy_query_work=stats["query_work"], response_error_bound=str(error),
                                  numerical_contract="existing numerator FT rho; divide aligned numerators by the bound block mantissa once")
                    txn.release(scratch)
                self._verify(clock, source_binding, query_fingerprint, demand_fingerprint)
                clock.poll("recovery artifact commit")
                record["completed"] = True
                artifact = RecoveryArtifact(demand, selected, data, rhos, record, owner)
                txn.transfer(token, owner)
                return artifact
            except BaseException:
                data = boundary = values = root = exponent = response = col = positive = None
                raise

    def close(self):
        self.shared = self.demand = self.block = None
        self.factors = self.trace_ft = self.trace_var = self.step_of = None
        self.comparison = None
        return self._owner.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def common_core_decision(plan):
    """Prospective unit weights on four categories, with every omission kept.

    This only proposes a representation. The complete materialization's
    memory, error and deadline guards must still succeed before adoption.
    ``automatic`` on materialize retains its older incumbent-only meaning;
    integrated.solve applies this named policy explicitly.
    """
    record = dict(name=HEURISTIC, kind="partial logical scalar-operation heuristic",
                  weights={name: 1 for name in W.PRIMARY_CATEGORIES},
                  complete_model=False, elapsed_time_guarantee=False,
                  componentwise_dominance_claim=False, legacy_score=None,
                  legacy_score_lower_bound=None, shared_score_lower_bound=None,
                  shared_score=None, proposed=ALIGNED,
                  missing_costs=list(W.LIMITS))
    comparison = plan.comparison
    if not plan.demand.targets:
        record.update(proposed=NONE, reason="no interior response demand")
    elif not comparison.get("operation_counts_admissible"):
        record["reason"] = "exact positive-path operation counts unavailable"
    else:
        def score(counts):
            if set(counts) != set(W.PRIMARY_CATEGORIES) or any(type(v) is not int or v < 0 for v in counts.values()):
                raise RecoveryRefused("BINDING", "invalid bound common-core operation counts")
            value = sum(counts.values())
            if value.bit_length() > W.MAX_COUNT_BITS:
                raise RecoveryRefused("BINDING", "bound common-core score exceeds its count domain")
            return value
        lower = comparison.get("legacy_lower_bound")
        if lower is not None:
            lower_score = score(lower["primary_lower_counts"])
            if (lower.get("schema") != "legacy-recovery-lower-bound-1" or
                    lower.get("kind") != "LOWER_BOUND" or
                    lower.get("input_fingerprint") != plan.demand.input_fingerprint or
                    lower.get("declared_primary_lower_bound") != lower_score):
                raise RecoveryRefused("BINDING", "legacy lower bound disagrees with its source demand")
            record["legacy_score_lower_bound"] = lower_score
        shared_lower = comparison.get("shared_lower_bound")
        if shared_lower is not None:
            shared_lower_score = score(shared_lower["primary_lower_counts"])
            if (shared_lower.get("schema") != "shared-recovery-lower-bound-1" or
                    shared_lower.get("kind") != "LOWER_BOUND" or
                    shared_lower.get("input_fingerprint") != plan.demand.input_fingerprint or
                    shared_lower.get("demand_fingerprint") != plan.demand.fingerprint or
                    type(shared_lower.get("boundary_rows")) is not int or
                    shared_lower["boundary_rows"] != plan.demand.boundary_rows or
                    shared_lower.get("declared_primary_lower_bound") != shared_lower_score):
                raise RecoveryRefused("BINDING", "shared lower bound disagrees with its source demand")
            record["shared_score_lower_bound"] = shared_lower_score
        if comparison.get("exact_shared_inspection") == "SKIPPED_INCUMBENT_BOUND":
            if (plan.shared is not None or comparison.get("shared") is not None or
                    shared_lower is None or lower is None or
                    type(lower.get("guaranteed_replay_eliminations")) is not int or
                    lower["guaranteed_replay_eliminations"] != 0 or
                    comparison.get("exact_legacy_inspection") != "COMPLETED" or
                    comparison.get("legacy") is None):
                raise RecoveryRefused("BINDING", "incumbent-bound skip lacks complete bound evidence")
            legacy_score = score(comparison["legacy"]["primary_counts"])
            if lower_score > legacy_score or legacy_score > shared_lower_score:
                raise RecoveryRefused("BINDING", "incumbent-bound skip disagrees with the declared scores")
            record.update(legacy_score=legacy_score,
                          reason="incumbent declared score is no larger than the bound shared minimum")
            return record
        if plan.shared is None or comparison.get("shared") is None:
            record["reason"] = "a bound shared physical-work record is required"
            return record
        shared_score = score(comparison["shared"]["primary_counts"])
        record["shared_score"] = shared_score
        if shared_lower is not None and shared_lower_score > shared_score:
            raise RecoveryRefused("BINDING", "shared lower bound exceeds completed exact work forecast")
        if comparison.get("legacy") is None:
            if lower is not None and shared_score < lower_score:
                record.update(proposed=CONDITIONAL,
                              reason="shared declared score is strictly below the bound legacy minimum")
            else:
                record["reason"] = "lower bound is inconclusive and exact legacy work is unavailable"
            return record
        legacy_score = score(comparison["legacy"]["primary_counts"])
        record["legacy_score"] = legacy_score
        if lower is not None and lower_score > legacy_score:
            raise RecoveryRefused("BINDING", "legacy lower bound exceeds completed exact work forecast")
        if shared_score < legacy_score:
            record.update(proposed=CONDITIONAL, reason="strictly smaller declared common-core score")
        else:
            record["reason"] = "incumbent score is no larger"
    return record


def check_query_contract(problem, model, binding, requested_queries, epsilon, seed):
    """Consume the adapter's shared contract; never create a new query identity."""
    from pgm.planning.problem import QueryProblem
    queries = None if requested_queries is None else tuple(map(tuple, requested_queries))
    if (not isinstance(problem, QueryProblem) or dict(problem.binding) != binding
            or problem.cards != tuple(model["cards"])
            or problem.evidence != tuple(sorted(model.get("evidence", {}).items()))
            or problem.scopes != tuple(tuple(f["scope"]) for f in model["factors"])
            or problem.queries != queries or problem.epsilon != epsilon or problem.seed != seed):
        raise RecoveryRefused("BINDING", "block recovery disagrees with the shared query problem")


def reduction_fingerprint(cards, closure, source_binding, deadline):
    """Bind the checked decoder without copying its complete mapping inventory.

    Numerical factor/trace payloads and provenance are bound independently by
    each demand. The upstream exact closure remains the proof of reduction.
    """
    clock = _Clock(deadline)
    digest = hashlib.sha256()
    def item(value):
        clock.poll("recovery exact-reduction binding")
        digest.update(repr(value).encode("ascii")); digest.update(b"\n")
    item(_binding(source_binding))
    for card in cards:
        item(card)
    item("identity" if closure is None else "exact support closure")
    if closure is not None:
        item(str(closure["scalar"]))
        for original, (representative, mapping) in sorted(closure["decoders"].items()):
            item((original, representative))
            for state, value in mapping.items():
                item((state, value))
        for representative, reduced in sorted(closure["rid"].items()):
            item((representative, reduced, tuple(closure["rep_states"][representative])))
    return digest.hexdigest()


def construction_live_bytes(*, source_models, integer_factors, integer_trace,
                            float_cache, forward, deadline, scalars=()):
    """Conservative still-live payload inventory, before sampler release.

    The caller adds its process/container allowance and previous recovery
    owners, then intersects this estimate with fresh RSS headroom. Integer
    trace messages and large rational limbs are included; a post-forward-
    release PAC estimate is not sufficient at this construction boundary.
    """
    clock = _Clock(deadline)
    source = integers = floats = messages = 0
    for model in source_models:
        clock.poll("recovery source memory inventory")
        source += 4096 + 128 * len(model["cards"])
        for factor in model["factors"]:
            clock.poll("recovery source factor memory")
            source += 512 + 128 * len(factor["scope"]) + 16 * len(factor["values"])
            for index, value in enumerate(factor["values"]):
                if index % 1024 == 0:
                    clock.poll("recovery rational limb inventory")
                source += sys.getsizeof(value) + sys.getsizeof(value.numerator) + sys.getsizeof(value.denominator)
    seen = set()
    def integer(factor):
        nonlocal integers
        clock.poll("recovery retained integer trace inventory")
        if id(factor) in seen:
            return
        seen.add(id(factor))
        limb_bytes = (sys.getsizeof(0) + sys.int_info.sizeof_digit *
                      ((factor.bits + sys.int_info.bits_per_digit - 1) // sys.int_info.bits_per_digit))
        integers += (sys.getsizeof(factor.arr) + factor.arr.nbytes + factor.arr.size * limb_bytes
                     + 1024 + 128 * (len(factor.scope) + len(factor.interior) + len(factor.facs)))
    for factor in integer_factors:
        integer(factor)
    for _, snapshot in integer_trace:
        integers += 64 + 16 * len(snapshot)
        for factor in snapshot:
            integer(factor)
    # The last contracted message need not occur in any retained snapshot.
    # Its binary64 copy is accounted here; callers include live integer roots
    # in integer_factors as well as the original integer factors.
    for factor in float_cache.values():
        clock.poll("recovery retained float inventory")
        floats += sys.getsizeof(factor.M) + factor.M.nbytes + 1024 + 128 * (
            len(factor.scope) + len(factor.interior) + len(factor.facs))
    seen_messages = set()
    def message(result):
        nonlocal messages
        if id(result) not in seen_messages:
            seen_messages.add(id(result))
            messages += 1024 + 128 * (len(result.scope) + len(result.interior) + len(result.facs))
            if result.M is not None:
                messages += sys.getsizeof(result.M) + result.M.nbytes
    for _, bucket, result in forward:
        clock.poll("recovery retained forward inventory")
        messages += 2048 + 128 * len(bucket)
        message(result)
        for member in bucket:
            clock.poll("recovery retained forward member inventory")
            message(member)
    for result in scalars:
        clock.poll("recovery retained scalar inventory")
        message(result)
    return dict(source_bytes=source, integer_trace_bytes=integers,
                float_input_bytes=floats, forward_bytes=messages,
                total=source + integers + floats + messages)


class RecoveryAttempt:
    """Lifetime of a complete optional table and its separately charged record."""
    def __init__(self, artifact, record, owner):
        self.artifact, self.record, self._owner = artifact, record, owner

    @property
    def retained_bytes(self):
        return self._owner.bytes + (self.artifact._owner.bytes if self.artifact is not None else 0)

    def close(self):
        if self.artifact is not None:
            self.artifact.close()
            self.artifact = None
        return self._owner.close()


def attempt_conditional(*, numerical_base, previous_rho, epsilon, outer_deadline, **kwargs):
    """Transactional optional policy, returning the old path on local refusal.

    Only a completed conditional artifact changes execution. Binding defects,
    unexpected exceptions and true global expiry never become heuristic misses.
    The caller still executes its original aligned path after a local miss.
    """
    budget = kwargs["budget"]
    planning_deadline = kwargs["deadline"]
    execution_deadline = kwargs["execution_deadline"]
    _Clock(outer_deadline)
    if (any(not isinstance(value, F) or value < 0 for value in (numerical_base, previous_rho, epsilon))
            or not 0 < epsilon <= 1):
        raise RecoveryRefused("INVALID_PLAN", "exact nonnegative global numerical admission is required")
    if execution_deadline > outer_deadline:
        raise RecoveryRefused("INVALID_PLAN", "recovery construction exceeds the enclosing compute deadline")
    # Fixed-schema diagnostic: at most 16 KiB serialized plus Python containers
    # and serialization scratch. No column inventories or factor arrays enter
    # this record. It remains charged independently after the plan is closed.
    record_bytes = 65536
    if kwargs["retained_byte_cap"] < record_bytes:
        raise RecoveryRefused("MEMORY", "optional recovery diagnostic does not fit retained allowance")
    kwargs["retained_byte_cap"] -= record_bytes
    kwargs["bound_first"] = True
    kwargs["automatic_policy_only"] = True
    owner = RV.Owner(budget, "adaptive recovery diagnostic")
    record = dict(policy=HEURISTIC, executed=None, status="INCUMBENT",
                  diagnostic_retained_bytes=record_bytes,
                  planning_deadline=planning_deadline, execution_deadline=execution_deadline)
    plan = artifact = None
    phase_deadline = planning_deadline
    started = I.tnow()
    with RV.Txn(budget, _Clock(planning_deadline), "adaptive recovery diagnostic") as txn:
        token = txn.reserve(record_bytes, "adaptive recovery diagnostic and serialization scratch")
        try:
            try:
                plan = prepare_recovery(**kwargs)
                record.update(demand_fingerprint=plan.demand.fingerprint,
                              comparison=plan.comparison,
                              decision=common_core_decision(plan),
                              planning_s=I.tnow() - started)
                if record["decision"]["proposed"] == CONDITIONAL:
                    prospective = numerical_base + 2 * max(previous_rho, plan.shared.rho_f)
                    record.update(prospective_eps_num=str(prospective), numerical_base=str(numerical_base))
                    if F(I.fup(prospective)) >= epsilon:
                        record.update(status="NUMERICAL_MARGIN_DECLINED",
                                      reason="candidate leaves no strictly positive requested accuracy margin")
                    else:
                        phase_deadline = execution_deadline
                        materialize_started = I.tnow()
                        artifact = plan.materialize(source_binding=kwargs["source_binding"],
                            query_fingerprint=kwargs["query_fingerprint"],
                            demand_fingerprint=plan.demand.fingerprint,
                            deadline=execution_deadline, lowering=CONDITIONAL)
                        artifact.record.update(experimental_explicit=False, selection_origin=HEURISTIC)
                        # The parent record already retains this same bound
                        # comparison; avoid duplicating it in serialized output.
                        artifact.record.pop("comparison", None)
                        record.update(executed=CONDITIONAL, status="COMPLETED",
                                      construction_s=I.tnow() - materialize_started,
                                      construction=artifact.record)
            except (RecoveryRefused, CE.Refused, I.RangeRefused, I.Deadline) as error:
                now = I.tnow()
                if now >= outer_deadline:
                    raise I.Deadline("adaptive recovery at global compute deadline") from error
                if isinstance(error, RecoveryRefused):
                    if error.kind == "DEADLINE":
                        if now < phase_deadline:
                            raise
                    elif error.kind not in {"MEMORY", "ARITHMETIC", "INCOMPARABLE", "UNSUPPORTED"}:
                        raise
                elif isinstance(error, CE.Refused):
                    if error.kind != "MEMORY":
                        raise
                elif isinstance(error, I.Deadline) and now < phase_deadline:
                    raise
                record.update(status="LOCAL_REFUSAL", reason=str(error)[:240],
                              refusal_kind=getattr(error, "kind", type(error).__name__))
            finally:
                if plan is not None:
                    plan.close()
            record.update(total_optional_s=I.tnow() - started,
                          construction_ledger_peak_bytes=budget.peak,
                          construction_ledger_cap_bytes=budget.cap)
            if len(json.dumps(record, separators=(",", ":"), allow_nan=False)) > 16384:
                raise RecoveryRefused("BINDING", "adaptive diagnostic exceeded its fixed schema bound")
            if I.tnow() >= outer_deadline:
                raise I.Deadline("adaptive recovery commit at global compute deadline")
            result = RecoveryAttempt(artifact, record, owner)
            txn.transfer(token, owner)
            record["retained_bytes"] = result.retained_bytes
            return result
        except BaseException:
            if artifact is not None:
                artifact.close()
            raise


def prepare_recovery(*, block, factors, order, cards, targets, trace_ft, trace_var, step_of,
                     source_binding, query_fingerprint, reduction_fingerprint,
                     budget, deadline, retained_byte_cap, max_response_error,
                     plan_byte_cap=1 << 20, output_columns=None, execution_deadline=None,
                     output_target_order=None, bound_first=False, automatic_policy_only=False):
    """Prepare bound alternatives under an existing caller-owned memory budget.

    The caller supplies checked exact-reduction/source identities and existing
    FT/trace inputs; this function binds them, not re-proves the upstream exact
    reduction. All borrowed source arrays remain charged to their original
    owner. New source copies, metadata and the optional tape are charged here.
    The automatic-only mode may stop after a fully bound incomparable policy
    decision; it does not promise either explicitly materializable alternative.
    """
    clock = _Clock(deadline)
    execution_deadline = deadline if execution_deadline is None else execution_deadline
    _Clock(execution_deadline)
    if execution_deadline < deadline:
        raise RecoveryRefused("INVALID_PLAN", "execution deadline precedes optional planning cutoff")
    if (type(retained_byte_cap) is not int or retained_byte_cap < 0 or
            type(plan_byte_cap) is not int or plan_byte_cap < 0 or
            not isinstance(max_response_error, F) or not 0 <= max_response_error <= 1):
        raise RecoveryRefused("INVALID_PLAN", "invalid recovery memory/error admission")
    if type(bound_first) is not bool:
        raise RecoveryRefused("INVALID_PLAN", "bound-first pricing flag must be Boolean")
    if type(automatic_policy_only) is not bool or (automatic_policy_only and not bound_first):
        raise RecoveryRefused("INVALID_PLAN", "automatic policy-only preparation requires Boolean bound-first mode")
    if not _hash_name(query_fingerprint) or not _hash_name(reduction_fingerprint):
        raise RecoveryRefused("BINDING", "query and exact-reduction fingerprints are required")
    if any(not isinstance(values, (tuple, list)) for values in (factors, order, cards, trace_ft)):
        raise RecoveryRefused("INVALID_PLAN", "bounded recovery sequences are required")
    if not isinstance(trace_var, (tuple, list, dict)):
        raise RecoveryRefused("INVALID_PLAN", "bounded trace-variable inventory required")
    if not isinstance(step_of, dict):
        raise RecoveryRefused("INVALID_PLAN", "retained trace step map is required")
    source = _binding(source_binding)
    if any(len(key) > 128 for key, _ in source):
        raise RecoveryRefused("BINDING", "source binding key is too large")
    if any(not isinstance(snapshot, (tuple, list)) for snapshot in trace_ft):
        raise RecoveryRefused("INVALID_PLAN", "bounded recovery trace snapshots are required")
    trace_entries = sum(len(snapshot) for snapshot in trace_ft)
    metadata = 16384 + 1024 * (len(cards) + len(order) + len(factors) + trace_entries + len(source))
    owner = RV.Owner(budget, "recovery plan")
    shared = None
    with RV.Txn(budget, clock, "recovery preparation") as txn:
        meta_token = txn.reserve(metadata, "recovery demand, digest and work-comparison metadata")
        try:
            cards = tuple(cards)
            order = tuple(order)
            factors = tuple(factors)
            trace_ft = tuple(tuple(snapshot) for snapshot in trace_ft)
            if isinstance(trace_var, dict):
                if set(trace_var) != set(range(len(trace_var))):
                    raise RecoveryRefused("BINDING", "trace-variable map is not contiguous")
                trace_var = tuple(trace_var[i] for i in range(len(trace_var)))
            else:
                trace_var = tuple(trace_var)
            step_of = dict(step_of)
            if any(type(card) is not int or card <= 0 for card in cards):
                raise RecoveryRefused("INVALID_PLAN", "invalid recovery cardinality")
            if (len(set(order)) != len(order) or set(order) != set(block.interior) or
                    any(type(v) is not int or not 0 <= v < len(cards) for v in order)):
                raise RecoveryRefused("BINDING", "interior order disagrees with the block")
            boundary = tuple(block.scope)
            if (tuple(sorted(set(boundary))) != boundary or set(boundary).intersection(order)
                    or any(type(v) is not int or not 0 <= v < len(cards) for v in boundary)):
                raise RecoveryRefused("BINDING", "invalid ordered block boundary")
            if targets is not None and not isinstance(targets, (tuple, list, set, frozenset)):
                raise RecoveryRefused("INVALID_PLAN", "bounded target inventory required")
            requested = None if targets is None else frozenset(targets)
            if requested is not None and (any(type(v) is not int for v in requested)
                                           or not requested.issubset(order)):
                raise RecoveryRefused("BINDING", "requested recovery target is outside this block")
            chosen = tuple(v for v in order if requested is None or v in requested)
            ncolumns = sum(cards[v] for v in chosen)
            rows = math.prod(cards[v] for v in boundary) if chosen else 0
            if rows.bit_length() > 63 or (rows * ncolumns).bit_length() > 63:
                raise RecoveryRefused("MEMORY", "boundary table exceeds the count domain")
            column_bytes = 1024 * ncolumns
            column_token = txn.reserve(column_bytes, "recovery full-state column descriptors")
            metadata += column_bytes
            kernel_columns = tuple((v, state) for v in chosen for state in range(cards[v]))
            if output_target_order is not None:
                if (output_columns is not None or not isinstance(output_target_order, (tuple, list))
                        or len(output_target_order) != len(chosen)
                        or any(type(v) is not int for v in output_target_order)
                        or set(output_target_order) != set(chosen)):
                    raise RecoveryRefused("BINDING", "output target order differs from the demanded family")
                output_columns = tuple((v, state) for v in output_target_order for state in range(cards[v]))
            if output_columns is not None and not isinstance(output_columns, (tuple, list)):
                raise RecoveryRefused("BINDING", "output columns must be a bounded full-state inventory")
            if output_columns is not None and (len(output_columns) != ncolumns or
                    any(not isinstance(pair, (tuple, list)) or len(pair) != 2 or
                        any(type(value) is not int for value in pair) for pair in output_columns)):
                raise RecoveryRefused("BINDING", "invalid output column inventory")
            columns = kernel_columns if output_columns is None else tuple(map(tuple, output_columns))
            if len(set(columns)) != ncolumns or set(columns) != set(kernel_columns):
                raise RecoveryRefused("BINDING", "output columns differ from the demanded full-state family")
            for v in order if chosen else ():
                at = step_of.get(v)
                if (type(at) is not int or not 0 <= at < len(trace_ft)
                        or at >= len(trace_var) or trace_var[at] != v):
                    raise RecoveryRefused("BINDING", "interior variable does not match its retained trace step")
            lower_bound = lower_refusal = None
            if chosen and bound_first:
                bound_record_token = txn.reserve(4096, "recovery lower-bound record")
                shared_bound_record_token = txn.reserve(4096, "recovery shared lower-bound record")
                metadata += 8192
                bound_token = txn.reserve(4096 + 512 * (len(cards) + len(order) + len(chosen)),
                                          "temporary recovery lower-bound accumulator and union")
                builder = None
                try:
                    builder = W.LegacyLowerBound(cards, boundary, order, chosen, step_of, trace_var,
                        poll=lambda: clock.poll("legacy lower-bound scope evidence"))
                except W.WorkRefused as error:
                    lower_refusal = error.reason

                def observe_snapshot(x, union):
                    nonlocal builder, lower_refusal
                    try:
                        builder.observe(x, union)
                    except W.WorkRefused as error:
                        lower_refusal = error.reason
                        builder = None
                        return False
                    return True

                digest, positive = _input_hash(block, factors, chosen, trace_ft, trace_var, step_of, clock, cards,
                    snapshot_observer=observe_snapshot if builder is not None else None, with_positivity=True)
                if builder is not None:
                    try:
                        lower_bound = builder.finish()
                    except W.WorkRefused as error:
                        lower_refusal = error.reason
                # All observed unions and helper frames are now gone. Only a
                # bounded scalar record survives under its separate token.
                builder = observe_snapshot = None
                txn.release(bound_token)
                txn.transfer(bound_record_token, owner)
                if lower_bound is not None:
                    lower_bound["input_fingerprint"] = digest
            elif chosen:
                digest, positive = _input_hash(block, factors, chosen, trace_ft, trace_var, step_of,
                                              clock, cards, with_positivity=True)
            else:
                digest = _json_hash(("no recovery", source, query_fingerprint))
            identity = dict(schema=SCHEMA, source=source, query=query_fingerprint,
                            reduction=reduction_fingerprint, cards=cards, boundary=boundary,
                            order=order, requested="all" if requested is None else sorted(requested),
                            targets=chosen, columns=columns, kernel_columns=kernel_columns, inputs=digest)
            demand = RecoveryDemand(source, query_fingerprint, reduction_fingerprint,
                                    cards, boundary, order, chosen, columns, kernel_columns, digest,
                                    _json_hash(identity), rows, metadata)
            comparison = dict(status="NO_WORK" if not chosen else "INCOMPARABLE",
                              automatic_choice=NONE if not chosen else ALIGNED,
                              reason="no interior output demanded" if not chosen else
                              "complete construction cost is not known; retain incumbent",
                              legacy=None, shared=None, strictly_positive_inputs=None)
            if bound_first:
                comparison.update(pricing="two-sided-forward-lower-bounds",
                                  legacy_lower_bound=lower_bound,
                                  legacy_lower_bound_refusal=lower_refusal,
                                  shared_lower_bound=None, shared_lower_bound_refusal=None,
                                  exact_legacy_inspection="NOT_STARTED",
                                  exact_shared_inspection="NOT_STARTED")
            if chosen:
                shared_bound_token = None
                source_union = None
                if bound_first:
                    shared_bound_token = txn.reserve(
                        4096 + 512 * (len(cards) + len(boundary) + len(order)),
                        "temporary recovery shared lower-bound source union")
                    source_union = set()
                allowed = set(boundary) | set(order)
                provenance = set()
                for factor in factors:
                    clock.poll("recovery block provenance")
                    if (not set(factor.scope).issubset(allowed) or provenance.intersection(factor.facs)):
                        raise RecoveryRefused("BINDING", "source factor scope/provenance does not partition the block")
                    provenance.update(factor.facs)
                    if source_union is not None:
                        source_union.update(factor.scope)
                if provenance != set(block.facs):
                    raise RecoveryRefused("BINDING", "source factors do not cover the bound block")
                # Every table in this property was fully validated and hashed
                # above. The shape check there also fixes its complete volume.
                # Reuse that exact input property, never sample support.
                comparison["strictly_positive_inputs"] = positive
                # The fixed automatic selector cannot choose conditional work
                # when positive-path counts are unavailable. Full hash, demand
                # and provenance checks above still precede this decision.
                # Explicit/private preparation retains both alternatives.
                policy_incomparable = automatic_policy_only and not positive
                if policy_incomparable:
                    comparison.update(operation_counts_admissible=False,
                        exact_legacy_inspection="SKIPPED_POLICY_INCOMPARABLE",
                        exact_shared_inspection="SKIPPED_POLICY_INCOMPARABLE",
                        reason="automatic policy retains incumbent without positive-path counts")
                if bound_first:
                    if positive:
                        try:
                            shared_lower = W.shared_forward_lower_bound(cards, boundary, order, source_union,
                                poll=lambda: clock.poll("shared lower-bound source evidence"))
                            shared_lower.update(input_fingerprint=digest, demand_fingerprint=demand.fingerprint)
                            comparison["shared_lower_bound"] = shared_lower
                        except W.WorkRefused as error:
                            comparison["shared_lower_bound_refusal"] = error.reason
                    else:
                        comparison["shared_lower_bound_refusal"] = "zero/nonpositive inputs do not admit the positive-path bound"
                    # No union or helper traceback remains live at release.
                    source_union = None
                    txn.release(shared_bound_token)
                    txn.transfer(shared_bound_record_token, owner)
                exponent_bound = (sum(abs(f.e) + f.R + 2 for f in factors)
                                  + sum(cards[v].bit_length() for v in order))
                if 4 * exponent_bound >= 1 << 50:
                    raise RecoveryRefused("ARITHMETIC", "shared exponent sums leave the exact-integer float domain")
                replays = []
                def inspect_legacy():
                    work_token = None
                    try:
                        # This complete record alone can price replay memory.
                        # A lower bound never substitutes for its workspace.
                        work_bytes = W.inspection_workspace_bytes(cards, trace_ft,
                            poll=lambda: clock.poll("recovery inspection scratch admission"))
                        comparison["work_inspection_workspace_bytes"] = work_bytes
                        work_token = txn.reserve(work_bytes, "temporary indexed recovery inspection")
                        legacy = W.legacy_work(block, chosen, cards, trace_ft, trace_var, step_of,
                                               poll=lambda: clock.poll("legacy recovery work inspection"), capture=replays)
                        comparison["legacy"] = legacy
                        comparison["exact_legacy_inspection"] = "COMPLETED"
                        comparison["operation_counts_admissible"] = positive
                        if not positive:
                            comparison["reason"] = "zero/nonpositive branches make exact operation comparison unavailable"
                    except W.WorkRefused as error:
                        comparison["reason"] = error.reason
                        comparison["exact_legacy_inspection"] = "REFUSED"
                        comparison["operation_counts_admissible"] = False
                    # The handled exception's frame is gone before rollback.
                    # Escaping errors retain the token until the Txn unwinds.
                    if work_token is not None:
                        if replays:
                            replay_token = txn.reserve(sum(p.metadata_bytes for p in replays), 'retained executable recovery tapes')
                            txn.transfer(replay_token, owner)
                        txn.release(work_token)

                if not bound_first:
                    inspect_legacy()
                else:
                    comparison["operation_counts_admissible"] = positive
                incumbent_settled = False
                if (bound_first and positive and lower_bound is not None
                        and type(lower_bound.get("guaranteed_replay_eliminations")) is int
                        and lower_bound["guaranteed_replay_eliminations"] == 0
                        and comparison.get("shared_lower_bound") is not None):
                    # This structural condition changes only pricing order.
                    # The complete legacy record still owns memory admission.
                    inspect_legacy()
                    incumbent_settled = (comparison.get("legacy") is not None and
                        comparison["legacy"]["declared_primary_cost"] <=
                        comparison["shared_lower_bound"]["declared_primary_lower_bound"])
                    if incumbent_settled:
                        comparison["exact_shared_inspection"] = "SKIPPED_INCUMBENT_BOUND"
                # Optional new construction may refuse without erasing the
                # complete incumbent description. Global expiry still escapes.
                shared_reservation = (2 * sum(f.M.nbytes for f in factors) + plan_byte_cap
                                      + 32768 + 2048 * (len(factors) + len(order) + len(columns)))
                shared_token = None
                shared_failed = False
                if not incumbent_settled and not policy_incomparable:
                    try:
                        shared_token = txn.reserve(shared_reservation, "recovery shared source copies and program construction")
                        shared = I.SharedBlock(block, factors, order, cards,
                                               {v: i for i, v in enumerate(boundary)},
                                               target_variables=frozenset(chosen), deadline=deadline,
                                               plan_byte_cap=plan_byte_cap, program_deadline=deadline)
                        if shared.program is None:
                            detail = shared.computation_plan
                            comparison["shared_compiler_refusal"] = {
                                key: detail.get(key) for key in ("status", "kind", "reason", "metadata_bytes",
                                    "construction_count", "global_forward_retained")}
                            raise W.WorkRefused("shared compiler did not return a bound tape")
                        shared_work_bytes = W.shared_inspection_workspace_bytes(shared.program, cards,
                            poll=lambda: clock.poll("shared recovery inspection scratch admission"))
                        comparison["shared_work_inspection_workspace_bytes"] = shared_work_bytes
                        work_token = txn.reserve(shared_work_bytes, "temporary shared recovery inspection")
                        shared_work_refusal = None
                        try:
                            comparison["shared"] = W.shared_work(shared.program, cards, rows,
                                                                 poll=lambda: clock.poll("shared recovery work inspection"))
                            if bound_first:
                                comparison["exact_shared_inspection"] = "COMPLETED"
                        except W.WorkRefused as error:
                            shared_work_refusal = error.reason
                        # Leave the caught exception scope first: its traceback
                        # can own canonical cache/index locals until it is cleared.
                        # Unexpected/absolute expiry unwinds the enclosing Txn.
                        txn.release(work_token)
                        work_token = None
                        if shared_work_refusal is not None:
                            raise W.WorkRefused(shared_work_refusal)
                    except (W.WorkRefused, I.RangeRefused, CE.Refused) as error:
                        if isinstance(error, CE.Refused) and error.kind != "MEMORY":
                            raise
                        clock.poll("optional shared construction refusal")
                        comparison["shared_refusal"] = str(error)
                        if hasattr(error, "plan_record"): comparison["shared_compiler_refusal"] = error.plan_record
                        if bound_first:
                            comparison["exact_shared_inspection"] = "REFUSED"
                        shared = None
                        shared_failed = True
                # A failed constructor can keep arrays in its traceback. Do
                # not release their reservation until that caught scope ends.
                if shared_failed and shared_token is not None:
                    txn.release(shared_token)
                    shared_token = None
                if bound_first and not policy_incomparable:
                    # Both records describe the same four-category heuristic.
                    # The incumbent record here is only a certified minimum.
                    settled = (positive and lower_bound is not None and shared is not None
                               and comparison.get("shared") is not None
                               and comparison["shared"]["declared_primary_cost"]
                               < lower_bound["declared_primary_lower_bound"])
                    if settled and comparison.get("exact_legacy_inspection") == "NOT_STARTED":
                        comparison["exact_legacy_inspection"] = "SKIPPED_STRICT_BOUND"
                    elif comparison.get("exact_legacy_inspection") == "NOT_STARTED":
                        # A live shared source/tape remains charged while the
                        # exact legacy scratch is admitted. A failed shared
                        # constructor has already released its own token.
                        inspect_legacy()
                comparison.update(shared_reserved_bytes=shared_reservation if shared is not None else 0,
                                  shared_program_bytes=shared.program_metadata_bytes if shared is not None else 0,
                                  shared_program_fingerprint=shared.program.fingerprint if shared is not None else None,
                                  shared_response_error_bound=(str(2 * shared.rho_f + block.rho + 4 * I.UF)
                                                               if shared is not None else None),
                                  response_error_allowance=str(max_response_error))
                if shared_token is not None:
                    for factor in shared.facs:
                        factor["M2"].flags.writeable = False
                    txn.transfer(shared_token, owner)
            clock.poll("recovery plan commit")
            plan = RecoveryPlan(demand, block, factors, trace_ft, trace_var, step_of,
                                shared, comparison, budget, retained_byte_cap, max_response_error, execution_deadline, owner,
                                replays if chosen else ())
            txn.transfer(meta_token, owner)
            txn.transfer(column_token, owner)
            return plan
        except BaseException:
            shared = None
            owner.close()
            raise
