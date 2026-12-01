"""Optional, bound recovery lowerings; not wired into integrated.solve.

The existing sampler, weights, normalizer, risk family and publication are not
called or changed here. Artifacts have explicit normalization semantics. A
structural comparison with missing cost categories cannot select a new default;
an admitted experimental lowering may still be executed for qualification.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json
import math

import numpy as np

from pgm.algorithms.block import integrated as I
from pgm.algorithms.block import recovery_work as W
from pgm.algorithms.quotient import coarse_envelope as CE
from pgm.algorithms.quotient import reservation as RV


ALIGNED = "aligned_numerator_table"
CONDITIONAL = "conditional_response_table"
NONE = "no_interior_recovery"
SCHEMA = "pgm.recovery-demand/1"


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


def _ft_hash(ft, clock, cards):
    clock.poll("recovery table binding")
    if not isinstance(ft.M, np.ndarray) or ft.M.dtype != np.dtype("float64") or not ft.M.flags.c_contiguous:
        raise RecoveryRefused("BINDING", "recovery requires contiguous binary64 input tables")
    if (any(type(v) is not int or not 0 <= v < len(cards) for v in ft.scope)
            or tuple(sorted(set(ft.scope))) != tuple(ft.scope)
            or ft.M.shape != tuple(cards[v] for v in ft.scope)
            or type(ft.e) is not int or abs(ft.e) >= 1 << 50
            or type(ft.R) is not int or not 0 <= ft.R <= I.RANGE_BUDGET
            or not isinstance(ft.rho, F) or ft.rho < 0):
        raise RecoveryRefused("BINDING", "recovery factor axes, shape or enclosure metadata are invalid")
    smallest, largest = math.inf, 0.0
    for index, value in enumerate(ft.M.flat):
        value = float(value)
        if not math.isfinite(value) or value < 0:
            raise RecoveryRefused("BINDING", "recovery factors must have finite nonnegative mantissas")
        if value > 0:
            smallest, largest = min(smallest, value), max(largest, value)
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
    return digest.hexdigest()


def _input_hash(block, factors, targets, trace_ft, trace_var, step_of, clock, cards):
    memo = {}

    def table(ft):
        key = id(ft)
        if key not in memo:
            memo[key] = _ft_hash(ft, clock, cards)
        return memo[key]

    records = [table(block), [table(f) for f in factors]]
    for x in targets:
        clock.poll("recovery trace binding")
        at = step_of[x]
        snapshot = [table(f) for f in trace_ft[at] if f.facs <= block.facs]
        later = [(step_of[u], trace_var[step_of[u]]) for u in block.interior if step_of[u] > at]
        records.append((x, at, snapshot, sorted(later)))
    return _json_hash(records)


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
                 shared, comparison, budget, retained_byte_cap, max_response_error, deadline, owner):
        self.demand, self.block, self.factors = demand, block, factors
        self.trace_ft, self.trace_var, self.step_of = trace_ft, trace_var, step_of
        self.shared, self.comparison, self.budget = shared, comparison, budget
        self.retained_byte_cap, self.max_response_error = retained_byte_cap, max_response_error
        self.deadline = deadline
        self._owner = owner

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
                    or tuple(self.shared.cols) != demand.columns or tuple(self.shared.bvars) != demand.boundary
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
                        data[start:stop] = values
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
                    rhos = []
                    stats = {"query_work": 0}
                    completed = 0
                    for x in demand.targets:
                        clock.poll("legacy recovery target")
                        response = I.recover_query_table_float(self.block, x, demand.cards,
                            self.trace_ft, self.trace_var, self.step_of, deadline, stats)
                        if response is None:
                            raise RecoveryRefused("MEMORY", "legacy retained elimination exceeded its table cap")
                        scale = math.ldexp(1.0, response.e - self.block.e)
                        for state in range(demand.cards[x]):
                            col = response.M[..., state].reshape(-1) * scale
                            positive = col[col > 0]
                            if (not np.all(np.isfinite(col)) or
                                    (positive.size and float(positive.min()) < math.ldexp(1.0, -1000))):
                                raise RecoveryRefused("ARITHMETIC", "legacy alignment leaves the admitted normal range")
                            data[:, completed] = col
                            rhos.append(response.rho)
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


def prepare_recovery(*, block, factors, order, cards, targets, trace_ft, trace_var, step_of,
                     source_binding, query_fingerprint, reduction_fingerprint,
                     budget, deadline, retained_byte_cap, max_response_error,
                     plan_byte_cap=1 << 20):
    """Prepare bound alternatives under an existing caller-owned memory budget.

    The caller supplies checked exact-reduction/source identities and existing
    FT/trace inputs; this function binds them, not re-proves the upstream exact
    reduction. All borrowed source arrays remain charged to their original
    owner. New source copies, metadata and the optional tape are charged here.
    """
    clock = _Clock(deadline)
    if (type(retained_byte_cap) is not int or retained_byte_cap < 0 or
            type(plan_byte_cap) is not int or plan_byte_cap < 0 or
            not isinstance(max_response_error, F) or not 0 <= max_response_error <= 1):
        raise RecoveryRefused("INVALID_PLAN", "invalid recovery memory/error admission")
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
            column_bytes = 512 * ncolumns
            column_token = txn.reserve(column_bytes, "recovery full-state column descriptors")
            metadata += column_bytes
            columns = tuple((v, state) for v in chosen for state in range(cards[v]))
            for v in order if chosen else ():
                at = step_of.get(v)
                if (type(at) is not int or not 0 <= at < len(trace_ft)
                        or at >= len(trace_var) or trace_var[at] != v):
                    raise RecoveryRefused("BINDING", "interior variable does not match its retained trace step")
            digest = (_input_hash(block, factors, chosen, trace_ft, trace_var, step_of, clock, cards)
                      if chosen else _json_hash(("no recovery", source, query_fingerprint)))
            identity = dict(schema=SCHEMA, source=source, query=query_fingerprint,
                            reduction=reduction_fingerprint, cards=cards, boundary=boundary,
                            order=order, requested="all" if requested is None else sorted(requested),
                            targets=chosen, columns=columns, inputs=digest)
            demand = RecoveryDemand(source, query_fingerprint, reduction_fingerprint,
                                    cards, boundary, order, chosen, columns, digest,
                                    _json_hash(identity), rows, metadata)
            comparison = dict(status="NO_WORK" if not chosen else "INCOMPARABLE",
                              automatic_choice=NONE if not chosen else ALIGNED,
                              reason="no interior output demanded" if not chosen else
                              "complete construction cost is not known; retain incumbent",
                              legacy=None, shared=None, strictly_positive_inputs=None)
            if chosen:
                allowed = set(boundary) | set(order)
                provenance = set()
                for factor in factors:
                    clock.poll("recovery block provenance")
                    if (not set(factor.scope).issubset(allowed) or provenance.intersection(factor.facs)):
                        raise RecoveryRefused("BINDING", "source factor scope/provenance does not partition the block")
                    provenance.update(factor.facs)
                if provenance != set(block.facs):
                    raise RecoveryRefused("BINDING", "source factors do not cover the bound block")
                positive = True
                seen = set()
                inputs = [block, *factors]
                for x in chosen:
                    inputs.extend(f for f in trace_ft[step_of[x]] if f.facs <= block.facs)
                for factor in inputs:
                    if id(factor) in seen:
                        continue
                    seen.add(id(factor))
                    if factor.M.size != math.prod(cards[v] for v in factor.scope):
                        raise RecoveryRefused("BINDING", "factor shape disagrees with bound cardinalities")
                    for index, value in enumerate(factor.M.flat):
                        if not math.isfinite(float(value)) or value <= 0:
                            positive = False
                        if index % 1024 == 0:
                            clock.poll("recovery work-count positivity precondition")
                comparison["strictly_positive_inputs"] = positive
                exponent_bound = (sum(abs(f.e) + f.R + 2 for f in factors)
                                  + sum(cards[v].bit_length() for v in order))
                if 4 * exponent_bound >= 1 << 50:
                    raise RecoveryRefused("ARITHMETIC", "shared exponent sums leave the exact-integer float domain")
                try:
                    # The legacy record also bounds replay memory; its value
                    # counts are not advertised as actual on a zero branch.
                    legacy = W.legacy_work(block, chosen, cards, trace_ft, trace_var, step_of,
                                           poll=lambda: clock.poll("legacy recovery work inspection"))
                    comparison["legacy"] = legacy
                    if not positive:
                        comparison["reason"] = "zero/nonpositive branches make exact operation comparison unavailable"
                        comparison["operation_counts_admissible"] = False
                    else:
                        comparison["operation_counts_admissible"] = True
                except W.WorkRefused as error:
                    comparison["reason"] = error.reason
                    comparison["operation_counts_admissible"] = False
                # Optional new construction may refuse without erasing the
                # complete incumbent description. Global expiry still escapes.
                shared_reservation = (2 * sum(f.M.nbytes for f in factors) + plan_byte_cap
                                      + 32768 + 2048 * (len(factors) + len(order) + len(columns)))
                shared_token = None
                try:
                    shared_token = txn.reserve(shared_reservation, "recovery shared source copies and program construction")
                    shared = I.SharedBlock(block, factors, order, cards,
                                           {v: i for i, v in enumerate(boundary)},
                                           target_variables=frozenset(chosen), deadline=deadline,
                                           plan_byte_cap=plan_byte_cap)
                    if shared.program is None:
                        raise W.WorkRefused("shared compiler did not return a bound tape")
                    comparison["shared"] = W.shared_work(shared.program, cards, rows,
                                                         poll=lambda: clock.poll("shared recovery work inspection"))
                except (W.WorkRefused, I.RangeRefused, CE.Refused) as error:
                    if isinstance(error, CE.Refused) and error.kind != "MEMORY":
                        raise
                    clock.poll("optional shared construction refusal")
                    comparison["shared_refusal"] = str(error)
                    shared = None
                    if shared_token is not None:
                        txn.release(shared_token)
                        shared_token = None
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
                                shared, comparison, budget, retained_byte_cap, max_response_error, deadline, owner)
            txn.transfer(meta_token, owner)
            txn.transfer(column_token, owner)
            return plan
        except BaseException:
            shared = None
            owner.close()
            raise
