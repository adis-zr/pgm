"""INTEGRATED block-contraction inference, v2 (round 4, 19 Nov 2026). Repairs after the overseer's reproduction of two numerical defects in v1:
  (1) relative-error bounds are EXACT RATIONALS (Fraction), never float expressions that absorb u = 2^-53 into 1.0; they become floats only by rounding UP at the point of use;
  (2) every product of float tables is PRE-CHECKED: the sum of the operands' dynamic ranges (bits from the maximum down to the smallest nonzero entry) must stay within
      1000 bits, so no positive product can underflow; a violation REFUSES the float path (typed NUMERIC_RANGE_REFUSED) before any information is lost. A float zero is
      therefore always an exact zero (ZERO_EVIDENCE from U = 0 stays exact);
  (3) the confidence-set inversion is conservative: accumulators are widened by their exact accumulation bound as a function of the ACTUAL draw count t (no fixed horizon),
      the quadratic feasibility is evaluated with outward-rounded float arithmetic, and the excluded root intervals are shrunk by bisection on the upper-bounded function;
  (4) the complete streaming loop (proposal draws, weights, query responses, certificate updates) is BATCH-VECTORIZED with the certificate's predictable quantities fixed per
      batch (any predictable choice is valid), and two predictable lambda schedules are selectable: 'baseline' (1 / sqrt(t log t)) and 'targeted'
      (lambda = 2 E[X] eps / (v + 2 E[X] eps), the overseer's accuracy-targeted heuristic; validity from predictability alone).
Mathematics as in NOTE.md sections 5-6; the widening terms are now derived from the tracked exact bounds (section 7)."""
import sys, os, json, time, argparse, random, resource, math, itertools, hashlib
T_PROCESS_START = time.monotonic()
from fractions import Fraction as F
from math import prod, inf, log2, frexp, ldexp, nextafter
sys.set_int_max_str_digits(0)
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
from pgm.algorithms.block import blockres as BR
from pgm.algorithms.block import support_closure as SC
from pgm.algorithms.block import signed_evidence as SE
from pgm.algorithms.block import layered_contraction as LC
from pgm.algorithms.block import ancestral_response as AR
from pgm.algorithms.block.blockres import tnow, Deadline, lg

VERSION = 'blockres-integrated-v2.13.2 (2026-11-23 round 22c final: physical-graph admission of the ancestral constructor -- source cliques and elimination fill charged before allocation with polls inside those operations (the R22b review patch applied unchanged; no change to source scopes, recognition, order, decoder, arithmetic or the executor); v2.13.1 round 22b closeout: incumbent precedence (the layered route recognises, admits and executes before the ancestral constructor is attempted; AR binds to model_orig after closure; a global deadline before / after AR returns DEADLINE with no fallback; LC.RecognitionRefused handled at the AR boundary) and the ancestral constructor\'s bounded execution (compact path witness charged before the walk, merges / transported polynomials / physical adjacency charged before they are built with subset-length-aware term costs, transport products bit-checked, polls inside every large loop); v2.13 round 22: NORMALIZED ANCESTRAL RESPONSES (ancestral_response.py): exact multiplexer / founder / uniform-rooted selector-path roles recognised on the ORIGINAL model by entrywise table identities; alleles of residual factors or evidence and their full ancestor closure are retained, every other allele and every selector-path prefix before its earliest needed node is erased with an exact scalar (founder masses, uniform prefixes); the removed coordinates are recovered by sparse affine Walsh responses (retained alleles as indicators, erased-prefix characters transported by the XOR-of-edge-paths rule) evaluated from Boolean query auxiliaries appended to the retained core and solved by the UNCHANGED certified native executor (deterministic weighted-min-product order, physical certificate, forecast admission after the established layered route declines); exact signed affine interval decode, outward 2^-52 compaction, epsilon-safe normalized points; Z = executor enclosure x cancelled scalars incl. the erasure scalar; --no-ancestral-response = the v2.12.1 comparator path; v2.12.1 round 20b admission closeout: the layered constructor forecasts the PHYSICAL graph the executor lowers (every retained evidence-restricted source scope incl. scoped constants, the full bucket order incl. one-state / factorless / observed buckets) instead of its recognition graph; cooperative deadline polls inside the exact RREF / matrix construction / local-cost / order loops with storage admission before dense exact structures and early refusal of hopeless candidates; no change to arithmetic, query recovery, dispatch or the selected target order; v2.12 round 20: CERTIFIED LAYERED CONTRACTION (layered_contraction.py): local blocks joined by matching binary channels are recognised on the ORIGINAL evidence-restricted model by exact rational predicates and an exact affine chain alignment (bounded sign search, two validated proposals: all-local cores / residuals confined to a folded terminal pair), compiled into a complete elimination order with a primal-graph volume certificate, admitted by a conservative live-state and work forecast against the memory policy headroom and the remaining deadline, and executed by the EXISTING certified native executor (compiled nonnegative bucket contraction + zero-safe all-singleton reverse, reciprocal-envelope labels, exact N / Z enclosure); every original row published as an outward 2^-52 compaction (DETERMINISTIC; EXACT for point enclosures), Z as an enclosure from the kernel normalizer label; typed refusals fall back; a refusal at the global deadline returns DEADLINE; --no-layered-contraction = the v2.11.2 comparator path; v2.11.2 round 19b closeout: final deadline guards in the signed route -- polled while validating the original rows, after the answer finalization before success is returned, and at the end of recognition; the typed refusal returns DEADLINE with nothing published; no arithmetic / output / policy change; v2.11.1 round 19b bounded-execution repair: the evidence-expansion estimate covers the simultaneous live state of both phases (plan matrix, per-subset arrays with integer limbs, signed accumulators at global-denominator bits, prefix temporaries, numerator mapping, original rows) and admits by max; deadline polled inside chain walks, the coefficient matrix, root loops, prefix walks, row building, with final guards; headroom computed from the current RSS in bytes (psutil; ru_maxrss converted per platform); a refusal at the global deadline returns DEADLINE without fallback work; v2.11 round 19: SIGNED EVIDENCE EXPANSION as an exact algebraic operator (signed_evidence.py): the independent-root noisy-OR chain family is recognised on the ORIGINAL model before closure (0.1 s allowance), executed right after closure under the remaining deadline and a 256 MiB / headroom workspace budget, and finalised directly on the original queries (outward dyadic 2^-40 enclosures, DETERMINISTIC; no closure decoder / scalar); typed refusals fall back to the existing route; --no-evidence-expansion = the R18 comparator path; v2.10.1 round 18 bounds fix: the closure allowance runs from the closure start, the deadline is polled at entry and per factor while materialising the support rows; v2.10: EXACT SUPPORT CLOSURE before the partition -- generalized arc consistency + batched factor-implied bijection quotient + weight-preserving substitution to a fixed point (support_closure.py), bounded by a 0.5 s allowance and a 128 MiB live-byte ceiling with a typed fallback to the original model; the engine runs on the reduced model and every ORIGINAL requested coordinate is decoded (fixed -> EXACT 1/0, outside the image -> EXACT 0, alias -> its representative row), nothing published without the positive-mass witness, the original denominator kept; --no-support-closure = the frozen v2.9.4 path; v2.9.4 round 17: response-cache charge measures the retained objects (sys.getsizeof + payload + dict growth), the optional cache is allotted from the capacity left after the mandatory plan and never enters cap admission, the cache helper polls the deadline at entry; v2.9.3 round 16: shared-block responses reused ACROSS batches (byte-budgeted cache keyed by the full boundary assignment; same deterministic value and envelope; failures never cached; counted in the memory plan); v2.9.2 round 15: raw reverse outputs consumed as each rescaled derivative is made (no second retained output set); blocks whose dense precomputation window expired take the shared representation instead of being skipped (all requested queries eligible); v2.9.1 round 14: reverse pass releases a message mantissa at its CONSUMER step (proved lifetime invariant; v2.9 released at its own step, so mantissa and derivative coexisted), memory plan simulates the implemented lifetimes incl. transient member outputs; v2.9 round 13: exact route executes under the contract for unsplit constructions: tiled reverse step (TILE_BUDGET), forward tables released after use with a deterministic rebuild for the PAC fallback, trace-simulated reverse live bytes in the memory plan; shared path: explicit fixed workspace term, deadline polled at entry and per factor gather, checked exponent conversion (no clamp); v2.8 round 12 repair: shared recovery under the FT range lemma (per-sample range bits, product pre-checks, finite checks, static preflight, typed refusal preserving the completed prefix); trace-simulated live-bytes bound and microbatch policy; deadline polled inside the shared forward / backward; active-row + unique-boundary evaluation; executor cross-check under a joint host budget; v2.7.1: a deadline inside a shared-response batch abandons only that batch and reports the retained draws / certificate state; the backward pass keeps message mantissas (v2.7 freed them and broke the PAC fallback after a refused exact route: CSP_13 crash); v2.7 round 11 post-freeze RESOURCE patch: forward mantissas released as their log tables are built; backward derivatives and consumed messages freed per step; exact-route peak estimate in the memory policy (typed skip); v2.6 round 11: guarded deterministic ratios + validated publication (F1); compact root allowance (F2); exact route before any PAC preparation; process-wide memory policy (dry-run planner, cap ladder, usable 2.5 GiB, lazy sampler tables, forward messages released); shared block recovery for both routes (exact: one backward per block seeded by D_b; PAC: batched clamped-boundary responses when dense tables do not fit); batch size under the policy; v2.5 round 10: compact conservative error bounds everywhere (no exact powers / long exact products); byte-budgeted interior-query recovery with in-place stacking (typed RESOURCE skips); interior deadline check in the backward pass; v2.4 round 9: incremental scalar products; WMB weights as exact Fractions summing to 1 within the admitted domain (> 20 groups rejected); pass-through envelope + float-only message error with domain-checked conversions; proposal selection by CERTIFIED caps; v2.3 round 8: root derivatives = products of the other scalar roots (disconnected components); a requested executor cross-check must succeed and cover every published separator coordinate; dyadic 2^-52 outward compaction of deterministic enclosures; coherent guarantee labels; v2.2 round 7: split census; EXACT ROUTE for unsplit constructions = shared backward differential + per-block retained VE, deterministic intervals, existing certified executor as independent cross-check of the separator marginals; v2.1 round 5: power-of-two exponents cancelled exactly before any float log; widening from the actual tracked log magnitudes; v2 round 4: exact-rational error bounds, product underflow pre-check, conservative inversion, batch loop, lambda schedules)'
UF = F(1, 1 << 53); U = 2.0 ** -53
RANGE_BUDGET = 1000                  # bits: sum of operand ranges allowed in ONE product (its smallest nonzero entry stays >= 2^-1000 of its max: normal, nonzero)
RANGE_BITS = 900                     # a table whose smallest nonzero entry is below 2^-900 of its maximum is refused outright
MIN_BITS = 64
PROB_TRUNC_LOG2 = -900
FLOAT_BYTE_CAP = 256 << 20
PROCESS_HEADROOM_BYTES = 160 << 20      # process overhead / numpy headroom reserved in the memory plan (measured 105-242 MiB on the panel)
CAP_LADDER = (1 << 22, 1 << 20, 1 << 18, 1 << 16, 1 << 14, 1 << 12, 1 << 10)
USABLE_BYTES = 2560 << 20               # usable ceiling of the 3 GiB contract for the process-wide memory plan (module-level so a control can inject a smaller limit)
TILE_BUDGET = 256 << 20                 # workspace budget of ONE tiled reverse step of the exact route ((2k + 3) tile-sized arrays)
RESPONSE_CACHE_BUDGET = 64 << 20        # MAXIMUM retained bytes of shared-block responses reused across batches; the per-solve allowance is min(this, the capacity left after the mandatory plan) and 0 when no block is shared: the OPTIONAL cache never lowers the proposal cap or refuses a route
BATCH_BUDGET = 384 << 20                # ONE budget for everything allocated per batch in the stream: the response matrix + certificate temporaries + the shared-block workspace (chunked)
ANCESTRAL_RESPONSE_DEFAULT = True       # round 22: the normalized ancestral-response constructor (exact multiplexer / founder / selector-path roles -> ancestral retention + prefix cuts + sparse Walsh responses + Boolean query auxiliaries -> the unchanged native executor -> exact signed affine decode of every original coordinate); frozen-path suites set it False
ANCESTRAL_CONSTRUCTION_S = 1.0          # ONE construction allowance anchored at the construction's own start (also bounded by the global deadline); charged
ANCESTRAL_BYTE_CAP = 1536 << 20         # ceiling of the route's physical forecast (also bounded by USABLE_BYTES - current RSS); the executor's kernel cap is the hard bound
LAYERED_CONTRACTION_DEFAULT = True      # round 20: the certified layered-contraction constructor (local blocks joined by matching binary channels -> a checked elimination order run by the existing certified native executor); frozen-path suites set it False
LAYERED_RECOGNITION_S = 1.0             # recognition allowance of the layered constructor (also bounded by the global deadline); charged
LAYERED_BYTE_CAP = 1536 << 20           # ceiling of the layered route's forecast live state (also bounded by USABLE_BYTES - current RSS); the executor's own kernel cap is the hard bound
EVIDENCE_EXPANSION_DEFAULT = True       # round 19: the signed evidence-expansion operator (exact inclusion-exclusion for the recognised independent-root noisy-OR chain family); frozen-path suites set it False
EVIDENCE_RECOGNITION_S = 0.1            # recognition allowance (also bounded by the global deadline); charged
EVIDENCE_WORKSPACE_BUDGET = 256 << 20   # ceiling of the operator's incremental retained state; also bounded by the headroom left under USABLE_BYTES
SUPPORT_CLOSURE_DEFAULT = True          # the production default; the frozen-path control suites set it False (they exercise the comparator path)
SUPPORT_CLOSURE_SHARE_S = 0.5           # declared allowance of the OPTIONAL exact support closure, measured from its own start, inside the worker budget (charged either way; refusal -> original model)
SUPPORT_CLOSURE_BYTE_CEILING = 128 << 20  # ceiling of its additional live workspace estimate (rows, maps, decoder, rewritten tables)
RECOVERY_BYTE_BUDGET = 512 << 20          # total bytes of RETAINED recovered query tables (stacked per block); beyond it the remaining interior queries are typed RESOURCE (NOT_PUBLISHED), never a memory kill


class RangeRefused(Exception): pass


def rup(x, bits=200):
    """round a nonnegative Fraction UP onto the 2^-bits grid: keeps every tracked bound an upper bound while bounding its size (the WMB power-sum bounds square per level otherwise)"""
    x = F(x); q = 1 << bits; return F(-((-x * q).numerator // (-x * q).denominator), q) if x > 0 else F(0)


# ---------------------------------------------------------------- compact conservative error bounds (round 10): never an exact power or a long exact product
def pow1pu(k):
    """upper bound of (1 + u)^k - 1 for k >= 0: (1 + u)^k <= e^(k u) <= 1 + k u + (k u)^2 for k u <= 1 (refused beyond); a small Fraction regardless of k"""
    x = F(max(0, int(k))) * UF
    if x > 1: raise RangeRefused('rounding count %d too large for the compact bound' % k)
    return x + x * x


def comb(*rhos):
    """upper bound of prod (1 + rho_i) - 1: with S = sum rho_i <= 1, prod (1 + rho_i) <= e^S <= 1 + S + S^2 (refused beyond); rounded up onto the 2^-200 grid"""
    S = F(0)
    for r in rhos: S += F(r)
    if S < 0: raise RangeRefused('negative error bound')
    if S > 1: raise RangeRefused('accumulated relative error %s too large' % float(S))
    return rup(S + S * S)


def up(x): return nextafter(x, inf)
def dn(x): return nextafter(x, -inf)
def fup(fr): return up(float(fr))


# ---------------------------------------------------------------- scaled binary64 tables: entry in [M (1 - rho), M (1 + rho)] 2^e; rho EXACT; R = dynamic range in bits
class FT:
    __slots__ = ('scope', 'M', 'e', 'rho', 'R', 'interior', 'facs', 'tag')
    def __init__(self, scope, M, e, rho, interior=(), facs=frozenset()):
        self.scope = tuple(scope); self.M = M; self.e = e; self.rho = rup(rho); self.interior = list(interior); self.facs = facs; self.tag = None
        nz = M[M > 0]; self.R = (int(math.ceil(-log2(float(nz.min())))) + 1) if nz.size else 0


def _rescale(P, e):
    m = float(P.max()) if P.size else 0.0
    if m == 0.0: return P, 0
    k = frexp(m)[1] - 1; P = P * ldexp(1.0, -k)
    nz = P[P > 0]
    if nz.size and float(nz.min()) < ldexp(1.0, -RANGE_BITS): raise RangeRefused('table dynamic range exceeds 2^%d' % RANGE_BITS)
    return P, e + k


def ft_from_int(fn, cards):
    flat = np.asarray(fn.arr, dtype=object).reshape(-1).tolist(); nmax = max((int(v) for v in flat), default=0); shape = np.asarray(fn.arr).shape
    if nmax == 0: return FT(fn.scope, np.zeros(shape, dtype=float), 0, F(0), fn.interior, fn.facs)
    k = max(0, nmax.bit_length() - 1000)
    if k:
        for n in flat:
            if n and n.bit_length() - k < MIN_BITS: raise RangeRefused('an exact entry would keep %d < %d significant bits' % (n.bit_length() - k, MIN_BITS))
    M = np.array([float(n >> k) for n in flat], dtype=float).reshape(shape)
    rho = UF + (F(1, 1 << (MIN_BITS - 1)) if k else F(0))
    M, e = _rescale(M, k); return FT(fn.scope, M, e, rho, fn.interior, fn.facs)


def ft_product(fts, cards, *, union=None):
    rb = sum(f.R for f in fts)
    if rb > RANGE_BUDGET: raise RangeRefused('a product of %d tables could underflow (range bits %d > %d)' % (len(fts), rb, RANGE_BUDGET))
    if union is None: union = tuple(sorted(set().union(*(set(f.scope) for f in fts))))
    P = None; e = 0
    for f in fts:
        a = f.M.reshape([cards[v] if v in f.scope else 1 for v in union]); P = a if P is None else P * a; e += f.e
    return union, P, e, comb(*[f.rho for f in fts], pow1pu(len(fts) - 1))


def ft_eliminate(bucket, v, cards, agg='sum', *, union=None):
    union, P, e, rho = ft_product(bucket, cards, union=union); ax = union.index(v); n = cards[v]
    if agg == 'sum': R = P.sum(axis=ax); rho = comb(rho, pow1pu(n - 1))
    elif agg == 'max': R = P.max(axis=ax)
    else: R = P.min(axis=ax)
    scope = tuple(u for u in union if u != v); R = np.asarray(R, dtype=float).reshape([cards[u] for u in scope]) if scope else np.asarray(R, dtype=float).reshape(())
    R, e = _rescale(R, e); return FT(scope, R, e, rho, [u for f in bucket for u in f.interior] + [v], frozenset().union(*(f.facs for f in bucket)))


def recover_query_table_float(block_ft, x, cards, trace_ft, trace_var, step_of, deadline, stats, *, program=None):
    from pgm.planning.retained import compile_replay
    from pgm.planning.computation import PlanRefused
    def poll():
        if tnow() >= deadline: raise Deadline('recover_float')
    if program is None:
        try: program = compile_replay(block_ft, x, cards, trace_ft, trace_var, step_of, poll=poll)
        except PlanRefused as error:
            if error.kind == 'MEMORY': return None
            raise
    values = program.bind(block_ft, x, cards, trace_ft, step_of)
    values += [None] * len(program.steps)
    for op in program.steps:
        poll()
        if op.volume * 8 > FLOAT_BYTE_CAP: return None
        bucket = [values[i] for i in op.inputs]
        values[op.output] = ft_eliminate(bucket, op.variable, cards, union=op.union)
        for i in op.inputs: values[i] = None
        stats['query_work'] += op.volume * len(op.inputs)
    poll()
    union, P, e, rho = ft_product([values[i] for i in program.roots], cards, union=program.union)
    P = np.moveaxis(P, union.index(x), -1); P, e = _rescale(np.ascontiguousarray(P), e)
    return FT(tuple(u for u in union if u != x) + (x,), P, e, rho)


# ---------------------------------------------------------------- mini-bucket proposal in float with a batch sampler
def mb_plan(scopes, cards, cap, deadline=inf):
    """Price and compile the same executable mini-bucket partition."""
    from pgm.planning.elimination import compile_mini_bucket
    from pgm.planning.computation import PlanRefused
    try:
        program = compile_mini_bucket(scopes, cards, cap, deadline=deadline, clock=tnow)
    except PlanRefused as exc:
        if exc.kind == 'DEADLINE': raise Deadline('mb_plan') from exc
        raise RangeRefused(str(exc)) from exc
    return dict(program.memory, program=program, metadata_bytes=program.metadata_bytes)


def _measure_elimination_rate(deadline, *, entries=1 << 20):
    """Paid FT probe at the admitted plan's working-set size, not a bound.

    A fixed cache-resident probe cannot price a larger memory-resident product.
    The caller admits the probe workspace before choosing this entry count.
    """
    if type(entries) is not int or entries < 2048 or entries % 4:
        raise ValueError('invalid elimination probe size')
    samples = []
    for size in (1024, entries):
        if tnow() >= deadline: raise Deadline('mb_cost_probe')
        cards_ = [4, size // 4]
        table = np.ones((4, size // 4), dtype=float)
        f = FT((0, 1), table, 0, F(0))
        t = tnow(); result = ft_eliminate([f, f], 0, cards_)
        elapsed = max(0., tnow() - t)
        # Matches dense_traffic: one product, one reduction, output scans.
        samples.append((4 * size + 11 * (size // 4), elapsed))
        del f, table, result
    slope = max(0., (samples[1][1] - samples[0][1]) / (samples[1][0] - samples[0][0]))
    intercept = max(0., samples[0][1] - slope * samples[0][0])
    return dict(seconds_per_entry=slope, seconds_per_group=intercept,
                observations=samples, probe_entries=entries,
                meaning='paid host forecast; not a bound')


def memory_plan(scopes, cards, mb_cap, base_bytes, deadline=inf, construction_deadline=None):
    from pgm.planning.construction import plan_mini_bucket_resources
    return plan_mini_bucket_resources(scopes,cards,mb_cap,base_bytes,deadline,construction_deadline,
        usable_bytes=USABLE_BYTES,recovery_bytes=RECOVERY_BYTE_BUDGET,batch_bytes=BATCH_BUDGET,
        cap_ladder=CAP_LADDER,compile_program=mb_plan,measure_rate=_measure_elimination_rate,clock=tnow)


class MBFloat:
    def __init__(self, blocks, cards, cap, deadline, *, program=None):
        # Compatibility construction boundary: all choices belong to the shared
        # planner. Production callers supply the tape already priced/admitted.
        if program is None: program = mb_plan([b.scope for b in blocks], cards, cap, deadline)['program']
        program.bind([b.scope for b in blocks], cards, cap)
        self.program = program
        self.cards = cards; self.inputs = [FT(b.scope, b.M, b.e, b.rho) for b in blocks]
        for i, f in enumerate(self.inputs): f.tag = 'blk:%d' % i
        values = list(self.inputs) + [None] * (program.tensor_count - len(self.inputs))
        steps = []; logU_f = 0.0; E_U = 0; n_scalar = 0; order = list(program.order)
        self.max_range_sum = 0; self.group_record = []; self.splits = program.memory['splits']
        self.split_steps = []; self.fwd = []
        self.scalars = [values[i] for i in program.roots if i < len(self.inputs)]
        for step_i, op in enumerate(program.steps):
            if tnow() >= deadline: raise Deadline('mb_float')
            v = op.variable
            groups = [[values[i] for i in group.inputs] for group in op.groups]
            if len(groups) > 1: self.split_steps.append((v, [len(g) for g in groups]))
            self.group_record.append([[f_sig(f) for f in g] for g in groups])
            for gi, (group, members) in enumerate(zip(op.groups, groups)):
                self.max_range_sum = max(self.max_range_sum, sum(f.R for f in members))
                R = ft_eliminate(members, v, cards, group.operation, union=group.union); R.tag = 'msg:%d:%d' % (step_i, gi)
                values[group.output] = R
                if group.operation == 'sum': self.fwd.append((v, members, R))
                if not group.scope: self.scalars.append(R)
            steps.append((v, groups[0]))
        for R in self.scalars:
            if float(R.M) == 0.0: logU_f = -inf
            else: logU_f += log2(float(R.M)); E_U += R.e; n_scalar += 1
        rhoU = comb(*[r.rho for r in self.scalars], pow1pu(len(self.scalars)))                      # ONE bounded-size combination of the scalar-root allowances (F2)
        self.steps = steps; self.order = order; self.rhoU = rhoU; self.logU_f = logU_f; self.E_U = E_U; self.logU = (logU_f + E_U) if logU_f > -inf else -inf; self.n_scalar = n_scalar
        self.max_table = max((f.M.size for _, q1 in steps if q1 for f in q1), default=0); self.max_q1 = max((len(q1) for _, q1 in steps if q1), default=0)
        self.prep = None                                     # sampler log tables are built LAZILY (prepare_sampler), only when the PAC route is taken
        self.step_ranges = [[f.R for f in q1] if q1 else [] for _, q1 in steps]

    def prepare_sampler(self, release_forward=True):
        """build the per-step log2 tables of the summed mini-bucket members for the batch sampler, INTERLEAVED with the release of forward message mantissas: a message that is only a
        max-group member is released at once (never sampled); a summed member's mantissa is released right after its log table is built, so the forward tables and the log tables
        never coexist in full (peak ~ max(forward, logs) + one table)"""
        if self.prep is not None: return
        self.prep = []; cards = self.cards; inputs = {id(f) for f in self.inputs}
        if release_forward:
            summed = {id(f) for _, q1 in self.steps if q1 for f in q1}
            for v, bucket, R in self.fwd:
                for f in bucket:
                    if id(f) not in inputs and id(f) not in summed and f.scope: f.M = None          # max-group members: not needed by any later computation
        for v, q1 in self.steps:
            if q1 is None: self.prep.append((v, None)); continue
            tabs = []
            for f in q1:
                with np.errstate(divide='ignore'): LM = np.where(f.M > 0, np.log2(np.maximum(f.M, 1e-300)), -inf).reshape(-1)
                strides = {}; s_ = 1
                for u in reversed(f.scope): strides[u] = s_; s_ *= cards[u]
                tabs.append((LM, strides, f.scope))
                if release_forward and id(f) not in inputs and f.scope: f.M = None                   # released right after its log table exists
            self.prep.append((v, tabs))
        if release_forward: self.fwd = []

    def logq_given(self, S, pos):
        """implemented log2 q(S) for given assignments S (B, n_sep): the SAME float operations as sample_batch, deterministic; also returns the analysed q as exact Fractions"""
        B = S.shape[0]; logq = np.zeros(B); q_an = [F(1)] * B; cards = self.cards
        for v, tabs in reversed(self.prep):
            n = cards[v]; pv = pos[v]
            if tabs is None: logq -= log2(n); q_an = [q / n for q in q_an]; continue
            L = np.zeros((B, n))
            for LM, strides, scope in tabs:
                base = np.zeros(B, dtype=np.int64)
                for u in scope:
                    if u != v: base += S[:, pos[u]] * strides[u]
                L += LM[base[:, None] + np.arange(n)[None, :] * strides[v]]
            Lmax = L.max(axis=1); dead = ~np.isfinite(Lmax)
            p = np.exp2(L - np.where(dead, 0.0, Lmax)[:, None]); p[p < ldexp(1.0, PROB_TRUNC_LOG2)] = 0.0; p[dead] = 1.0 / n
            tot = p.sum(axis=1); a = S[:, pv]; pa = p[np.arange(B), a]
            logq += np.log2(np.where(pa > 0, pa, 1.0)) - np.log2(tot); logq[pa == 0] = -inf
            for i in range(B): q_an[i] = q_an[i] * (F(float(pa[i])) / sum(F(float(x)) for x in p[i].tolist()))
        return logq, q_an


    def bind_sampler(self, pos, deadline=inf):
        from .sampler_native import SamplerTape
        try:
            self.sampler_tape = SamplerTape(self.prep, self.cards, pos, deadline, clock=tnow, program=self.program)
        except TimeoutError as exc: raise Deadline(str(exc)) from exc
        return self.sampler_tape

    def sample_batch(self, rng, B, pos, deadline=inf):
        tape = getattr(self, 'sampler_tape', None)
        if tape is None: tape = self.bind_sampler(pos, deadline)
        try: return tape.sample(rng, B, pos, deadline)
        except TimeoutError as exc: raise Deadline(str(exc)) from exc
        except ArithmeticError as exc: raise RangeRefused(str(exc)) from exc


# ---------------------------------------------------------------- WEIGHTED mini-bucket proposal (Liu / Fisher / Ihler 2015; Lou / Dechter / Ihler 2019), round 8
W_MIN = F(1, 20)                    # admitted weight domain: every weight is an EXACT Fraction >= 1/20 (so 1 / w <= 20); weights of a bucket sum to 1 EXACTLY; buckets with more than 20 groups are REJECTED (typed) -> max proposal
WMB_GRID = [(F(1, 2), F(1, 2)), (F(3, 10), F(7, 10)), (F(7, 10), F(3, 10)), (F(3, 20), F(17, 20)), (F(17, 20), F(3, 20))]      # the FIXED weight policy for 2-group buckets; m groups -> equal weights 1/m


def rel_from_log(d):
    """2^d - 1 <= 1.45 d (1 + d) for 0 <= d <= 1/4 (domain CHECKED, never assumed)"""
    d = F(d)
    if d < 0 or d > F(1, 4): raise RangeRefused('log-error %s outside the proved conversion domain [0, 1/4]' % float(d))
    return F(145, 100) * d * (1 + d)


def log_from_rel(r):
    """log2(1 + r) <= 1.45 r for 0 <= r <= 1 (domain CHECKED)"""
    r = F(r)
    if r < 0 or r > 1: raise RangeRefused('relative error %s outside the proved conversion domain [0, 1]' % float(r))
    return F(145, 100) * r


def _powsum_log(L, w):
    """row-wise: log2 ( sum_x 2^(L_x / w) )^w = Lmax + w log2 sum_x 2^((L_x - Lmax) / w) for L (..., n) with -inf allowed; returns (log2 M, log2 p over x) where log2 p_x = (L_x - Lmax)/w - log2 sum"""
    Lmax = L.max(axis=-1, keepdims=True); dead = ~np.isfinite(Lmax)
    Lm = np.where(dead, 0.0, Lmax); A = (L - Lm) / w; P = np.exp2(np.where(np.isfinite(A), A, -inf)); S = P.sum(axis=-1, keepdims=True)
    logS = np.log2(np.where(S > 0, S, 1.0)); logM = Lm + w * logS; logM = np.where(dead, -inf, logM)
    logp = np.where(np.isfinite(A), A - logS, -inf); return logM[..., 0], logp, dead[..., 0]


class WMBFloat:
    """weighted mini-bucket elimination over the separator model: per bucket, mini-buckets r with weights w_r (sum 1); messages M_r = (sum_x F_r^(1/w_r))^(w_r) stored as FT (mantissa, exponent,
    exact rho bound from the log-domain error analysis); proposal q_i(x | later) = sum_r w_r p_r(x | y_r) with p_r = F_r^(1/w_r) / sum_a F_a^(1/w_r) (the FULL mixture row is normalized and sampled by one CDF).
    Bound: Hoelder gives sum_x prod_r F_r <= prod_r M_r; weighted AM-GM gives prod_r F_r / M_r = prod_r p_r^(w_r) <= q_i; telescoping over steps: z / q <= U = product of the scalar messages.
    The partition (groups) and the elimination order are TAKEN FROM a reference MBFloat (held fixed for the matched comparison)."""
    def __init__(self, ref, blocks, cards, deadline, opt_s=3.0):
        self.cards = cards; self.ref = ref; t0 = tnow(); self.groups_per_step = []; self.weights = []; self.steps = []; self.scalars = []; self.rho_steps = []; self.max_q = 0
        # replay the reference partition: rebuild buckets from the reference's recorded group structure (same order, same member assignment by scope signature)
        ins = [FT(b.scope, b.M, b.e, b.rho) for b in blocks]
        for i, f in enumerate(ins): f.tag = 'blk:%d' % i                                   # the same tags as the reference pass, so the recorded partition replays exactly
        self.program = ref.program.bind([b.scope for b in blocks], cards, ref.program.cap)
        values = list(ins) + [None] * (self.program.tensor_count - len(ins)); self.inputs = ins
        self.order = list(self.program.order)
        self.scalars = [values[i] for i in self.program.roots if i < len(ins)]
        for step_i, op in enumerate(self.program.steps):
            if tnow() >= deadline: raise Deadline('wmb')
            v = op.variable
            groups = [[values[i] for i in group.inputs] for group in op.groups]
            m = len(groups)
            if m > 1 and F(1, m) < W_MIN: raise RangeRefused('wmb: %d groups in one bucket exceed the admitted weight domain (w >= %s)' % (m, W_MIN))
            w = [F(1, m)] * m
            glog = []; gE = []; grho = []; gunion = []
            for group, g in zip(op.groups, groups):
                union, P, e, rho = ft_product_log(g, cards, union=group.union); glog.append(P); gE.append(e); grho.append(rho); gunion.append(union)
            if m > 1 and tnow() - t0 < opt_s:                       # FIXED policy: equal weights, and for two groups the best of the grid by the bucket's total raw log2 bound
                best = None
                for wc in ([tuple(w)] + (WMB_GRID if m == 2 else [])):
                    assert sum(wc) == 1 and all(x >= W_MIN for x in wc)
                    tot = 0.0
                    for r in range(m):
                        ax = gunion[r].index(v); Lr = np.moveaxis(glog[r], ax, -1); logM, _, dead = _powsum_log(Lr, float(wc[r])); tot += float(np.where(np.isfinite(logM), logM, 0.0).sum())
                    if best is None or tot < best[0]: best = (tot, wc)
                w = list(best[1])
            self.weights.append(w); self.groups_per_step.append(groups)
            # messages
            step_tabs = []
            for r, g in enumerate(groups):
                wf = float(w[r]); ax = gunion[r].index(v); Lr = np.moveaxis(glog[r], ax, -1); logM, _, dead = _powsum_log(Lr, wf); nsc = tuple(u for u in gunion[r] if u != v)
                # NOTE section 11. The weighted power sum is positively homogeneous: the inputs' multiplicative envelope (1 +- grho) passes through EXACTLY (no conversion). The FLOAT
                # operations add an absolute log2 error d_M: member log2 lookups u(R + 1) each, the row log-sum u(q + 1)(SR + q), the subtraction of Lmax u(SR + 2), the division by the
                # float weight u (mag + 1) with mag = SR / w + log2 n + 2 (w itself rounded: + u mag), exp2 (4u rel) and the row sum ((n - 1) u rel) converted to log, the log2 of the sum
                # u (log2 n + 2), the multiplication by w (u (mag + 1)) and the final addition of Lmax (u (SR + mag + 2)). rho_float = rel_from_log(d_M) (domain checked).
                n = cards[v]; Rsum = sum(f.R for f in g); q = len(g); mag = F(Rsum) / w[r] + int(n).bit_length() + 2
                d_M = sum(UF * (f.R + 1) for f in g) + UF * (q + 1) * (Rsum + q) + UF * (Rsum + 2) + 2 * UF * (mag + 1) + log_from_rel(4 * UF + (n - 1) * UF) * w[r] + UF * (int(n).bit_length() + 2) * w[r] + UF * (mag + 1) + UF * (Rsum + mag + 2)
                rho_float = rup(rel_from_log(d_M)); self.rho_steps.append(rho_float)
                rhoM = comb(grho[r], rho_float)                                                  # envelope relative to the exact power sum of EXACT inputs: pass-through times the float error
                Mfl = np.where(np.isfinite(logM), np.exp2(logM - np.floor(np.where(np.isfinite(logM), logM, 0.0))), 0.0); Efl = np.where(np.isfinite(logM), np.floor(np.where(np.isfinite(logM), logM, 0.0)), 0.0)
                if np.isfinite(logM).any():
                    Emax = int(Efl[np.isfinite(logM)].max()); sh = np.where(np.isfinite(logM), Efl - Emax, 0.0)
                    if sh.min() < -900: raise RangeRefused('wmb: message dynamic range exceeds 2^900')
                    Mtab = Mfl * np.exp2(sh); etot = Emax + gE[r]
                else: Mtab = np.zeros_like(Mfl); etot = 0
                R = FT(nsc, np.ascontiguousarray(Mtab.reshape([cards[u] for u in nsc])) if nsc else np.asarray(Mtab).reshape(()), etot, rhoM); R.tag = 'msg:%d:%d' % (step_i, r)
                values[op.groups[r].output] = R
                if not nsc: self.scalars.append(R)
                step_tabs.append((g, gunion[r], ax, w[r]))
            self.steps.append((v, step_tabs)); self.max_q = max(self.max_q, m)
        self.opt_s = tnow() - t0
        self.logU_f = sum(log2(float(r.M)) for r in self.scalars if float(r.M) > 0) if all(float(r.M) > 0 for r in self.scalars) else -inf; self.E_U = sum(r.e for r in self.scalars); self.n_scalar = len(self.scalars)
        self.logU = (self.logU_f + self.E_U) if self.logU_f > -inf else -inf; self.rhoU = comb(*[r.rho for r in self.scalars], pow1pu(len(self.scalars)))   # pass-through envelope of U vs the exact weighted bound
        self.splits = sum(len(g) - 1 for g in self.groups_per_step); self.max_range_sum = ref.max_range_sum; self.max_table = ref.max_table; self.max_q1 = ref.max_q1
        # precompute per-step log tables of the group members for the sampler
        self.prep = []
        for v, tabs in self.steps:
            if tabs is None: self.prep.append((v, None)); continue
            comps = []
            for g, union, ax, wr in tabs:
                wr = float(wr); mem = []
                for f in g:
                    with np.errstate(divide='ignore'): LM = np.where(f.M > 0, np.log2(np.maximum(f.M, 1e-300)), -inf).reshape(-1)
                    strides = {}; s_ = 1
                    for u in reversed(f.scope): strides[u] = s_; s_ *= cards[u]
                    mem.append((LM, strides, f.scope))
                comps.append((mem, wr))
            self.prep.append((v, comps))
        self.step_ranges = [[f.R for g, _, _, _ in tabs for f in g] if tabs else [] for _, tabs in self.steps]

    def sample_batch(self, rng, B, pos, deadline=inf):
        n_sep = len(pos); S = np.zeros((B, n_sep), dtype=np.int64); logq = np.zeros(B); zero_row = np.zeros(B, dtype=bool); cards = self.cards
        for v, comps in reversed(self.prep):
            n = cards[v]; pv = pos[v]
            if comps is None: S[:, pv] = rng.integers(0, n, size=B); logq -= log2(n); continue
            qrow = np.zeros((B, n)); dead_any = np.zeros(B, dtype=bool)
            for mem, wr in comps:
                L = np.zeros((B, n))
                for LM, strides, scope in mem:
                    base = np.zeros(B, dtype=np.int64)
                    for u in scope:
                        if u != v: base += S[:, pos[u]] * strides[u]
                    L += LM[base[:, None] + np.arange(n)[None, :] * strides[v]]
                _, logp, dead = _powsum_log(L, wr); p = np.where(np.isfinite(logp), np.exp2(np.where(np.isfinite(logp), logp, -2000.0)), 0.0); qrow += wr * p; dead_any |= dead
            qrow[qrow < ldexp(1.0, PROB_TRUNC_LOG2)] = 0.0; qrow[dead_any] = 1.0 / n
            tot = qrow.sum(axis=1); c = np.cumsum(qrow, axis=1); r = rng.random(B) * tot; a = np.minimum((c <= r[:, None]).sum(axis=1), n - 1)
            pa = qrow[np.arange(B), a]; bad = pa == 0.0
            if bad.any(): a[bad] = qrow[bad].argmax(axis=1); pa = qrow[np.arange(B), a]
            S[:, pv] = a; logq += np.log2(pa) - np.log2(tot); zero_row |= dead_any
        return S, logq, zero_row


def f_sig(f): return (f.scope, getattr(f, 'tag', None))


def ft_product_log(fts, cards, *, union=None):
    """log2 of the product of FTs over the union scope (no underflow possible): returns (union, log2 P (with -inf at zeros), exponent sum, rho of the product of mantissas)"""
    if union is None: union = tuple(sorted(set().union(*(set(f.scope) for f in fts))))
    L = None; e = 0
    for f in fts:
        with np.errstate(divide='ignore'): lm = np.where(f.M > 0, np.log2(np.maximum(f.M, 1e-300)), -inf).reshape([cards[v] if v in f.scope else 1 for v in union])
        L = lm if L is None else L + lm; e += f.e
    return union, np.broadcast_to(L, [cards[v] for v in union]).copy(), e, comb(*[f.rho for f in fts], pow1pu(len(fts) - 1))


def _recovery_construction_allowance(remaining):
    # The same established scheduling allowance as publication_reserve. Keep
    # this pure formula here: algorithm modules do not depend on the runtime.
    # It is a cooperative optional-work limit, not a bound on elapsed latency.
    return min(0.15, max(0.0, remaining) / 10)


def _recovery_program(source_factors, cards, order, target_variables, retained_scope,
                      deadline, byte_cap, *, scope_key=None, construction_deadline=None):
    """Admitted mandatory symbolic work; a refusal prevents this execution.

    The caller owns the returned metadata charge. Numerical factors, operation
    order, root mass and the existing arithmetic envelopes are not changed.
    A caller already owning a bounded construction phase may supply its
    absolute construction_deadline. Omission retains the historical local
    remaining/10 allowance; an explicit cutoff never extends deadline.
    """
    started = tnow()
    if started >= deadline: raise Deadline('shared_computation_plan')
    if construction_deadline is None:
        construction_deadline = started + _recovery_construction_allowance(deadline - started)
    elif (isinstance(construction_deadline, bool)
          or not isinstance(construction_deadline, (int, float))
          or not math.isfinite(construction_deadline)
          or construction_deadline > deadline):
        raise ValueError('explicit recovery construction cutoff must fit the owned deadline')
    from pgm.planning.computation import compile_bucket_program, PlanRefused

    def construction_guard():
        now = tnow()
        # Hard expiry always wins, including when both cutoffs are crossed by
        # one operation. Only the explicitly local allowance permits fallback.
        if now >= deadline: raise Deadline('shared_computation_plan')
        if now >= construction_deadline:
            raise PlanRefused('CONSTRUCTION_ALLOWANCE', 'optional bucket-program construction allowance exhausted')

    try:
        construction_guard()
        cap = (1 << 20) if byte_cap is None else byte_cap
        if type(cap) is not int or cap < 0:
            raise PlanRefused('INVALID_PLAN', 'invalid recovery-program cap')
        # This first pointer list is admitted before it exists; the compiler's
        # conservative metadata charge includes it and subsequent indexes.
        if 128 + 8 * (len(source_factors) + len(order)) > cap:
            raise PlanRefused('MEMORY', 'source scope index exceeds construction cap')
        source_scopes = [f.scope if scope_key is None else f[scope_key] for f in source_factors]
        local_targets = None if target_variables is None else tuple(v for v in order if v in target_variables)
        program = compile_bucket_program(source_scopes, cards, order,
                    local_targets, retained_scope=retained_scope, deadline=deadline,
                    byte_cap=cap, guard=construction_guard)
    except PlanRefused as exc:
        if exc.kind == 'DEADLINE' or tnow() >= deadline:
            raise Deadline('shared_computation_plan')
        return None, dict(status='FALLBACK', kind=exc.kind, reason=exc.reason,
                          metadata_bytes=0, construction_count=1,
                          global_forward_retained=True)
    return program, dict(program.compact_record(), status='READY', construction_count=1)


def _execution_counts(program, rows=1):
    return dict(calls=1, rows=rows, forward_steps=0, reverse_steps=0,
                root_seeds=0, child_adjoints=0, numerators=0,
                symbolic_rebuilds=int(program is None), completed=False)


def _computation_record_bytes(record):
    """Owned Python-object estimate for one bounded compact diagnostic record.

    Count shared objects once within the record; aliases between records are
    conservatively charged again. The list-slot/container allowance is fixed.
    This is not an RSS measurement or a charge for the discarded bucket tape.
    """
    pending = [record]; seen = set(); size = 128
    while pending:
        value = pending.pop()
        if id(value) in seen: continue
        seen.add(id(value)); size += sys.getsizeof(value)
        if isinstance(value, dict): pending.extend(value.keys()); pending.extend(value.values())
        elif isinstance(value, (list, tuple, set, frozenset)): pending.extend(value)
    return size


def _record_computation_plan(mechanism, record, *, byte_cap=None):
    # Bound publication work independently of the number of recovery blocks.
    mechanism['computation_plan_count'] = mechanism.get('computation_plan_count', 0) + 1
    records = mechanism.setdefault('computation_plans', [])
    if len(records) < 16:
        charge = _computation_record_bytes(record) if byte_cap is not None else 0
        if byte_cap is None or charge <= byte_cap:
            records.append(record)
            return charge
    mechanism['computation_plans_omitted'] = mechanism.get('computation_plans_omitted', 0) + 1
    return 0


# ---------------------------------------------------------------- SHARED all-query recovery (round 11): per block, one batched forward / backward pass with the sampled boundary clamped
class SharedBlock:
    """block b: original (evidence-restricted) factors as FTs over (boundary vars in b.scope) U (interior vars); interior elimination order = the block's recorded order.
    responses(S_batch, deadline) -> (f (B, K_b) conditional responses P(x = a | boundary = s_b) for every interior query column, root mantissa / exponent (B,)).
    NUMERICAL DISCIPLINE (round 12, the same lemma as the FT kernel): every live array carries per-sample RANGE BITS R (its smallest nonzero entry is >= 2^-R of its row maximum,
    rows rescaled to a maximum in [1, 2)); before EVERY product the per-sample sum of the operands' R must be <= RANGE_BUDGET (so no positive product can round to zero),
    else the batch is refused (RangeRefused); row maxima are checked finite after every rescale; the final ratio is formed with an exact power-of-two ldexp and a response
    above 1 + tolerance is a certificate defect. A data-independent PREFLIGHT at construction refuses a block whose restricted original factors alone exceed the budget.
    MEMORY: the forward product P is NOT stored (it is rebuilt from the prefix products in the backward pass); derivatives are computed only for messages (never for original
    factors) and dropped once consumed; `bytes_per_sample` is a trace-simulated bound on the simultaneously live arrays + per-step workspace, used by the chunking policy."""
    def __init__(self, blk, fac_fts, interior_order, cards, pos, target_variables=None, *,
                 deadline=inf, plan_byte_cap=None, program_deadline=None, layout=None):
        if tnow() >= deadline: raise Deadline('shared_plan_entry')
        self.cards = cards; self.pos = pos; self.bvars = tuple(blk.scope); self.order = [v for v in interior_order]; self.facs = []
        bset = set(self.bvars)
        for f in fac_fts:
            if tnow() >= deadline: raise Deadline('shared_plan_factors')
            bv = tuple(u for u in f.scope if u in bset); iv = tuple(u for u in f.scope if u not in bset)
            M = f.M.reshape([cards[u] for u in f.scope]); perm = [f.scope.index(u) for u in bv] + [f.scope.index(u) for u in iv]
            M2 = np.ascontiguousarray(np.transpose(M, perm)).reshape(prod(cards[u] for u in bv) if bv else 1, prod(cards[u] for u in iv) if iv else 1)
            self.facs.append(dict(bv=bv, iv=iv, M2=M2, e=f.e, rho=f.rho, R=f.R))
        if layout is None:
            layout, record = self.plan(blk, fac_fts, interior_order, cards, target_variables,
                deadline=deadline, plan_byte_cap=plan_byte_cap, program_deadline=program_deadline)
        else:
            record = dict(layout.program.compact_record(), status='READY', construction_count=1)
        try:
            layout.bind([f['iv'] for f in self.facs], [f['R'] for f in self.facs], cards, self.order, target_variables)
        except Exception:
            self.facs.clear()
            raise
        self.layout = layout; self.arithmetic = layout.arithmetic
        self.cols = list(layout.columns)
        self.target_variables = None if target_variables is None else frozenset(target_variables)
        self.program, self.computation_plan = layout.program, record
        layout = self.layout
        nmul, nsum = layout.nmul, layout.nsum
        self.rho_f = comb(*[f['rho'] for f in self.facs], pow1pu(nmul + nsum + 4))
        self.rho_f = comb(self.rho_f, self.rho_f, F(1, 1 << 1000))        # numerator and denominator each carry the bound; + the absolute 2^-1021 of a subnormal / underflowed final ratio
        if self.arithmetic.wider: self.rho_f = comb(self.rho_f, UF)  # final binary64 response rounding
        self.tol = 2.0 * fup(self.rho_f) + 2.0 ** -40                    # a response above 1 + tol is a defect (the true conditional probability is <= 1)
        self.max_union = layout.max_union
        self.bytes_per_sample = layout.bytes_per_sample
        self.fixed_workspace_bytes = layout.fixed_workspace_bytes
        # Retained tape and workspace have separate, explicit ownership.
        self.program_metadata_bytes = self.program.metadata_bytes
        self.execution_counts = {key: 0 for key in _execution_counts(self.program) if key != 'completed'}
        self.last_execution_counts = None
        self.computation_plan['arithmetic'] = dict(format=np.dtype(self.arithmetic.dtype).name, range_bits=self.arithmetic.range_bits, itemsize=self.arithmetic.itemsize)
        self.computation_plan['execution_counts'] = self.execution_counts
        self.computation_plan['execution_counts_scope'] = 'completed_calls_only'
        self.computation_plan['last_execution_counts'] = None
    @staticmethod
    def plan(blk, fac_fts, interior_order, cards, target_variables=None, *,
             deadline=inf, plan_byte_cap=None, program_deadline=None):
        from pgm.planning.recovery_resources import shared_layout
        from pgm.planning.computation import PlanRefused
        cap=(1<<20) if plan_byte_cap is None else plan_byte_cap
        if type(cap) is not int or cap<0:
            raise ValueError('invalid shared recovery layout cap')
        charge=128+8*(len(fac_fts)+len(interior_order))
        for f in fac_fts:
            if tnow() >= deadline: raise Deadline('shared_computation_plan')
            charge+=256+8*len(f.scope)
            if charge>cap:
                error=RangeRefused('shared source scopes exceed admitted metadata: MEMORY')
                error.plan_record=dict(status='FALLBACK',kind='MEMORY',metadata_bytes=0,
                    reason='shared source scopes exceed admitted metadata',construction_count=1,
                    global_forward_retained=True)
                raise error
        bset = set(blk.scope)
        scopes = [dict(iv=tuple(u for u in f.scope if u not in bset)) for f in fac_fts]
        program, record = _recovery_program(scopes, cards, interior_order, target_variables, (),
            deadline, plan_byte_cap, scope_key='iv', construction_deadline=program_deadline)
        if program is None:
            error = RangeRefused('shared compiler did not return a bound tape: ' + record['kind'])
            error.plan_record = {k:record.get(k) for k in ('status','kind','reason','metadata_bytes','construction_count','global_forward_retained')}
            raise error
        def poll():
            if tnow() >= deadline: raise Deadline('shared_resource_plan')
        try:
            layout = shared_layout(program, [f.R for f in fac_fts], cards, poll=poll)
        except PlanRefused as error:
            if error.kind != 'ARITHMETIC': raise
            raise RangeRefused(str(error)) from error
        return layout, record

    def _restricted(self, f, Sb):
        if f['bv']: idx = np.zeros(Sb.shape[0], dtype=np.int64)
        else:
            dims = tuple(self.cards[u] for u in f['iv'])
            return np.broadcast_to(f['M2'][0].reshape(dims), (Sb.shape[0],) + dims) if f['iv'] else np.broadcast_to(f['M2'][0, 0], (Sb.shape[0],))
        s_ = 1
        for u in reversed(f['bv']): idx += Sb[:, self.pos[u]] * s_; s_ *= self.cards[u]
        R = f['M2'][idx]; return R.reshape((Sb.shape[0],) + tuple(self.cards[u] for u in f['iv'])) if f['iv'] else R.reshape(Sb.shape[0])
    @staticmethod
    def _rescale(A, E):
        """per-sample power-of-two rescaling: A (B, ...) -> mantissas with row max in [1, 2) (zero rows stay zero), E (B,) += exponents (exact); returns the per-sample range bits R
        (smallest nonzero entry >= 2^-R of the row max; 0 for a zero row); refuses non-finite rows"""
        flat = A.reshape(A.shape[0], -1); m = flat.max(axis=1)
        if not np.all(np.isfinite(m)): raise RangeRefused('shared block: a non-finite value appeared in a batched table')
        nz = m > 0; k = np.zeros(A.shape[0], dtype=np.int64); k[nz] = np.frexp(m[nz])[1] - 1; out = np.ldexp(flat, -k[:, None])
        mn = np.where(out > 0, out, inf).min(axis=1); R = np.zeros(A.shape[0], dtype=np.int64); fin = np.isfinite(mn); R[fin] = np.ceil(-np.log2(mn[fin])).astype(np.int64) + 1
        return out.reshape(A.shape), E + k, R
    def _check_range(self, Rs, where):
        tot = Rs[0].copy()
        for r in Rs[1:]: tot = tot + r
        if tot.size and int(tot.max()) > self.arithmetic.range_bits: raise RangeRefused('shared block %s: a product of %d batched tables could underflow (range bits %d > %d on %d of %d samples)' % (where, len(Rs), int(tot.max()), self.arithmetic.range_bits, int((tot > self.arithmetic.range_bits).sum()), tot.size))
    def responses(self, Sb, deadline=inf):
        if tnow() >= deadline: raise Deadline('shared_entry')
        B = Sb.shape[0]; cards = self.cards; live = []
        program = self.program
        counts = _execution_counts(program, B)
        self.last_execution_counts = counts
        self.computation_plan['last_execution_counts'] = counts
        needed_msg_ids = set()
        for f in self.facs:
            if tnow() >= deadline: raise Deadline('shared_gather')
            A = np.array(self._restricted(f, Sb), dtype=self.arithmetic.dtype); E = np.full(B, float(f['e'])); A, E, R = self._rescale(A, E); live.append([f['iv'], A, E, R])
        steps = []
        values = list(live) + [None] * len(program.steps)
        for op in program.steps:
            if tnow() >= deadline: raise Deadline('shared_forward')
            v = op.var; bucket = [values[i] for i in op.input_ids]; union = op.union
            counts['forward_steps'] += 1
            self._check_range([t[3] for t in bucket], 'forward')
            P = None; E = np.zeros(B)
            for sc, A, Ea, _ in bucket:
                P = (A.reshape((B,) + tuple(cards[u] if u in sc else 1 for u in union)) if P is None else P * A.reshape((B,) + tuple(cards[u] if u in sc else 1 for u in union))); E = E + Ea
            P = np.broadcast_to(P, (B,) + tuple(cards[u] for u in union)); ax = 1 + union.index(v); Msg = P.sum(axis=ax); del P
            Msg, Em, Rm = self._rescale(Msg, E); nsc = tuple(u for u in union if u != v); ent = [nsc, Msg, Em, Rm]
            steps.append((v, bucket, union, E, ent))
            values[op.output_id] = ent
            if op.output_id in program.needed_message_ids: needed_msg_ids.add(id(Msg))
        live = [values[i] for i in program.roots]
        del values
        # root (per sample): product of the remaining scalars (range-checked)
        if live: self._check_range([t[3] for t in live], 'root')
        root = np.ones(B); Esum = np.zeros(B)
        for sc, A, Ea, _ in live: root = root * A.reshape(B); Esum = Esum + Ea
        root, Er, Rr = self._rescale(root.reshape(B, 1), Esum.copy()); root = root.reshape(B)
        # backward: D for every remaining scalar, from the root (derivative 1 per sample times the OTHER remaining scalars: zero-safe prefix / suffix)
        D = {}; k = len(live)
        if k:
            pre = [None] * k; suf = [None] * k; acc = None
            for i in range(k): pre[i] = acc; acc = live[i][1].reshape(B) if acc is None else acc * live[i][1].reshape(B)
            acc = None
            for i in range(k - 1, -1, -1): suf[i] = acc; acc = live[i][1].reshape(B) if acc is None else acc * live[i][1].reshape(B)
            for i in range(k):
                if id(live[i][1]) not in needed_msg_ids: continue                                        # derivatives are needed only for MESSAGES (seeds of earlier steps), never for original factors
                counts['root_seeds'] += 1
                d = np.ones(B)
                if pre[i] is not None: d = d * pre[i]
                if suf[i] is not None: d = d * suf[i]
                d, Ed, Rd = self._rescale(d.reshape(B, 1), Esum - live[i][2]); D[id(live[i][1])] = (d.reshape(B), Ed, Rd)       # exponent of prod_{j != i} m_j
            del pre, suf
        f = np.zeros((B, len(self.cols))); ci = {c: j for j, c in enumerate(self.cols)}; rootpos = root > 0; rsafe = np.where(rootpos, root, 1.0)
        while steps:
            if tnow() >= deadline: raise Deadline('shared_backward')
            step_index = len(steps) - 1
            v, bucket, union, E, ent = steps.pop(); Msg = ent[1]
            if step_index not in program.needed_steps:
                continue
            counts['reverse_steps'] += 1
            DR, Ed, Rd = D.pop(id(Msg), (None, None, None))
            if DR is None:
                raise RangeRefused('shared backward: demanded message without a consumer derivative (internal)')
            self._check_range([t[3] for t in bucket] + [Rd], 'backward')
            nsc = tuple(u for u in union if u != v)
            DRb = DR.reshape((B,) + tuple(1 for _ in union)) if DR.ndim == 1 else DR.reshape((B,) + tuple(cards[u] if u in nsc else 1 for u in union))
            k = len(bucket); As = [t[1].reshape((B,) + tuple(cards[u] if u in t[0] else 1 for u in union)) for t in bucket]
            pre = [None] * k; suf = [None] * k; acc = None
            for i in range(k): pre[i] = acc; acc = As[i] if acc is None else acc * As[i]
            P = acc; acc = None                                                                   # P = the full bucket product (rebuilt, not stored)
            for i in range(k - 1, -1, -1): suf[i] = acc; acc = As[i] if acc is None else acc * As[i]
            if self.target_variables is None or v in self.target_variables:
                counts['numerators'] += 1
                full = np.broadcast_to(P * DRb, (B,) + tuple(cards[u] for u in union)); del P
                axes = tuple(1 + i for i, u in enumerate(union) if u != v); Nv = full.sum(axis=axes) if axes else full; Nv = Nv.reshape(B, cards[v]); del full
                ex = E + Ed - Er                                                                       # exact integer exponents (E, Ed, Er hold integers far below 2^53)
                if not np.all(np.abs(ex) < 2.0 ** 30): raise RangeRefused('shared block: exponent difference outside the admitted domain')
                ex = ex.astype(np.int64)
                assert int(ex.max(initial=-1)) <= self.arithmetic.range_bits + 23, 'shared conditional response exponent %d exceeds the selected format envelope (certificate defect)' % int(ex.max())
                val = np.ldexp(Nv / rsafe[:, None], ex[:, None]); val = np.where(rootpos[:, None], val, 0.0)   # Final binary64 underflow has absolute error <= 2^-1021, inside rho_f; exponent scaling stays in the selected format.
                assert np.all(np.isfinite(val)) and float(val.max(initial=0.0)) <= 1.0 + self.tol, 'shared conditional response exceeds 1 beyond its error bound (certificate defect): max %r' % float(val.max())
                for a in range(cards[v]): f[:, ci[(v, a)]] = np.clip(val[:, a], 0.0, 1.0)
            else: del P
            for i, (sc, A, Ea, Ra) in enumerate(bucket):
                if id(A) not in needed_msg_ids or not sc: continue                                       # only messages need a derivative
                counts['child_adjoints'] += 1
                Pm = DRb
                if pre[i] is not None: Pm = Pm * pre[i]
                if suf[i] is not None: Pm = Pm * suf[i]
                Pm = np.broadcast_to(Pm, (B,) + tuple(cards[u] for u in union)); axes = tuple(1 + i_ for i_, u in enumerate(union) if u not in sc)
                Dm = Pm.sum(axis=axes) if axes else np.array(Pm); Dm = Dm.reshape((B,) + tuple(cards[u] for u in sc)); Dm, Edm, Rdm = self._rescale(Dm, (E - Ea) + Ed); D[id(A)] = (Dm, Edm, Rdm)
            del pre, suf, As, DRb
        counts['completed'] = True
        for key in self.execution_counts:
            self.execution_counts[key] += counts[key]
        return f, root, Er

def cache_entry_bytes(key, row, n_before):
    """conservative charge for ONE retained cache entry: the owning ndarray object + payload, the key tuple and its int objects (sys.getsizeof, so platform-aware), plus the dictionary's
    share: CPython dicts grow by doubling into a new table while the old one is still alive, so each entry is charged 2 x (3 x 8 bytes of index + entry) x 2 (new + old table at the
    growth transient) = 96 bytes, and the first entry of a map carries the empty dict (sys.getsizeof({}))"""
    return sys.getsizeof(row) + row.nbytes + sys.getsizeof(key) + sum(sys.getsizeof(k) for k in key) + 96 + (sys.getsizeof({}) if n_before == 0 else 0)


def evaluate_shared(sb, Sb, act, chunk, deadline, cache):
    """responses of shared block `sb` for the ACTIVE rows `act` of the sampled batch Sb: each DISTINCT boundary assignment is evaluated once (microbatches of `chunk`) and scattered back;
    with `cache` = dict(entries={block: {boundary tuple: response row}}, bytes=int, budget=int) a boundary already evaluated in an EARLIER batch is reused (round 16): the response is
    the same deterministic function value f_b(s) with the same block-constant envelope rho_f, so reuse changes no certificate quantity; a refusal / deadline raised by the computation
    propagates before anything is stored (failures are never cached); insertion stops when the budget is reached (no eviction). Returns (fb (B, K_b) zero on inactive rows, stats)."""
    if tnow() >= deadline: raise Deadline('shared_entry')                                   # polled at entry: an all-hit call obeys the deadline like a miss (round 17)
    B = Sb.shape[0]; Kb = len(sb.cols); fb = np.zeros((B, Kb)); st = dict(active=int(act.size), unique=0, hits=0, misses=0, chunks=0)
    if not act.size: return fb, st
    bcols = [sb.pos[u] for u in sb.bvars]; uniq, inv = np.unique(Sb[act][:, bcols], axis=0, return_inverse=True); st['unique'] = int(uniq.shape[0]); fu = np.zeros((uniq.shape[0], Kb))
    ent = cache['entries'].setdefault(id(sb), {}) if cache is not None else None; todo = []
    for r in range(uniq.shape[0]):
        key = tuple(uniq[r].tolist()) if ent is not None else None
        if ent is not None and key in ent: fu[r] = ent[key]; st['hits'] += 1
        else: todo.append(r)
    st['misses'] = len(todo)
    if todo:
        if tnow() >= deadline: raise Deadline('shared_cache_miss')
        Su = np.zeros((len(todo), Sb.shape[1]), dtype=np.int64); Su[:, bcols] = uniq[todo]; fm = np.zeros((len(todo), Kb))
        for c0 in range(0, len(todo), chunk): fm[c0:c0 + chunk] = sb.responses(Su[c0:c0 + chunk], deadline)[0]; st['chunks'] += 1
        fu[todo] = fm
        if ent is not None:
            for j, r in enumerate(todo):
                key = tuple(uniq[r].tolist()); row = fm[j].copy()
                per = cache_entry_bytes(key, row, len(ent))                                        # the RETAINED objects (array object + payload, tuple, its ints, dict capacity incl. the growth transient), measured per entry
                if cache['bytes'] + per > cache['budget']: break
                ent[key] = row; cache['bytes'] += per
    fb[act] = fu[inv.reshape(-1)]; return fb, st


# ---------------------------------------------------------------- the certificate: batch updates, conservative inversion
class Certificate:
    def __init__(self, K, alpha, eps_num, eps, schedule, *, retirement_kernel='vectorized'):
        if type(retirement_kernel) is not str or retirement_kernel not in ('masked', 'vectorized'):
            raise ValueError('retirement kernel must be masked or vectorized')
        self.retirement_kernel = retirement_kernel
        self.K = K; self.alpha = alpha; self.log_term = 2.0 * math.log(2.0 / alpha); self.eps_num = eps_num; self.eps = eps; self.schedule = schedule; self.t = 0; self.lam_max = 0.9
        z = lambda: np.zeros(K); self.SA = z(); self.SB = 0.0; self.SXX = 0.0; self.SXXf = z(); self.SXXff = z(); self.A = z(); self.B = z(); self.Lam = z(); self.Psi = z(); self.P = z(); self.Q = z(); self.Qabs = z(); self.R = z()
        self._live = None; self.retired_at = None; self.retired_count = 0
        self.retirement_metadata_bytes = 0; self.first_retirement_draws = None; self.last_retirement_draws = None
        self.coordinate_updates = 0; self.coordinate_updates_skipped = 0; self.full_width_reduction_entries = 0
        self.matrix_elementwise_entries = 0; self.matrix_elementwise_entries_skipped = 0
    @staticmethod
    def retirement_bytes(K):
        # Mask + int64 stop prefixes, object headers and current-vector/mask
        # scratch. This is an owned-object estimate, not a process RSS bound.
        return 2048 + 64 * K
    def enable_retirement(self, byte_cap):
        """Admit optional bookkeeping before sampling; no cap/batch/cache change."""
        if self.t or self._live is not None: raise ValueError('retirement admission must precede sampling')
        charge = self.retirement_bytes(self.K)
        if type(byte_cap) is not int or byte_cap < charge: return False
        try:
            live = np.ones(self.K, dtype=bool); stopped = np.full(self.K, -1, dtype=np.int64)
        except MemoryError:
            return False
        self._live = live; self.retired_at = stopped; self.retirement_metadata_bytes = charge
        return True
    def retire(self, j):
        """Freeze a caller-validated first publication at this complete prefix."""
        if type(j) is not int or not 0 <= j < self.K: raise ValueError('invalid retirement coordinate')
        if self._live is None: return False
        if self.t <= 0: raise ValueError('retirement requires a complete sampled prefix')
        if not self._live[j]: return False
        self._live[j] = False; self.retired_at[j] = self.t; self.retired_count += 1
        if self.first_retirement_draws is None: self.first_retirement_draws = self.t
        self.last_retirement_draws = self.t
        return True
    def has_live(self, start, count):
        return not self.retired_count or bool(self._live[start:start + count].any())
    def _variance(self):
        t = max(1, self.t); mhat = np.where(self.SB > 0, np.clip(self.SA / max(self.SB, 1e-300), 0.0, 1.0), 0.5)
        mean = (self.SA - mhat * self.SB) / t; var = (self.SXXff - 2 * mhat * self.SXXf + mhat * mhat * self.SXX) / t - mean * mean
        return np.maximum(var, 1e-14), mhat
    def variance(self):
        var, mean = self._variance()
        if getattr(self, 'retired_count', 0):
            return np.where(self._live, var, np.nan), np.where(self._live, mean, np.nan)
        return var, mean
    def _lam(self):
        if self.t < 2: return np.full(self.K, 0.25)
        var, _ = self._variance()
        if self.schedule == 'targeted':
            EX = max(self.SB / self.t, 1e-300); g = 2 * EX * self.eps; return np.clip(g / (var + g), 1e-4, self.lam_max)
        return np.clip(np.sqrt(self.log_term / (var * self.t * math.log(self.t + 1.0))), 1e-4, self.lam_max)
    def lam(self):
        result = self._lam()
        return np.where(self._live, result, np.nan) if getattr(self, 'retired_count', 0) else result
    def update_batch(self, X, f):
        B = X.shape[0]; live_count = self.K - self.retired_count
        if not live_count:
            self.SB += X.sum(); self.SXX += (X * X).sum(); self.t += B
            self.coordinate_updates_skipped += B * self.K
            self.matrix_elementwise_entries_skipped += 7 * B * self.K
            return
        lam = self._lam(); psi = (-np.log1p(-lam) - lam) / 4.0; t1 = self.t + 1
        sum_X = X.sum()
        if not self.retired_count:
            from .sampler_native import batch_moments
            sum_Xf, aa, ab, absab, xx_f, xx_ff = batch_moments(X, f, self.SA / t1, self.SB / t1)
            b = (X - self.SB / t1)[:, None]
            self.A += lam * sum_Xf; self.B += lam * sum_X; self.Lam += B * lam; self.Psi += B * psi
            self.P += psi * aa; self.Q += psi * ab; self.Qabs += psi * absab; self.R += psi * (b * b).sum(axis=0)
            self.SA += sum_Xf; self.SB += sum_X; self.SXX += (X * X).sum(); self.SXXf += xx_f; self.SXXff += xx_ff; self.t += B

        else:
            # Production responses have this exact layout. Keeping every
            # reduction operand at (B, original K), with the original strides,
            # avoids the summation-path change caused by column compaction.
            if (X.ndim != 1 or X.dtype != np.dtype('float64') or
                    f.shape != (B, self.K) or f.dtype != np.dtype('float64') or not f.flags.c_contiguous):
                raise ValueError('retired updates require the original float64 C-contiguous response layout')
            if self.retirement_kernel == 'vectorized':
                # The same full-width moments before and after first publication.
                # Only K-sized history commits are masked. Materializing six large
                # NumPy intermediates here made earlier publication slow the stream.
                # For K>1 these reductions preserve the original row accumulation
                # order; with K==1 a retired certificate takes the all-dead branch.
                from .sampler_native import batch_moments
                live = self._live
                sum_Xf, aa, ab, absab, xx_f, xx_ff = batch_moments(X,f,self.SA/t1,self.SB/t1)
                b = (X-self.SB/t1)[:,None]
                np.add(self.A, lam * sum_Xf, out=self.A, where=live)
                np.add(self.B, lam * sum_X, out=self.B, where=live)
                np.add(self.Lam, B * lam, out=self.Lam, where=live)
                np.add(self.Psi, B * psi, out=self.Psi, where=live)
                np.add(self.P, psi * aa, out=self.P, where=live)
                np.add(self.Q, psi * ab, out=self.Q, where=live)
                np.add(self.Qabs, psi * absab, out=self.Qabs, where=live)
                np.add(self.R, psi * (b * b).sum(axis=0), out=self.R, where=live)
                np.add(self.SA, sum_Xf, out=self.SA, where=live)
                self.SB += sum_X; self.SXX += (X * X).sum()
                np.add(self.SXXf, xx_f, out=self.SXXf, where=live)
                np.add(self.SXXff, xx_ff, out=self.SXXff, where=live)
                self.t += B
            else:
                live = self._live; where = live[None, :]
                Xf = np.zeros((B, self.K)); a = np.zeros((B, self.K)); scratch = np.zeros((B, self.K))
                np.multiply(X[:, None], f, out=Xf, where=where)
                np.subtract(Xf, (self.SA / t1)[None, :], out=a, where=where)
                b = (X - self.SB / t1)[:, None]; sum_Xf = Xf.sum(axis=0)
                np.add(self.A, lam * sum_Xf, out=self.A, where=live)
                np.add(self.B, lam * sum_X, out=self.B, where=live)
                np.add(self.Lam, B * lam, out=self.Lam, where=live)
                np.add(self.Psi, B * psi, out=self.Psi, where=live)
                np.multiply(a, a, out=scratch, where=where)
                np.add(self.P, psi * scratch.sum(axis=0), out=self.P, where=live)
                np.multiply(a, b, out=scratch, where=where)
                np.add(self.Q, psi * scratch.sum(axis=0), out=self.Q, where=live)
                np.absolute(scratch, out=scratch, where=where)
                np.add(self.Qabs, psi * scratch.sum(axis=0), out=self.Qabs, where=live)
                np.add(self.R, psi * (b * b).sum(axis=0), out=self.R, where=live)
                np.add(self.SA, sum_Xf, out=self.SA, where=live)
                self.SB += sum_X; self.SXX += (X * X).sum()
                np.multiply(X[:, None], Xf, out=scratch, where=where)
                np.add(self.SXXf, scratch.sum(axis=0), out=self.SXXf, where=live)
                np.multiply(Xf, Xf, out=scratch, where=where)
                np.add(self.SXXff, scratch.sum(axis=0), out=self.SXXff, where=live)
                self.t += B
        self.coordinate_updates += B * live_count; self.coordinate_updates_skipped += B * self.retired_count
        self.full_width_reduction_entries += 6 * B * self.K
        matrix_columns = live_count if self.retirement_kernel == 'masked' else self.K
        self.matrix_elementwise_entries += 7 * B * matrix_columns
        self.matrix_elementwise_entries_skipped += 7 * B * (self.K - matrix_columns)
    def sets(self, *, omit=None):
        from .sampler_native import certificate_sets
        if omit is not None and (not isinstance(omit, (set, frozenset, dict)) or
                any(type(j) is not int or not 0 <= j < self.K for j in omit)):
            raise ValueError('omitted certificate coordinates must be a set or dict of original indices')
        mask = np.zeros(self.K, dtype=np.uint8)
        if getattr(self, 'retired_count', 0): mask[~self._live] = 1
        if omit: mask[list(omit)] = 1
        acc = up(up((self.t + 2) * U) * (1 + 2 ** -40))
        lo, hi, _ = certificate_sets([self.A, self.B, self.P, self.Q, self.Qabs,
            self.R, self.Lam, self.Psi], acc, self.eps_num, self.log_term, mask)
        return lo, hi

    def sets_reference(self, *, omit=None):
        """Conservative current-prefix enclosures, indexed by original coordinate.

        The default inverts every current coordinate. ``omit`` may contain coordinates
        whose earlier accepted rows are already retained by the caller; their
        slots are NaN, not historical intervals represented as current ones.
        Stopped histories always yield NaN, including on a default call; they
        cannot be inverted against the newer global prefix. An evaluated empty
        set also yields NaN. No certificate state is changed.
        """
        if omit is not None and (not isinstance(omit, (set, frozenset, dict)) or
                any(type(j) is not int or not 0 <= j < self.K for j in omit)):
            raise ValueError('omitted certificate coordinates must be a set or dict of original indices')
        t = self.t; acc = up(up((t + 2) * U) * (1 + 2 ** -40)); eps = self.eps_num; K = self.K
        A_up = self.A * (1 + acc); B_up = self.B * (1 + acc); P_up = self.P * (1 + acc); R_up = self.R * (1 + acc); Lam_up = self.Lam * (1 + acc); Psi_up = self.Psi * (1 + acc); Qerr = self.Qabs * acc * (1 + acc)
        c_up = np.nextafter(np.nextafter(self.log_term * (1 + 2 ** -45) + np.nextafter(Lam_up * eps, inf) + np.nextafter(8 * eps * Psi_up, inf), inf), inf)
        lo = np.zeros(K); hi = np.ones(K)
        for j in range(K):
            if (getattr(self, 'retired_count', 0) and not self._live[j]) or (omit is not None and j in omit):
                lo[j] = hi[j] = np.nan
                continue
            A, B = self.A[j], self.B[j]; Aerr = up(A_up[j] - A); Berr = up(B_up[j] - B); aq = up(2 * R_up[j]); kept = []
            if B <= 0: continue
            m0 = min(1.0, max(0.0, A / B))
            for side in (-1.0, 1.0):                                  # side -1: m <= m0 where A - mB >= 0 ; side +1: m >= m0
                bq = up(up(up(-4 * self.Q[j]) + up(4 * Qerr[j])) + up(-side * B + Berr)); cq = up(up(up(c_up[j] + 2 * P_up[j]) + side * A) + Aerr)
                rlo, rhi = (0.0, m0) if side < 0 else (m0, 1.0)
                if rhi < rlo: continue
                ex = _excluded(aq, bq, cq, rlo, rhi)
                if ex is None: kept.append((rlo, rhi))
                else:
                    if ex[0] > rlo: kept.append((rlo, ex[0]))
                    if ex[1] < rhi: kept.append((ex[1], rhi))
            if not kept: lo[j] = np.nan; hi[j] = np.nan; continue
            lo[j] = max(0.0, dn(min(k[0] for k in kept))); hi[j] = min(1.0, up(max(k[1] for k in kept)))
        return lo, hi


def _h_up(aq, bq, cq, m):
    """upper bound of aq m^2 + bq m + cq (aq >= 0, m >= 0), outward rounding at every operation"""
    return up(up(up(up(aq * m) * m) + up(bq * m)) + cq)


def _excluded(aq, bq, cq, lo, hi):
    from .sampler_native import excluded
    return excluded(aq, bq, cq, lo, hi)


def _excluded_reference(aq, bq, cq, lo, hi):
    """open sub-interval of [lo, hi] where h_up < 0 (a SUBSET of the true excluded interval of the convex quadratic); None if nothing is excluded"""
    if aq > 0:
        disc = bq * bq - 4 * aq * cq
        if disc <= 0: return None
        r = math.sqrt(disc); r1 = (-bq - r) / (2 * aq); r2 = (-bq + r) / (2 * aq)
    elif bq != 0:
        root = -cq / bq; r1, r2 = (root, inf) if bq < 0 else (-inf, root)
    else: return (lo, hi) if cq < 0 else None
    a, b = max(lo, r1), min(hi, r2)
    if b <= a: return None
    mid = (a + b) / 2
    if _h_up(aq, bq, cq, mid) >= 0: return None
    def bisect(x_ok, x_bad):
        for _ in range(64):
            xm = (x_ok + x_bad) / 2
            if _h_up(aq, bq, cq, xm) >= 0: x_ok = xm
            else: x_bad = xm
        return x_ok
    left = bisect(lo, mid) if _h_up(aq, bq, cq, lo) >= 0 else lo
    right = bisect(hi, mid) if _h_up(aq, bq, cq, hi) >= 0 else hi
    return (left, right)


class ZCertificate:
    """PrPl-EB confidence sequence for E[X] = Z / U_cap from the same draws (WMB-IS-style baseline; batch form; reported, not used)"""
    def __init__(self, alpha): self.log_term = math.log(2.0 / alpha); self.t = 0; self.S = 0.0; self.S2 = 0.0; self.A = 0.0; self.Lam = 0.0; self.V = 0.0
    def update_batch(self, X):
        B = X.shape[0]; t = max(1, self.t); var = max(self.S2 / t - (self.S / t) ** 2, 1e-12) if self.t >= 2 else 0.25
        lam = min(0.9, math.sqrt(2 * self.log_term / (var * (self.t + 1) * math.log(self.t + 2.0)))); psi = (-math.log1p(-lam) - lam) / 4.0; mu_hat = (0.5 + self.S) / (self.t + 1)
        self.A += lam * X.sum(); self.Lam += B * lam; self.V += psi * 4.0 * ((X - mu_hat) ** 2).sum(); self.S += X.sum(); self.S2 += (X * X).sum(); self.t += B
    def interval(self):
        if self.Lam <= 0: return (0.0, 1.0)
        acc = (self.t + 2) * U * 2; c = self.A / self.Lam; r = (self.log_term + self.V * (1 + acc)) / self.Lam * (1 + acc); return (max(0.0, c - r), min(1.0, c + r))


# ---------------------------------------------------------------- numerical widening (NOTE.md section 8): exact Fractions from the ACTUAL tracked magnitudes, rounded up once
def numerical_widening(blocks, mbp, qrhos, n_sep, maxcard, E_tot):
    if isinstance(mbp, WMBFloat): return numerical_widening_wmb(blocks, mbp, qrhos, n_sep, maxcard, E_tot)
    """Every float log2 value in the loop is log2 of a scaled mantissa (|value| <= the table's range bits R) or a sum of such; power-of-two exponents are exact integers
    combined once as E_tot. Errors are accumulated as ABSOLUTE log2 errors (Fractions) and converted to relative errors by 2^d - 1 <= 1.45 d (1 + d) for d <= 1/4."""
    u = UF; L2 = F(145, 100)
    def logerr(mag): return u * (F(mag) + 1)                                                       # |fl(log2 x) - log2 x| <= u |log2 x| + u for a correctly rounded-to-nearest log2 within 1 ulp
    # (a) tables vs exact integers
    rho_tab = comb(*[b.rho for b in blocks])
    # (b) the proposal rows: float p_a vs the exact products of the float tables (enters the CAP), and the implemented log2 q vs the analysed law (enters eps_num)
    d_cap = F(0); d_impl = F(0); mag_logq = F(0)
    for Rs in mbp.step_ranges:
        if not Rs: mag_logq += F(int(maxcard).bit_length()); continue
        SR = sum(Rs); q1 = len(Rs)
        dL = sum(logerr(R) for R in Rs) + u * (q1 + 1) * (SR + q1)                                  # row log-sum: per-lookup log errors + (q1 + 1) roundings on partial sums of magnitude <= SR + q1
        rel_p = L2 * dL * (1 + dL) + 4 * u                                                           # exp2 of the row argument (libm exp2 assumed within 2 ulps), relative
        rel_cond = 2 * rel_p + (maxcard - 1) * u                                                     # p_a / tot vs exact: both carry rel_p, the float sum adds (n-1) u
        d_cap += rel_cond / F(69, 100)                                                               # relative -> log2 absolute (1 / ln 2 <= 1.45; also log2(1 + r) <= 1.45 r)
        d_impl += logerr(901) + logerr(int(maxcard).bit_length() + 1) + u * (mag_logq + 910)         # implemented log2 p_a - log2 tot (|log2 p_a| <= 901 by truncation, |log2 tot| <= log2 n) + the running-sum rounding
        mag_logq += 901 + int(maxcard).bit_length() + 1
    # (c) z: sum over blocks of log2 M_b (|.| <= R_b), nb - 1 roundings on partial sums
    SRb = sum(b.R for b in blocks); nb = len(blocks); d_z = sum(logerr(b.R) for b in blocks) + u * nb * (SRb + nb)
    # (d) U: float part = sum of log2 of scalar mantissas in [1, 2) plus log2 of cardinalities, n_scalar roundings
    d_U = u * mbp.n_scalar * (mbp.n_scalar + int(maxcard).bit_length() + 2) + logerr(1) * mbp.n_scalar
    # (e) the final combination (logz - logq - logU_f) + E_tot: three subtractions / additions on magnitudes <= the listed bounds
    max_mag = max(SRb + nb, mag_logq, mbp.n_scalar + 2, abs(E_tot)) ; d_fin = 4 * u * (SRb + nb + mag_logq + mbp.n_scalar + 2 + abs(E_tot))
    d_total = d_z + d_impl + d_U + d_fin                                                              # implemented log2 X vs analysed log2 X (absolute, log2 units)
    rho_X = L2 * d_total * (1 + d_total)                                                              # relative error of the implemented X vs the analysed X
    rho_cap = (1 + rho_tab) * (1 + L2 * d_cap * (1 + d_cap)) * (1 + mbp.rhoU) * (1 + rho_X) - 1       # z_exact / (q_an U) <= 1 + rho_cap: tables, rows, scalar messages, implementation
    rho_f = max([2 * r for r in qrhos] + [F(0)]) + max([b.rho for b in blocks]) + 4 * UF
    law = 4 * n_sep * F(maxcard + 2, 1 << 53); trunc = n_sep * F(1, 1 << 900)
    return dict(rho_X=rho_X, rho_cap=rho_cap, rho_f=rho_f, law=law, trunc=trunc, eps_num=2 * rho_X + rho_f + law + trunc, delta_log_total=d_total, max_log_mag=max_mag)



# ---------------------------------------------------------------- EXACT ROUTE for unsplit constructions (round 7): shared backward pass = the arithmetic-circuit differential
def ft_scalar_product(fts):
    """product of FT scalars with an EXACT power-of-two rescale after every multiplication (mantissa kept in [1, 2): no binary64 overflow for any number of factors), exponents as exact
    integers, one rounding (1 + u) per multiplication in the exact rho; empty product = 1; an exact zero factor gives the exact zero"""
    M = 1.0; e = 0; rhos = []; n = 0
    for f in fts:
        m = float(f.M)
        if m == 0.0: return FT((), np.array(0.0), 0, F(0))
        M *= m; n += 1; e += f.e; rhos.append(f.rho); k = frexp(M)[1] - 1; M = M * ldexp(1.0, -k); e += k
    return FT((), np.array(M), e, comb(*rhos, pow1pu(n - 1)))


def tiled_member_derivatives(DRa, As, union, cards, scopes, want, tile_budget, deadline, phase='backward_tile'):
    """{i: sum_{union minus scope_i} DRa x prod_{j != i} A_j} for i in want, over TILES of the leading union axes so that (2k + 3) tile-sized arrays fit tile_budget bytes.
    DRa / As are broadcast-shaped over `union` (size 1 along absent axes); scopes[i] are sorted tuples (as every FT scope), so a member's variables appear in union order and the
    leading / trailing split of its scope follows the union's. The sum over the leading axes outside scope_i is ACCUMULATED across tiles; the rounding bound pow1pu(nsum - 1) holds
    for any summation order of nonnegative terms."""
    full = [cards[u] for u in union]; n = len(union); k = len(As); tile_entries = max(1, tile_budget // ((2 * k + 3) * 8)); m = 0; rest = prod(full)
    while m < n and rest > tile_entries: rest //= full[m]; m += 1
    outs = {i: np.zeros([cards[u] for u in scopes[i]]) for i in want}
    for lead in itertools.product(*(range(c) for c in full[:m])):
        if tnow() >= deadline: raise Deadline(phase)
        def sl(A): return A[tuple(lead[a] if A.shape[a] > 1 else 0 for a in range(m))]
        DRt = sl(DRa); At = [sl(A) for A in As]; pre = [None] * k; suf = [None] * k; acc = None
        for i in range(k): pre[i] = acc; acc = At[i] if acc is None else acc * At[i]
        acc = None
        for i in range(k - 1, -1, -1): suf[i] = acc; acc = At[i] if acc is None else acc * At[i]
        for i in want:
            P = DRt
            if pre[i] is not None: P = P * pre[i]
            if suf[i] is not None: P = P * suf[i]
            P = np.broadcast_to(P, full[m:]); axes = tuple(a - m for a in range(m, n) if union[a] not in scopes[i]); part = P.sum(axis=axes) if axes else P
            oidx = tuple(lead[a] for a in range(m) if union[a] in scopes[i]); outs[i][oidx] += np.asarray(part).reshape([cards[u] for u in union[m:] if u in scopes[i]])
        del DRt, At, pre, suf
    return outs


def backward_derivatives(mbp, cards, deadline, release=False, tile_budget=None, *,
                         target_inputs=None, plan_byte_cap=None, plan_record=None,
                         source_binding=None, reduction_owner=None,
                         construction_deadline=None):
    """D[id(f)] = dZ/df over f.scope for every input block table of an UNSPLIT mini-bucket pass: D(final scalars) = 1; at step (v, bucket, R): D_f = sum_{union minus scope f} D_R x prod_{g in bucket, g != f} g
    (zero-safe: prefix / suffix products, no division). Every product is range-pre-checked and every rho exact (the same lemma as the forward pass). Round 13: the step's products are
    TILED (tiled_member_derivatives, workspace <= tile_budget) and, with release=True, a message's mantissa is freed right after its CONSUMER step has used it (round 14; its only reader
    in the reverse walk), so a message's mantissa and its derivative never coexist beyond that step; the forward tables are then gone and a PAC fallback must rebuild the construction."""
    if target_inputs is not None:
        return _backward_derivatives_demanded(mbp, cards, deadline, release, tile_budget,
            target_inputs, plan_byte_cap, plan_record, source_binding, reduction_owner,
            construction_deadline)
    roots = mbp.scalars; m = len(roots)
    if any(float(r.M) == 0.0 for r in roots): raise RangeRefused('backward: a zero scalar root (Z = 0 must be reported as ZERO_EVIDENCE before any normalized publication)')
    pre = [None] * m; suf = [None] * m; acc = None
    for i in range(m): pre[i] = acc; acc = roots[i] if acc is None else ft_scalar_product([acc, roots[i]])
    acc = None
    for i in range(m - 1, -1, -1): suf[i] = acc; acc = roots[i] if acc is None else ft_scalar_product([acc, roots[i]])
    D = {}; inputs_ids = {id(f) for f in mbp.inputs}
    for i, r in enumerate(roots):                                  # dZ / dr_i = prod_{j != i} r_j: the differential of the FINAL product of roots (disconnected components)
        parts = [x for x in (pre[i], suf[i]) if x is not None]; D[id(r)] = ft_scalar_product(parts) if parts else FT((), np.array(1.0), 0, F(0))
    for step_index in range(len(mbp.fwd) - 1, -1, -1):
        v, bucket, R = mbp.fwd[step_index]
        if tnow() >= deadline: raise Deadline('backward')
        DR = D.get(id(R))
        if DR is None: raise RangeRefused('backward: a message without a consumer derivative (internal)')
        union = mbp.program.steps[step_index].groups[0].union; k = len(bucket)
        if sum(f.R for f in bucket) + DR.R > RANGE_BUDGET: raise RangeRefused('backward product of %d tables could underflow (range bits %d > %d)' % (k + 1, sum(f.R for f in bucket) + DR.R, RANGE_BUDGET))
        A = [f.M.reshape([cards[u] if u in f.scope else 1 for u in union]) for f in bucket]; DRa = DR.M.reshape([cards[u] if u in DR.scope else 1 for u in union])
        outs = tiled_member_derivatives(DRa, A, union, cards, [f.scope for f in bucket], list(range(k)), tile_budget or TILE_BUDGET, deadline)
        for i, f in enumerate(bucket):
            e = DR.e + sum(g.e for j, g in enumerate(bucket) if j != i); rho = comb(DR.rho, *[g.rho for j, g in enumerate(bucket) if j != i], pow1pu(k))
            axes = tuple(ai for ai, u in enumerate(union) if u not in f.scope); nsum = prod(cards[union[ai]] for ai in axes) if axes else 1; rho = comb(rho, pow1pu(nsum - 1))
            raw = outs.pop(i); Df = np.asarray(raw, dtype=float).reshape([cards[u] for u in f.scope]) if f.scope else np.asarray(raw, dtype=float).reshape(())
            Df, e = _rescale(np.ascontiguousarray(Df), e); del raw                                      # the raw output is CONSUMED as soon as its rescaled copy exists (round 15): raw outputs and rescaled derivatives never accumulate together beyond one member
            D[id(f)] = FT(f.scope, Df, e, rho); del Df
        del A, DRa, outs
        if release:
            for f in bucket:
                if id(f) not in inputs_ids and f.scope: f.M = None         # the member's only reader in the reverse walk was this step (its consumer); its derivative now carries it
        if id(R) not in inputs_ids: D.pop(id(R), None)                     # the derivative of R has no further consumer
    if plan_record is not None:
        plan_record.setdefault('schema', 'macro-adjoint-demand-1')
        plan_record.setdefault('status', 'FULL_QUERY_FAST_PATH')
        plan_record.setdefault('fingerprint', None)
        plan_record.setdefault('metadata_bytes', 0)
        plan_record.update(execution_counts=dict(reverse_steps=len(mbp.fwd),
            member_adjoints=sum(len(bucket) for _, bucket, _ in mbp.fwd), root_seeds=len(roots),
            skipped_steps=0, skipped_member_adjoints=0, completed=True),
            execution_counts_scope='completed full reverse call; unavailable if interrupted')
    return D


def _backward_derivatives_demanded(mbp, cards, deadline, release, tile_budget,
                                  target_inputs, plan_byte_cap, plan_record, source_binding, reduction_owner,
                                  construction_deadline):
    # The ordinary all-query caller never imports or recognizes a demand plan.
    started = tnow()
    if started >= deadline: raise Deadline('macro_adjoint_plan')
    from pgm.algorithms.block import macro_adjoint as MA
    record = {} if plan_record is None else plan_record
    record.update(schema=MA.SCHEMA, fingerprint=None, metadata_bytes=0,
                  execution_counts=None, full_forward_retained=True,
                  global_root_mass_retained=True)
    if (not isinstance(target_inputs, (tuple, list, set, frozenset))
            or len(target_inputs) > len(mbp.inputs)
            or any(type(i) is not int or not 0 <= i < len(mbp.inputs) for i in target_inputs)):
        raise ValueError('invalid macro target-input inventory')
    cap = (1 << 20) if plan_byte_cap is None else plan_byte_cap
    if type(cap) is not int or cap < 0 or cap.bit_length() > 63:
        raise ValueError('invalid macro demand byte allowance')
    cutoff = (started + _recovery_construction_allowance(deadline - started)
              if construction_deadline is None else construction_deadline)
    if (isinstance(cutoff, bool) or not isinstance(cutoff, (int, float))
            or not math.isfinite(cutoff) or cutoff > deadline):
        raise ValueError('macro construction cutoff must fit the owned compute deadline')
    record.update(construction_deadline=cutoff, construction_byte_cap=cap)

    def guard():
        now = tnow()
        if now >= deadline: raise Deadline('macro_adjoint_plan')
        if now >= cutoff:
            raise MA.MacroPlanRefused('CONSTRUCTION_ALLOWANCE', 'optional macro demand allowance exhausted')

    plan = None
    try:
        guard()
        if 1024 + 128 * len(target_inputs) > cap:
            raise MA.MacroPlanRefused('MEMORY', 'macro input-demand normalization exceeds headroom')
        selected = frozenset(target_inputs)
        if len(selected) != len(target_inputs):
            raise ValueError('macro target inputs repeat an occurrence')
        if len(selected) == len(mbp.inputs):
            record['status'] = 'FULL_INPUT_FAST_PATH'
        else:
            plan = MA.compile_demand(mbp, cards, selected, byte_cap=cap,
                                     guard=guard, source_binding=source_binding,
                                     reduction_owner=reduction_owner)
            binding_visits = plan.check(mbp, cards, guard=guard, source_binding=source_binding,
                                        reduction_owner=reduction_owner)
            record.update(plan.record(), binding_verification_visits=binding_visits)
        selected = None
    except MA.MacroPlanRefused as error:
        if error.kind not in ('MEMORY', 'CONSTRUCTION_ALLOWANCE'):
            raise
        plan = None
        record.update(status='FALLBACK', refusal_kind=error.kind, reason=error.reason[:240])
    # Failed recognizer frames have left the exception scope before fallback;
    # no forward value has been released or changed during recognition.
    selected = None
    record['recognition_s'] = tnow() - started
    if tnow() >= deadline: raise Deadline('macro_adjoint_plan')
    if plan is None:
        return backward_derivatives(mbp, cards, deadline, release=release, tile_budget=tile_budget,
                                    plan_record=record)
    counts = dict(reverse_steps=0, member_adjoints=0, root_seeds=0,
                  skipped_steps=0, skipped_member_adjoints=0, completed=False)
    record.update(execution_counts=counts,
        execution_counts_scope='completed roots/members/steps; omissions at completed consumer positions; completed marks whole call')
    roots = mbp.scalars; m = len(roots)
    if any(float(r.M) == 0.0 for r in roots): raise RangeRefused('backward: a zero scalar root (Z = 0 must be reported as ZERO_EVIDENCE before any normalized publication)')
    pre = [None] * m; suf = [None] * m; acc = None
    for i in range(m): pre[i] = acc; acc = roots[i] if acc is None else ft_scalar_product([acc, roots[i]])
    acc = None
    for i in range(m - 1, -1, -1): suf[i] = acc; acc = roots[i] if acc is None else ft_scalar_product([acc, roots[i]])
    D = {}; inputs_ids = {id(f) for f in mbp.inputs}
    for i, r in enumerate(roots):
        if i not in plan.root_indices: continue
        parts = [x for x in (pre[i], suf[i]) if x is not None]; D[id(r)] = ft_scalar_product(parts) if parts else FT((), np.array(1.0), 0, F(0))
        counts['root_seeds'] += 1
    for step_index in range(len(mbp.fwd) - 1, -1, -1):
        if tnow() >= deadline: raise Deadline('backward')
        v, bucket, R = mbp.fwd[step_index]
        wanted = plan.member_indices[step_index]
        if step_index in plan.needed_steps:
            DR = D.get(id(R))
            if DR is None: raise ValueError('macro demand lost a required consumer derivative')
            union = mbp.program.steps[step_index].groups[0].union; k = len(bucket)
            if sum(f.R for f in bucket) + DR.R > RANGE_BUDGET: raise RangeRefused('backward product of %d tables could underflow (range bits %d > %d)' % (k + 1, sum(f.R for f in bucket) + DR.R, RANGE_BUDGET))
            A = [f.M.reshape([cards[u] if u in f.scope else 1 for u in union]) for f in bucket]; DRa = DR.M.reshape([cards[u] if u in DR.scope else 1 for u in union])
            outs = tiled_member_derivatives(DRa, A, union, cards, [f.scope for f in bucket], wanted, tile_budget or TILE_BUDGET, deadline)
            for i in wanted:
                f = bucket[i]
                e = DR.e + sum(g.e for j, g in enumerate(bucket) if j != i); rho = comb(DR.rho, *[g.rho for j, g in enumerate(bucket) if j != i], pow1pu(k))
                axes = tuple(ai for ai, u in enumerate(union) if u not in f.scope); nsum = prod(cards[union[ai]] for ai in axes) if axes else 1; rho = comb(rho, pow1pu(nsum - 1))
                raw = outs.pop(i); Df = np.asarray(raw, dtype=float).reshape([cards[u] for u in f.scope]) if f.scope else np.asarray(raw, dtype=float).reshape(())
                Df, e = _rescale(np.ascontiguousarray(Df), e); del raw
                D[id(f)] = FT(f.scope, Df, e, rho); del Df
                counts['member_adjoints'] += 1
            del A, DRa, outs
        # Even a skipped producer owns the last read position of its members.
        # Its output may already have served as a sibling at a visited parent.
        if release:
            for f in bucket:
                if id(f) not in inputs_ids and f.scope: f.M = None
        if id(R) not in inputs_ids: D.pop(id(R), None)
        if step_index in plan.needed_steps:
            counts['reverse_steps'] += 1
            counts['skipped_member_adjoints'] += len(bucket) - len(wanted)
        else:
            counts['skipped_steps'] += 1
            counts['skipped_member_adjoints'] += len(bucket)
    counts['completed'] = True
    return D


def _macro_backward_for_queries(mbp, blocks, blocks_int, separator, targets, cards,
                                deadline, byte_cap, binding, query_problem, reduction_owner, *, release=True):
    """One admitted optional phase: output-block selection plus tape closure."""
    started = tnow()
    from pgm.algorithms.block import macro_adjoint as MA
    cutoff = started + _recovery_construction_allowance(deadline - started)
    record = dict(schema=MA.SCHEMA, fingerprint=None, metadata_bytes=0,
                  selection_metadata_bytes=0, construction_deadline=cutoff,
                  construction_byte_cap=byte_cap, execution_counts=None,
                  full_forward_retained=True, global_root_mass_retained=True)
    selected = separator_blocks = owner_binding = None
    # This fixed reserve owns the bounded diagnostic while the returned owner
    # map is still live in solve. It is separate from selection/map storage,
    # the source/query binding copy and compiler scratch; none may reuse it.
    record_reserve = 16384
    binding_bytes = _computation_record_bytes(binding) + (512 if query_problem is not None else 0)
    selection_bytes = 4096 + 256 * (len(separator) + len(blocks)) + binding_bytes
    optional_bytes = selection_bytes + record_reserve
    record.update(record_reservation_bytes=0, owner_binding_reservation_bytes=0,
                  optional_reservation_request_bytes=optional_bytes)

    def guard():
        now = tnow()
        if now >= deadline: raise Deadline('macro_adjoint_selection')
        if now >= cutoff:
            raise MA.MacroPlanRefused('CONSTRUCTION_ALLOWANCE', 'optional macro demand allowance exhausted during selection')

    refused = False
    try:
        guard()
        if optional_bytes > byte_cap:
            raise MA.MacroPlanRefused('MEMORY', 'macro output selection exceeds admitted headroom')
        record.update(record_reservation_bytes=record_reserve,
                      owner_binding_reservation_bytes=binding_bytes)
        selected = set(); separator_blocks = {}
        for x in separator:
            guard()
            if x in targets: separator_blocks[x] = None
        for i, block in enumerate(blocks):
            for x in block.scope:
                guard()
                if x not in separator_blocks: continue
                best = separator_blocks[x]
                if best is None or block.M.size < blocks[best].M.size:
                    separator_blocks[x] = i
        for best in separator_blocks.values():
            guard()
            if best is None: raise ValueError('requested separator has no physical block')
            selected.add(best)
        for i, block in enumerate(blocks_int):
            for x in block.interior:
                guard()
                if x in targets:
                    selected.add(i); break
        owner_binding = dict(binding)
        if query_problem is not None:
            owner_binding['query_problem_sha256'] = query_problem.fingerprint
        guard()
    except MA.MacroPlanRefused as error:
        refused = True
        record.update(status='FALLBACK', refusal_kind=error.kind, reason=error.reason[:240])
    # Failed selection locals are dropped after its exception scope and before
    # any forward value can be released by the unchanged full reverse path.
    if refused:
        selected = separator_blocks = owner_binding = None
        record['recognition_s'] = tnow() - started
        if tnow() >= deadline: raise Deadline('macro_adjoint_selection')
        D = backward_derivatives(mbp, cards, deadline, release=release, plan_record=record)
        return D, None, record
    selection_s = tnow() - started
    record['selection_metadata_bytes'] = selection_bytes
    D = backward_derivatives(mbp, cards, deadline, release=release, target_inputs=selected,
        plan_byte_cap=byte_cap - optional_bytes, plan_record=record,
        source_binding=owner_binding, reduction_owner=reduction_owner,
        construction_deadline=cutoff)
    record['recognition_s'] = selection_s + record.get('recognition_s', 0.0)
    record['metadata_peak_bytes'] = optional_bytes + record.get('metadata_bytes', 0)
    return D, separator_blocks, record



def block_numerators_exact(fac_fts, order, Db, cards, deadline, target_variables=None, *,
                           plan_byte_cap=None, plan_record=None):
    """EXACT ROUTE shared recovery for one block: forward FT elimination of the block's interior variables in `order` (boundary variables retained), then one backward pass seeded
    by the outward message D_b over the block's boundary scope. At the step eliminating v: N_v(a) = sum over (union minus v) of [prod bucket] x D_R  (zero-safe; no division).
    Returns {v: FT over (v,)} numerators; every bound through comb / pow1pu."""
    if tnow() >= deadline: raise Deadline('block_plan_entry')
    program, record = _recovery_program(fac_fts, cards, order,
                         target_variables, Db.scope, deadline, plan_byte_cap)
    if program is None:
        if plan_record is not None: plan_record.update(record)
        raise RangeRefused('exact recovery computation plan refused: ' + record['kind'])
    counts = _execution_counts(program)
    record['execution_counts'] = counts
    record['execution_counts_scope'] = 'single_call_including_incomplete_work'
    if plan_record is not None: plan_record.update(record)
    live = list(fac_fts); steps = []; needed_messages = set()
    values = list(live) + [None] * len(program.steps)
    for op in program.steps:
        if tnow() >= deadline: raise Deadline('block_forward')
        v = op.var; bucket = [values[i] for i in op.input_ids]
        counts['forward_steps'] += 1
        R = ft_eliminate(bucket, v, cards, 'sum'); steps.append((v, bucket, R))
        values[op.output_id] = R
        if op.output_id in program.needed_message_ids: needed_messages.add(id(R))
    live = [values[i] for i in program.roots]
    del values
    # remaining functions are over boundary variables only; their product is g_b. Root derivatives: D_r = sum_{b.scope minus scope r} Db x prod_{others}
    D = {}; k = len(live); bsc = Db.scope
    if k:
        As = [f.M.reshape([cards[u] if u in f.scope else 1 for u in bsc]) for f in live]; Dm = Db.M.reshape([cards[u] for u in bsc])
        pre = [None] * k; suf = [None] * k; acc = None
        for i in range(k): pre[i] = acc; acc = As[i] if acc is None else acc * As[i]
        acc = None
        for i in range(k - 1, -1, -1): suf[i] = acc; acc = As[i] if acc is None else acc * As[i]
        for i, f in enumerate(live):
            if id(f) not in needed_messages: continue
            counts['root_seeds'] += 1
            if tnow() >= deadline: raise Deadline('block_root_derivatives')
            P = Dm
            if pre[i] is not None: P = P * pre[i]
            if suf[i] is not None: P = P * suf[i]
            P = np.broadcast_to(P, [cards[u] for u in bsc]); axes = tuple(ai for ai, u in enumerate(bsc) if u not in f.scope); nsum = prod(cards[bsc[ai]] for ai in axes) if axes else 1
            Df = P.sum(axis=axes) if axes else P; e = Db.e + sum(g.e for j, g in enumerate(live) if j != i); rho = comb(Db.rho, *[g.rho for j, g in enumerate(live) if j != i], pow1pu(k), pow1pu(nsum - 1))
            Df = np.asarray(Df, dtype=float).reshape([cards[u] for u in f.scope]) if f.scope else np.asarray(Df, dtype=float).reshape(()); Df, e = _rescale(np.ascontiguousarray(Df), e); D[id(f)] = FT(f.scope, Df, e, rho)
    out = {}
    for step_index in range(len(steps) - 1, -1, -1):
        if tnow() >= deadline: raise Deadline('block_backward')
        if step_index not in program.needed_steps: continue
        counts['reverse_steps'] += 1
        v, bucket, R = steps[step_index]
        DR = D.get(id(R))
        if DR is None: raise RangeRefused('block backward: message without a consumer derivative (internal)')
        union = program.steps[step_index].union
        k = len(bucket)
        if sum(f.R for f in bucket) + DR.R > RANGE_BUDGET: raise RangeRefused('block backward product could underflow (range bits %d > %d)' % (sum(f.R for f in bucket) + DR.R, RANGE_BUDGET))
        As = [f.M.reshape([cards[u] if u in f.scope else 1 for u in union]) for f in bucket]; DRa = DR.M.reshape([cards[u] if u in DR.scope else 1 for u in union]); full = [cards[u] for u in union]
        if target_variables is None or v in target_variables:
            counts['numerators'] += 1
            P = DRa
            for A in As: P = P * A
            P = np.broadcast_to(P, full); ax = tuple(ai for ai, u in enumerate(union) if u != v); nsum = prod(cards[union[ai]] for ai in ax) if ax else 1
            Nv = P.sum(axis=ax) if ax else P; e = DR.e + sum(f.e for f in bucket); rho = comb(DR.rho, *[f.rho for f in bucket], pow1pu(k), pow1pu(nsum - 1))
            Nv, e = _rescale(np.ascontiguousarray(np.asarray(Nv, dtype=float).reshape([cards[v]])), e); out[v] = FT((v,), Nv, e, rho)
            del P
        pre = [None] * k; suf = [None] * k; acc = None
        for i in range(k): pre[i] = acc; acc = As[i] if acc is None else acc * As[i]
        acc = None
        for i in range(k - 1, -1, -1): suf[i] = acc; acc = As[i] if acc is None else acc * As[i]
        for i, f in enumerate(bucket):
            if id(f) in D or not f.scope: continue
            if id(f) not in needed_messages: continue
            counts['child_adjoints'] += 1
            if tnow() >= deadline: raise Deadline('block_backward')
            Pm = DRa
            if pre[i] is not None: Pm = Pm * pre[i]
            if suf[i] is not None: Pm = Pm * suf[i]
            Pm = np.broadcast_to(Pm, full); axes = tuple(ai for ai, u in enumerate(union) if u not in f.scope); nsum2 = prod(cards[union[ai]] for ai in axes) if axes else 1
            Dm = Pm.sum(axis=axes) if axes else Pm; e2 = DR.e + sum(g.e for j, g in enumerate(bucket) if j != i); rho2 = comb(DR.rho, *[g.rho for j, g in enumerate(bucket) if j != i], pow1pu(k), pow1pu(nsum2 - 1))
            Dm = np.asarray(Dm, dtype=float).reshape([cards[u] for u in f.scope]); Dm, e2 = _rescale(np.ascontiguousarray(Dm), e2); D[id(f)] = FT(f.scope, Dm, e2, rho2)
    counts['completed'] = True
    return out

def ve_retain(fts, cards, keep, deadline, byte_cap):
    """float variable elimination of every variable except `keep` (greedy min-size), range-pre-checked, rho-exact; returns FT over (keep,) or None if a table would exceed byte_cap"""
    live = list(fts); vars_ = sorted({u for f in live for u in f.scope} - {keep})
    while vars_:
        if tnow() >= deadline: raise Deadline('ve_retain')
        best = None
        for v in vars_:
            nb = set().union(*(set(f.scope) for f in live if v in f.scope)) - {v}; size = prod(cards[u] for u in nb) if nb else 1
            if best is None or size < best[0]: best = (size, v)
        size, v = best
        if size * cards[v] * 8 > byte_cap: return None
        bucket = [f for f in live if v in f.scope]; live = [f for f in live if v not in f.scope]
        if bucket: live.append(ft_eliminate(bucket, v, cards, 'sum'))
        vars_.remove(v)
    union, P, e, rho = ft_product(live, cards)
    if set(union) != {keep}: raise RangeRefused('ve_retain: unexpected scope %s' % (union,))
    P, e = _rescale(np.asarray(P, dtype=float).reshape([cards[keep]]), e); return FT((keep,), P, e, rho)


def interval_ratio(N, v, Z):
    """exact rational enclosure of N[v] 2^eN / (Z 2^eZ) from the float values and exact rho bounds, or None when it cannot be established:
    the denominator's LOWER endpoint z (1 - rho_Z) must be strictly positive (a positive-mass witness does not make the numerical enclosure's lower endpoint positive);
    a zero numerator is the exact zero only because float zeros are exact zeros; the result always satisfies 0 <= lo <= hi <= 1"""
    if Z.rho >= 1: return None                                                  # denominator enclosure reaches zero: UNRESOLVED (never ZERO_EVIDENCE, never a division)
    n = F(float(N.M.reshape(-1)[v])) * F(2) ** N.e; z = F(float(Z.M)) * F(2) ** Z.e
    if z <= 0: return None
    zlo = z * (1 - Z.rho); zhi = z * (1 + Z.rho)
    if zlo <= 0: return None
    if n == 0: return F(0), F(0)
    if N.rho >= 1: return F(0), F(1)                                            # numerator enclosure reaches zero from above: unresolved but valid
    lo = max(F(0), n * (1 - N.rho) / zhi); hi = min(F(1), n * (1 + N.rho) / zlo)
    if not (F(0) <= lo <= hi <= F(1)): return None
    return lo, hi


def valid_publication(lo, hi, eps):
    """exact acceptance test applied at EVERY publication boundary: 0 <= lo <= hi <= 1 and width <= 2 eps"""
    return isinstance(lo, F) and isinstance(hi, F) and F(0) <= lo <= hi <= F(1) and hi - lo <= 2 * eps


def compact_outward(lo, hi, Q=1 << 52):
    """outward dyadic compaction: L = floor(Q lo) / Q <= lo, H = ceil(Q hi) / Q >= hi, clipped to [0, 1]"""
    L = max(F(0), F(math.floor(lo * Q), Q)); H = min(F(1), F(-((-hi * Q).numerator // (-hi * Q).denominator), Q)); return L, H


def executor_crosscheck(blocks_int, S, order, deadline, cap_bytes, query_variables=None):
    """the existing certified executor (cex/newarm/cex_executor.py) on the discovered SEPARATOR model (exact rational block tables, renumbered) and the discovered elimination order;
    returns dict(status, rows (per separator variable: list of (lo, hi) Fractions) or None, stats subset)"""
    from pgm.algorithms.structural import cex_executor as NCEX
    ren = {v: i for i, v in enumerate(S)}; cards_s = [BLOCK_CARDS[v] for v in S]
    selected = None
    if query_variables is not None:
        if (not isinstance(query_variables, (tuple, list, set, frozenset))
                or any(type(v) is not int or v not in ren for v in query_variables)
                or len(set(query_variables)) != len(query_variables)):
            raise ValueError('invalid macro crosscheck output demand')
        selected = [ren[v] for v in S if v in query_variables]
    model = dict(cards=cards_s, evidence={}, factors=[dict(scope=tuple(ren[v] for v in f.scope), values=[F(int(x)) for x in np.asarray(f.arr, dtype=object).reshape(-1).tolist()]) for f in blocks_int])
    t0 = tnow()
    try:
        if selected is None:
            r = NCEX.execute(model, [ren[v] for v in order], deadline=deadline, cap_bytes=cap_bytes, host_reserved_bytes=NCEX.rss_bytes())
        else:
            r = NCEX.execute(model, [ren[v] for v in order], deadline=deadline, cap_bytes=cap_bytes, host_reserved_bytes=NCEX.rss_bytes(), query_variables=selected)
    except NCEX.Stop as e: return dict(status='STOP:' + str(getattr(e, 'kind', '?')), reason=str(getattr(e, 'reason', e))[:200], wall_s=tnow() - t0)
    except Exception as e: return dict(status='ERROR', reason=repr(e)[:200], wall_s=tnow() - t0)
    return dict(status=r['status'], rows=r.get('intervals'), wall_s=tnow() - t0, max_width=(r.get('stats') or {}).get('max_width_float'), kernel_s=(r.get('stats') or {}).get('kernel_s'))


BLOCK_CARDS = None


def numerical_widening_wmb(blocks, mbp, qrhos, n_sep, maxcard, E_tot):
    """WMB cap chain (NOTE section 11): z_exact <= prod_b g_b (1 + rho_b) [tables]; Hoelder / AM-GM hold for the EXACT power sums of the STORED tables at every level; each stored message is
    within (1 +- rho_float) of the exact power sum of its stored inputs, so prod over messages (1 + rho_float) enters once; the sampler's float rows vs the exact normalized power rows of
    the stored tables (rel_rows); the implemented X vs the analysed X (rho_X). All conversions are domain-checked; a violation refuses the candidate."""
    u = UF
    def logerr(mag): return u * (F(mag) + 1)
    rho_tab = comb(*[b.rho for b in blocks])
    d_cap_rows = F(0); d_impl = F(0); mag_logq = F(0); wi = 1 / W_MIN
    for Rs in mbp.step_ranges:
        if not Rs: mag_logq += F(int(maxcard).bit_length()); continue
        SR = sum(Rs); q1 = len(Rs)
        dL = sum(logerr(R) for R in Rs) + u * (q1 + 1) * (SR + q1); dA = dL * wi + u * (F(SR) * wi + 2)
        rel_p = rel_from_log(dA) + 4 * u; rel_cond = 2 * rel_p + (maxcard - 1) * u
        rel_mix = rel_cond + mbp.max_q * u + (maxcard - 1) * u + 4 * u
        d_cap_rows += log_from_rel(rel_mix)
        d_impl += logerr(901) + logerr(int(maxcard).bit_length() + 1) + u * (mag_logq + 910); mag_logq += 901 + int(maxcard).bit_length() + 1
    rho_msgs = comb(*mbp.rho_steps) if mbp.rho_steps else F(0)
    SRb = sum(b.R for b in blocks); nb = len(blocks); d_z = sum(logerr(b.R) for b in blocks) + u * nb * (SRb + nb)
    d_U = u * mbp.n_scalar * (mbp.n_scalar + int(maxcard).bit_length() + 2) + logerr(1) * mbp.n_scalar
    max_mag = max(SRb + nb, mag_logq, mbp.n_scalar + 2, abs(E_tot)); d_fin = 4 * u * (SRb + nb + mag_logq + mbp.n_scalar + 2 + abs(E_tot))
    d_total = d_z + d_impl + d_U + d_fin; rho_X = rel_from_log(d_total)
    rho_cap = comb(rho_tab, rel_from_log(d_cap_rows), rho_msgs, rho_X)
    if rho_cap > F(1, 2): raise RangeRefused('wmb: certified cap widening %s exceeds the admitted domain' % float(rho_cap))
    rho_f = max([2 * r for r in qrhos] + [F(0)]) + max([b.rho for b in blocks]) + 4 * UF
    law = 4 * n_sep * F(maxcard + 2, 1 << 53); trunc = n_sep * F(1, 1 << 900)
    return dict(rho_X=rho_X, rho_cap=rho_cap, rho_f=rho_f, law=law, trunc=trunc, eps_num=2 * rho_X + rho_f + law + trunc, delta_log_total=d_total, max_log_mag=max_mag, rho_msgs=rho_msgs, d_cap_rows=d_cap_rows)


def _recovery_inventory(live, fns, conv, trace_var, step_of, wanted):
    """Bind full recovery inputs only for blocks with a demanded interior.

    Global block/trace conversion precedes this helper. In a nonempty trace
    its first snapshot contains every source; with no trace, live is the
    source inventory. Thus these conv calls are cache hits, never validation
    that can be skipped. Within each retained block all factors and all
    elimination steps remain necessary, including unrequested variables.
    """
    blockfac = {i: [conv(f) for f in fns if f.facs <= b.facs]
                for i, b in enumerate(live) if any(wanted(x) for x in b.interior)}
    iorder = {i: [trace_var[st] for st in sorted(step_of[u] for u in live[i].interior)]
              for i in blockfac}
    return blockfac, iorder


# ---------------------------------------------------------------- the integrated solve
def solve(model_path, budget, seed=1, table_cap=1 << 18, enum_cap=1 << 16, eps=F(1, 200), delta=F(1, 10 ** 6), mb_cap=1 << 24, construct_share=0.5, batch=1024, check_s=0.5, force_approx=False, schedule='baseline', route='auto', construct_only=False, crosscheck=True, proposal='mb', opt_s=3.0, support_closure=None, evidence_expansion=None, layered_contraction=None, ancestral_response=None, model=None, binding=None, compute_deadline=None, return_deadline=None, requested_queries=None, query_problem=None, recovery_policy='common-core-1', table_policy='legacy', forced_mb_cap=None, forced_full_risk=False, on_local_refusal=None):
    from pgm.runtime.progress import phase, checkpoint
    global BLOCK_CARDS
    phase('block.recognition')
    t_start = tnow(); legacy_deadline = t_start + budget
    anytime_return = compute_deadline is not None or return_deadline is not None
    if any(d is not None and not math.isfinite(d) for d in (compute_deadline, return_deadline)):
        raise ValueError('compute and return deadlines must be finite absolute timestamps')
    return_deadline = min(legacy_deadline, return_deadline) if return_deadline is not None else legacy_deadline
    deadline = min(return_deadline, compute_deadline) if compute_deadline is not None else return_deadline
    if table_policy not in ('legacy', 'adaptive', 'forced'): raise ValueError('unknown table policy')
    table_adaptive = table_policy != 'legacy' and route in ('auto','pac','exact') and proposal == 'mb' and not construct_only
    table_witness = False; recovery_packet = None; continuation_rows = {}; continuation_records = []
    ph = {}; rng = np.random.default_rng(seed); stats = dict(elim_work=0, eliminations=0, query_work=0)
    out = dict(version=VERSION, seed=seed, budget_s=budget, table_cap=table_cap, enum_cap=enum_cap, mb_cap=mb_cap, batch=batch, schedule=schedule, route_requested=route, proposal=proposal, epsilon=str(eps), delta=str(delta), phases_s=ph, mechanism={}, outcome=None, answers=None)
    if anytime_return:
        out['mechanism']['anytime_return'] = dict(compute_deadline_monotonic=deadline,
            return_deadline_monotonic=return_deadline, reserved_return_s=max(0.0, return_deadline-deadline),
            construction_anchor_budget_s=budget,
            policy='separate compute and return deadlines; measured complete-batch/check admission; hard publication guard remains authoritative')
    t0 = tnow()
    if model is None or binding is None: model, binding = BR.core.read_uai(model_path)          # the parse / infer seam (consolidation step 1): a caller holding the validated model passes it with its binding; the path stays the record
    cards = model['cards']; n = len(cards); ev = model.get('evidence', {}); out['binding'] = binding; ph['read'] = tnow() - t0
    if recovery_policy not in ('common-core-1', 'legacy'):
        raise ValueError('unknown internal recovery policy')
    if query_problem is not None:
        from pgm.algorithms.block import recovery_plan as RP
        RP.check_query_contract(query_problem, model, binding, requested_queries, eps, seed)
    queries_orig = [(x, v) for x in range(n) if x not in ev for v in range(cards[x])]; K_orig = len(queries_orig); out['K'] = K_orig
    # A predeclared query chooses response work, never a smaller probability
    # model. Recover all states of each selected variable so simplex geometry
    # and coordinate-wise simultaneous certificates retain their usual meaning.
    target_orig = None if requested_queries is None else {int(x) for x, _ in requested_queries if x not in ev}
    if target_orig == {x for x, _ in queries_orig}: target_orig = None
    cards_orig, ev_orig = cards, ev; model_orig = model; closure = None; ans = {}; pending = {}; failed = []        # the closure returns a NEW reduced model; the original object stays intact for the original-bound constructors
    # ---- SIGNED EVIDENCE EXPANSION, step 1 (round 19): recognise the family on the ORIGINAL model before closure; the checked plan is immutable (closure may rewrite the model)
    if evidence_expansion is None: evidence_expansion = EVIDENCE_EXPANSION_DEFAULT
    se_plan = None; se_rec = dict(status='DISABLED')
    se_queries = queries_orig if target_orig is None else [q for q in queries_orig if q[0] in target_orig]
    if evidence_expansion and route in ('auto', 'exact') and not force_approx and not construct_only:
        t0 = tnow()
        try: se_plan = SE.recognize(model, se_queries, binding, min(deadline, t0 + EVIDENCE_RECOGNITION_S)); se_rec = dict(status='RECOGNIZED', recognition_s=se_plan.recognition_s, **SE.estimate(se_plan, K_orig))
        except SE.NotApplicable as e: se_rec = dict(status='NOT_APPLICABLE: ' + str(e)[:160], recognition_s=tnow() - t0)
        except SE.RecognitionRefused as e: se_rec = dict(status='RECOGNITION_REFUSED: ' + str(e)[:160], recognition_s=tnow() - t0)
        ph['evidence_recognition'] = tnow() - t0
    elif evidence_expansion: se_rec = dict(status='SKIPPED: route %s / force_approx %s / construct_only %s' % (route, force_approx, construct_only))
    out['mechanism']['evidence_expansion'] = se_rec
    # ---- CERTIFIED LAYERED CONTRACTION, step 1 (round 20): recognise local blocks joined by matching binary channels on the ORIGINAL (evidence-restricted) model before closure; the plan is a
    # complete elimination order with a volume certificate; only when no signed plan was recognised (the signed route is the established first choice for its family)
    # The established layered route retains its pre-round-22 admission budget. The new optional constructor runs only after it declines.
    if ancestral_response is None: ancestral_response = ANCESTRAL_RESPONSE_DEFAULT
    ar_eligible = ancestral_response and se_plan is None and route in ('auto', 'exact') and not force_approx and not construct_only
    ar_plan = None; ar_rec = dict(status='DEFERRED: established layered route has precedence' if ar_eligible else 'DISABLED' if not ancestral_response else 'SKIPPED: signed plan / route / force_approx / construct_only')
    out['mechanism']['ancestral_response'] = ar_rec
    if layered_contraction is None: layered_contraction = LAYERED_CONTRACTION_DEFAULT
    lc_plan = None; lc_rec = dict(status='DISABLED')
    if layered_contraction and se_plan is None and route in ('auto', 'exact') and not force_approx and not construct_only:
        t0 = tnow()
        try: lc_plan = LC.recognize(model, min(deadline, t0 + LAYERED_RECOGNITION_S), binding); lc_rec = dict(status='RECOGNIZED', recognition_s=lc_plan.recognition_s, structure=lc_plan.structure, volume=lc_plan.volume, volume_recognition=lc_plan.volume_recognition)
        except LC.NotApplicable as e: lc_rec = dict(status='NOT_APPLICABLE: ' + str(e)[:200], recognition_s=tnow() - t0)
        except LC.RecognitionRefused as e: lc_rec = dict(status='RECOGNITION_REFUSED: ' + str(e)[:200], recognition_s=tnow() - t0)
        ph['layered_recognition'] = tnow() - t0
    elif layered_contraction: lc_rec = dict(status='SKIPPED: signed plan %s / route %s / force_approx %s / construct_only %s' % (se_plan is not None, route, force_approx, construct_only))
    out['mechanism']['layered_contraction'] = lc_rec
    # ---- EXACT SUPPORT CLOSURE (round 18): optional, bounded, BEFORE integerization and any partition / memory plan; the original model is kept on a typed refusal
    if support_closure is None: support_closure = SUPPORT_CLOSURE_DEFAULT
    if support_closure:
        t0 = tnow()
        try:
            cl = SC.compile_closure(model, min(deadline, t0 + SUPPORT_CLOSURE_SHARE_S), SUPPORT_CLOSURE_BYTE_CEILING); out['mechanism']['support_closure'] = cl['stats']      # the allowance runs from the closure's own start (v2.10 anchored it at worker start, so a slow read consumed it)
            if not cl['identity']: closure = cl; model = cl['reduced_model']; cards = model['cards']; n = len(cards); ev = {}
        except SC.ZeroEvidence as e:
            out['mechanism']['support_closure'] = dict(status='ZERO_EVIDENCE: ' + str(e)[:160], seconds=tnow() - t0); ph['support_closure'] = tnow() - t0
            out['outcome'] = 'ZERO_EVIDENCE'; out['positive_mass_witness'] = None; return BR.finish(out, t_start, queries_orig, {}, [])
        except SC.ClosureRefused as e: out['mechanism']['support_closure'] = dict(status='SKIPPED: ' + str(e)[:160], seconds=tnow() - t0)
        ph['support_closure'] = tnow() - t0
    else: out['mechanism']['support_closure'] = dict(status='DISABLED')
    queries = [(x, v) for x in range(n) if x not in ev for v in range(cards[x])]; K = len(queries); qix = {q: j for j, q in enumerate(queries)}; out['effective_K'] = K
    target_variables = target_orig
    if target_orig is not None:
        if closure is not None:
            target_variables = {closure['rid'][closure['decoders'][x][0]] for x in target_orig if closure['decoders'][x][0] is not None}
        out['mechanism']['query_scope'] = dict(original_variables=sorted(target_orig), effective_variables=sorted(target_variables),
            original_inventory_coordinates=K_orig, effective_inventory_coordinates=K,
            recovery_coordinates=sum(cards[x] for x in target_variables),
            policy='full-state recovery for predeclared target variables; global normalizer and positive-mass witness unchanged')
    def wanted(x): return target_variables is None or x in target_variables
    def publish(j, lo, hi, point, g):
        if not table_adaptive or j not in ans: ans[j] = dict(lo=lo, hi=hi, point=point, guarantee=g)
    def checkpoint_rows(witness):
        if not witness:return
        current=dict(ans);current.update(pending)
        if closure is not None:
            current,_=SC.decode_rows(closure,cards_orig,ev_orig,queries_orig,qix,current,[],True)
        rows=[dict(var=queries_orig[j][0],state=queries_orig[j][1],**row) for j,row in current.items()]
        checkpoint(dict(answers=rows,binding=binding,positive_mass_witness=True,outcome='PARTIAL'))
    def finish_(oc, witness=None):
        if table_witness: witness = True
        out['outcome'] = oc
        if witness: ans.update(pending)
        out['positive_mass_witness'] = witness
        if closure is None: res = BR.finish(out, t_start, queries, ans, failed)
        else:                                                                                   # decode every ORIGINAL requested coordinate (the denominator stays K_orig)
            t1 = tnow(); ans_o, failed_o = SC.decode_rows(closure, cards_orig, ev_orig, queries_orig, qix, ans, failed, witness); ph['decode_original_queries'] = tnow() - t1
            if 'Z' in out: out['Z_reduced'] = out['Z']; out['Z'] = str(F(out['Z']) * closure['scalar'])
            out['effective_published'] = len(ans); res = BR.finish(out, t_start, queries_orig, ans_o, failed_o)
        if continuation_rows:
            res['answers'] = [continuation_rows.get((r.get('var', r.get('variable')), r['state']), r)
                              for r in res['answers']]
            res['published'] = sum(r['guarantee'] != 'NOT_PUBLISHED' for r in res['answers'])
            res['mechanism']['local_continuations'] = continuation_records
            res['positive_mass_witness'] = True
        res['K'] = K_orig
        gs = {r['guarantee'] for r in res.get('answers') or []}
        if gs and gs <= {'EXACT', 'DETERMINISTIC'}: res['guarantee'] = 'DETERMINISTIC' if 'DETERMINISTIC' in gs else 'EXACT'
        elif gs and 'NOT_PUBLISHED' not in gs: res['guarantee'] = 'PAC'
        if anytime_return:
            # One diagnostic commitment to ORIGINAL coordinates after decoding,
            # before the worker's normalization and authoritative commit sample.
            # This is not a durable on-kill checkpoint or a new publication rule.
            retained = sorted([[r.get('var', r.get('variable')), r['state']]
                               for r in res.get('answers') or [] if r['guarantee'] != 'NOT_PUBLISHED'])
            res['mechanism']['anytime_return'].update(retained_checkpoint_coordinates=retained,
                retained_checkpoint_count=len(retained),
                retained_checkpoint_coordinates_sha256=hashlib.sha256(json.dumps(retained, separators=(',', ':')).encode()).hexdigest())
        return res
    def finish_expansion_(masses):
        """the ORIGINAL-bound signed plan's finalizer: the masses refer to the original model and original queries, so the closure decoder and scalar are NOT applied (a type boundary, not a label)"""
        exact_requested = query_problem is not None and query_problem.mode == 'exact'
        grid = max(40, (eps.denominator // eps.numerator).bit_length())
        selected_rows = SE.dyadic_rows(masses, se_queries, grid_log2=grid,
                                      deadline=return_deadline, exact=exact_requested)
        original_index = {q: j for j, q in enumerate(queries_orig)}
        rows = {original_index[se_queries[j]]: row for j, row in selected_rows.items()}
        for j, r_ in rows.items():
            if (j & 255) == 0 and tnow() >= return_deadline: raise SE.DeadlineRefused('deadline while validating original answers (nothing published)')
            if not (valid_publication(r_['lo'], r_['hi'], eps) and r_['lo'] <= r_['point'] <= r_['hi']): raise AssertionError('evidence-expansion row %d fails the exact acceptance test' % j)
        out['Z'] = str(F(masses.Znum, masses.D)); out['outcome'] = 'COMPLETE'; out['positive_mass_witness'] = True; out['mechanism']['route'] = 'signed_evidence_expansion'
        res = BR.finish(out, t_start, queries_orig, rows, []); res['K'] = K_orig; res['guarantee'] = 'EXACT' if all(r_['guarantee'] == 'EXACT' for r_ in rows.values()) else 'DETERMINISTIC'
        if tnow() >= return_deadline: raise SE.DeadlineRefused('deadline after finalizing original answers (nothing published)')
        return res
    # ---- SIGNED EVIDENCE EXPANSION, step 2: execute the checked original-bound plan immediately after closure, under the remaining global deadline and the memory policy's headroom
    if se_plan is not None:
        t0 = tnow(); rss_now = SE.rss_bytes_now(); budget_ws = max(0, min(EVIDENCE_WORKSPACE_BUDGET, USABLE_BYTES - rss_now))          # joint headroom in BYTES on this platform (current RSS; ru_maxrss is KiB on Linux)
        try:
            masses = SE.execute(se_plan, deadline, budget_ws, n_queries=K_orig); ph['evidence_expansion'] = tnow() - t0
            se_rec.update(status='APPLIED', workspace_budget_bytes=budget_ws, rss_at_admission_bytes=rss_now, **masses.stats); t1 = tnow(); res = finish_expansion_(masses); ph['evidence_output'] = tnow() - t1; return res
        except SE.ZeroEvidence as e:
            ph['evidence_expansion'] = tnow() - t0; se_rec.update(status='ZERO_EVIDENCE: ' + str(e)); out['outcome'] = 'ZERO_EVIDENCE'; out['positive_mass_witness'] = False; out['mechanism']['route'] = 'signed_evidence_expansion'
            return BR.finish(out, t_start, queries_orig, {}, [])                                      # exact Znum = 0: no normalised publication, including fixed-state rows
        except (SE.ResourceRefused, SE.DeadlineRefused) as e:
            ph['evidence_expansion'] = tnow() - t0; se_rec.update(status=('RESOURCE_REFUSED: ' if isinstance(e, SE.ResourceRefused) else 'DEADLINE_REFUSED: ') + str(e)[:160], workspace_budget_bytes=budget_ws)   # typed; state released; the existing route continues with the remaining budget
            masses = None
            if tnow() >= deadline: out['deadline_phase'] = 'evidence_expansion'; out['positive_mass_witness'] = None; out['outcome'] = 'DEADLINE'; return BR.finish(out, t_start, queries_orig, {}, [])   # global budget exhausted: the established deadline outcome, no fallback work
        except SE.InvariantFailure as e:
            ph['evidence_expansion'] = tnow() - t0; se_rec.update(status='INVARIANT_FAILURE: ' + str(e)[:160]); out['error'] = 'evidence expansion invariant failure: ' + str(e); out['outcome'] = 'CERTIFICATE_DEFECT'; out['positive_mass_witness'] = None
            return BR.finish(out, t_start, queries_orig, {}, [])                                      # an implementation defect to investigate, never hidden behind the fallback
        se_plan = None
    # ---- CERTIFIED LAYERED CONTRACTION, step 2: execute the checked order on the ORIGINAL model through the existing certified executor, right after closure, under the remaining global deadline
    # and a forecast admitted against the memory policy's headroom; every row is the executor's enclosure, compacted outward on the 2^-52 grid; Z is an ENCLOSURE (never an exact point)
    if lc_plan is not None:
        t0 = tnow(); rss_now = SE.rss_bytes_now(); budget_b = max(0, min(LAYERED_BYTE_CAP, USABLE_BYTES - rss_now)); fc = LC.forecast(lc_plan, deadline - t0); lc_rec.update(forecast=fc, byte_budget=budget_b, rss_at_admission_bytes=rss_now)
        try:
            if fc['forecast_bytes'] > budget_b: raise LC.ResourceRefused('forecast live state %d B > budget %d B' % (fc['forecast_bytes'], budget_b))
            if fc['forecast_kernel_s'] > fc['remaining_s']: raise LC.ResourceRefused('forecast kernel time %.1f s > remaining %.1f s' % (fc['forecast_kernel_s'], fc['remaining_s']))
            R = LC.execute(lc_plan, model_orig, deadline, USABLE_BYTES, rss_now); ph['layered_execution'] = tnow() - t0; t1 = tnow()     # the plan is bound to the ORIGINAL model (the closure's reduced model is a different object)
            rows = {}; n_exact = 0; trivial = set(lc_plan.singletons) | set(lc_plan.factorless)
            for j, (x, v) in enumerate(queries_orig):
                if (j & 255) == 255 and tnow() >= return_deadline: raise LC.ExecutorRefused('DEADLINE', 'deadline while compacting the original rows (nothing published)')
                lo, hi = R.intervals[x][v]; pt = R.points[x][v]
                if x in trivial:                                                                       # one-state / factorless variables: EXACTLY 1 / uniform by definition; the executor's enclosure must agree
                    ex = F(1, cards_orig[x])
                    if not (lo <= ex <= hi): raise AssertionError('layered row %d: trivial exact value outside the executor enclosure' % j)
                    lo = hi = pt = ex
                if lo == hi: L, H = lo, hi; g = 'EXACT'
                else:
                    L, H = compact_outward(lo, hi); g = 'DETERMINISTIC'
                    if not (L <= lo and H >= hi): raise AssertionError('layered row %d: compaction does not enclose' % j)
                if not (valid_publication(L, H, eps) and L <= pt <= H): raise AssertionError('layered row %d fails the exact acceptance test' % j)
                rows[j] = dict(lo=L, hi=H, point=pt, guarantee=g); n_exact += g == 'EXACT'
            st = R.stats
            lc_rec.update(status='APPLIED', executor=dict(build_s=st.get('build_s'), lowering_s=st.get('lowering_s'), kernel_s=st.get('kernel_s'), enclosure_s=st.get('enclosure_s'), max_label_K=st.get('max_label_K'), Z_label=R.Z_label, max_width=st.get('max_width_float'), kernel_peak_logical_bytes=(st.get('counters') or {}).get('peak_logical_bytes'), forward_rows=(st.get('counters') or {}).get('forward_rows'), reverse_rows=(st.get('counters') or {}).get('reverse_rows'), max_live_message_entries=(st.get('counters') or {}).get('max_live_message_entries'), sources_dense=st.get('sources_dense'), sources_sparse=st.get('sources_sparse'), scalar_factors_cancelled=st.get('scalar_factors_cancelled'), host_budget_peak_bytes=st.get('host_budget_peak_bytes')), certificate=R.certificate, exact_rows=n_exact, deterministic_rows=len(rows) - n_exact)
            out['Z_enclosure'] = dict(lo=str(R.Z_lo), hi=str(R.Z_hi), point_binary64_derived=str(R.Z_point), label_K=R.Z_label, note='[Zhat (1 - K u), Zhat / (1 - K u)] from the kernel normalizer triple x the cancelled scalars; NOT an exact rational Z')
            out['Z_log2'] = lg(R.Z_point); out['outcome'] = 'COMPLETE'; out['positive_mass_witness'] = True; out['mechanism']['route'] = 'layered_contraction'
            res = BR.finish(out, t_start, queries_orig, rows, []); res['K'] = K_orig; res['guarantee'] = 'EXACT' if n_exact == len(rows) else 'DETERMINISTIC'; ph['layered_output'] = tnow() - t1
            if tnow() >= return_deadline: raise LC.ExecutorRefused('DEADLINE', 'deadline after finalizing the original rows (nothing published)')
            return res
        except LC.ZeroEvidence as e:
            ph['layered_execution'] = tnow() - t0; lc_rec.update(status='ZERO_EVIDENCE: ' + str(e)[:160]); out['outcome'] = 'ZERO_EVIDENCE'; out['positive_mass_witness'] = False; out['mechanism']['route'] = 'layered_contraction'
            return BR.finish(out, t_start, queries_orig, {}, [])
        except (LC.ResourceRefused, LC.ExecutorRefused) as e:
            ph['layered_execution'] = tnow() - t0; lc_rec.update(status=('RESOURCE_REFUSED: ' if isinstance(e, LC.ResourceRefused) else 'EXECUTOR_REFUSED ') + str(e)[:200]); R = None; rows = None   # typed; state released; the existing route continues
            if tnow() >= deadline: out['deadline_phase'] = 'layered_contraction'; out['positive_mass_witness'] = None; out['outcome'] = 'DEADLINE'; return BR.finish(out, t_start, queries_orig, {}, [])
        except AssertionError as e:
            ph['layered_execution'] = tnow() - t0; lc_rec.update(status='CERTIFICATE_DEFECT: ' + str(e)[:160]); out['error'] = 'layered contraction: ' + str(e); out['outcome'] = 'CERTIFICATE_DEFECT'; out['positive_mass_witness'] = None
            return BR.finish(out, t_start, queries_orig, {}, [])
        lc_plan = None
    # ---- NORMALIZED ANCESTRAL RESPONSES, step 1 (round 22): recognise + construct on the ORIGINAL model only after the established layered route has declined; admit its physical forecast
    # under the actual remaining deadline. The closure may already have rewritten model, so this route binds explicitly to model_orig.
    if ar_eligible:
        if tnow() >= deadline:
            ar_rec.update(status='DEADLINE_REFUSED: before ancestral recognition')
            out['deadline_phase'] = 'ancestral_recognition'; out['positive_mass_witness'] = None; out['outcome'] = 'DEADLINE'
            return BR.finish(out, t_start, queries_orig, {}, [])
        t0 = tnow()
        try:
            if target_orig is None:
                ar_plan = AR.recognize(model_orig, deadline, binding, construction_s=ANCESTRAL_CONSTRUCTION_S)
            else:
                ar_plan = AR.recognize(model_orig, deadline, binding, construction_s=ANCESTRAL_CONSTRUCTION_S,
                    query_variables=target_orig, query_fingerprint=query_problem.fingerprint if query_problem is not None else None)
            rss_now = SE.rss_bytes_now(); budget_b = max(0, min(ANCESTRAL_BYTE_CAP, USABLE_BYTES - rss_now))
            fc = (AR.forecast(ar_plan, deadline - tnow(), K_orig) if target_orig is None else
                  AR.forecast(ar_plan, deadline - tnow()))
            ar_rec = dict(status='RECOGNIZED', recognition_s=ar_plan.recognition_s, structure=ar_plan.structure, volume=ar_plan.volume, forecast=fc, byte_budget=budget_b, rss_at_admission_bytes=rss_now)
            if fc['forecast_bytes'] > budget_b: raise AR.ResourceRefused('forecast live state %d B > budget %d B' % (fc['forecast_bytes'], budget_b))
            if fc['forecast_kernel_s'] > fc['remaining_s']: raise AR.ResourceRefused('forecast kernel time %.1f s > remaining %.1f s' % (fc['forecast_kernel_s'], fc['remaining_s']))
        except AR.NotApplicable as e: ar_plan = None; ar_rec = dict(status='NOT_APPLICABLE: ' + str(e)[:200], recognition_s=tnow() - t0)
        except (AR.RecognitionRefused, LC.RecognitionRefused) as e: ar_plan = None; ar_rec = dict(status='RECOGNITION_REFUSED: ' + str(e)[:200], recognition_s=tnow() - t0)
        except AR.ResourceRefused as e: ar_plan = None; ar_rec.update(status='RESOURCE_REFUSED: ' + str(e)[:200], recognition_s=tnow() - t0)
        except AR.ZeroMass as e: ar_plan = None; ar_rec = dict(status='ZERO_MASS_REFUSED: ' + str(e)[:200] + ' (the existing route establishes zero evidence exactly)', recognition_s=tnow() - t0)
        ph['ancestral_recognition'] = tnow() - t0
    out['mechanism']['ancestral_response'] = ar_rec
    # A local construction refusal may fall back; an exhausted global contract may not start another phase.
    if ar_eligible and tnow() >= deadline:
        out['deadline_phase'] = 'ancestral_recognition'; out['positive_mass_witness'] = None; out['outcome'] = 'DEADLINE'
        return BR.finish(out, t_start, queries_orig, {}, [])
    # ---- NORMALIZED ANCESTRAL RESPONSES, step 2: the admitted augmented core through the UNCHANGED executor (layered_contraction.execute primitives), then the exact signed affine decode of every
    # ORIGINAL coordinate; bound to the original model (the closure's scalar and decoder are NOT applied); Z = executor enclosure x cancelled scalars (the erasure scalar is one of them)
    if ar_plan is not None:
        t0 = tnow(); rss_now = SE.rss_bytes_now()
        try:
            expected_targets = None if target_orig is None else tuple(sorted(target_orig))
            expected_query_fingerprint = query_problem.fingerprint if query_problem is not None else None
            if (ar_plan.binding != binding or getattr(ar_plan, 'requested_variables', None) != expected_targets
                    or (expected_targets is not None and ar_plan.query_fingerprint != expected_query_fingerprint)):
                raise AssertionError('ancestral source/query context mismatch')
            R = LC.execute(ar_plan, ar_plan.aug, deadline, USABLE_BYTES, rss_now); ph['ancestral_execution'] = tnow() - t0; t1 = tnow()
            dec, policies = AR.decode(ar_plan, R, eps, return_deadline); rows = {}; n_exact = 0
            wanted_orig = getattr(ar_plan, 'requested_variables', None)
            selected = None if wanted_orig is None else frozenset(wanted_orig)
            expected_count = len(cards_orig) - len(ev_orig) if wanted_orig is None else len(wanted_orig)
            if len(dec) != expected_count: raise AssertionError('ancestral requested original coverage mismatch')
            for j, (x, v) in enumerate(queries_orig):
                if (j & 255) == 255 and tnow() >= return_deadline: raise AR.DeadlineRefused('deadline while publishing the original rows (nothing published)')
                if selected is not None and x not in selected: continue
                if x not in dec or len(dec[x]) != cards_orig[x]: raise AssertionError('ancestral requested original coverage mismatch')
                L, H, pt = dec[x][v]; g = 'EXACT' if L == H else 'DETERMINISTIC'
                if not (valid_publication(L, H, eps) and L <= pt <= H and max(pt - L, H - pt) <= eps): raise AssertionError('ancestral row %d fails the exact acceptance test' % j)
                rows[j] = dict(lo=L, hi=H, point=pt, guarantee=g); n_exact += g == 'EXACT'
            st = R.stats
            ar_rec.update(status='APPLIED', executor=dict(build_s=st.get('build_s'), lowering_s=st.get('lowering_s'), kernel_s=st.get('kernel_s'), enclosure_s=st.get('enclosure_s'), max_label_K=st.get('max_label_K'), Z_label=R.Z_label, max_core_width=st.get('max_width_float'), kernel_peak_logical_bytes=(st.get('counters') or {}).get('peak_logical_bytes'), forward_rows=(st.get('counters') or {}).get('forward_rows'), reverse_rows=(st.get('counters') or {}).get('reverse_rows'), multiplications=(st.get('counters') or {}).get('multiplications'), additions=(st.get('counters') or {}).get('additions'), max_live_message_entries=(st.get('counters') or {}).get('max_live_message_entries'), scalar_factors_cancelled=st.get('scalar_factors_cancelled'), host_budget_peak_bytes=st.get('host_budget_peak_bytes')), certificate=dict(R.certificate, derived_plan=dict(retained_original_variables=len(ar_plan.retained), removed_alleles=len(ar_plan.removed_alleles), removed_selectors=len(ar_plan.removed_selectors), query_auxiliaries=len(ar_plan.qvar), erasure_scalar_bits=ar_plan.structure['scalar_bits'], decode='exact signed affine interval arithmetic over the executor enclosures; [0,1] intersection; outward 2^-52 compaction; points in the epsilon-safe J intervals when feasible')), point_policies=policies, exact_rows=n_exact, deterministic_rows=len(rows) - n_exact, max_original_width=float(max(r_['hi'] - r_['lo'] for r_ in rows.values())) if rows else None)
            out['Z_enclosure'] = dict(lo=str(R.Z_lo), hi=str(R.Z_hi), point_binary64_derived=str(R.Z_point), label_K=R.Z_label, note='[Zhat (1 - K u), Zhat / (1 - K u)] from the kernel normalizer triple x the cancelled scalars (the exact erasure scalar included once); NOT an exact rational Z')
            if wanted_orig is not None:
                ar_rec['certificate']['derived_plan']['query_demand'] = ar_plan.structure['query_demand']
            elif expected_query_fingerprint is not None:
                ar_rec['certificate']['derived_plan']['query_problem_sha256'] = expected_query_fingerprint
            out['Z_log2'] = lg(R.Z_point); out['outcome'] = 'COMPLETE' if len(rows) == K_orig else 'PARTIAL'; out['positive_mass_witness'] = True; out['mechanism']['route'] = 'ancestral_response'
            res = BR.finish(out, t_start, queries_orig, rows, []); res['K'] = K_orig
            if len(rows) == K_orig: res['guarantee'] = 'EXACT' if n_exact == len(rows) else 'DETERMINISTIC'
            ph['ancestral_output'] = tnow() - t1
            if tnow() >= return_deadline: raise AR.DeadlineRefused('deadline after finalizing the original rows (nothing published)')
            return res
        except LC.ZeroEvidence as e:
            ph['ancestral_execution'] = tnow() - t0; ar_rec.update(status='ZERO_EVIDENCE: ' + str(e)[:160]); out['outcome'] = 'ZERO_EVIDENCE'; out['positive_mass_witness'] = False; out['mechanism']['route'] = 'ancestral_response'
            return BR.finish(out, t_start, queries_orig, {}, [])
        except (LC.ExecutorRefused, AR.DeadlineRefused) as e:
            ph['ancestral_execution'] = tnow() - t0; ar_rec.update(status=('EXECUTOR_REFUSED ' if isinstance(e, LC.ExecutorRefused) else 'DEADLINE_REFUSED: ') + str(e)[:200]); R = None; rows = None   # typed; state released; the existing route continues
            if tnow() >= deadline: out['deadline_phase'] = 'ancestral_response'; out['positive_mass_witness'] = None; out['outcome'] = 'DEADLINE'; return BR.finish(out, t_start, queries_orig, {}, [])
        except AssertionError as e:
            ph['ancestral_execution'] = tnow() - t0; ar_rec.update(status='CERTIFICATE_DEFECT: ' + str(e)[:160]); out['error'] = 'ancestral response: ' + str(e); out['outcome'] = 'CERTIFICATE_DEFECT'; out['positive_mass_witness'] = None
            return BR.finish(out, t_start, queries_orig, {}, [])
        ar_plan = None
    recovery_attempts = []; blockQ = []; Q = None
    try:
        phase('block.integerize')
        t0 = tnow(); fns, const, scale, mult, factorless = BR.integerize(model); ph['integerize'] = tnow() - t0
        if const == 0: return finish_('ZERO_EVIDENCE')
        for x in factorless:
            for v in range(cards[x]): pending[qix[(x, v)]] = dict(lo=F(1, cards[x]), hi=F(1, cards[x]), point=F(1, cards[x]), guarantee='EXACT')
        cdead = deadline if table_adaptive else min(deadline, t_start + construct_share * budget)
        t0 = tnow(); trace = []; order = []
        def local_construction_limit(exc, phase, source_phase):
            now = tnow()
            # Only these two calls use this local construction cutoff. An
            # unknown phase, an early exception, or hard expiry is terminal.
            # Pending exact rows have no global mass witness and stay withheld.
            if str(exc) != source_phase or not (cdead <= now < deadline) or ans:
                raise exc
            out['mechanism']['local_construction_limit'] = dict(
                phase=phase, source_phase=source_phase,
                construction_deadline_offset_s=cdead - t_start,
                remaining_outer_s=max(0.0, deadline - now),
                scope='block construction; no numerical answer committed')
            return finish_('LOCAL_CONSTRUCTION_LIMIT')
        phase('block.contraction')
        try: live = BR.contract(fns, cards, table_cap, cdead, stats, trace, order)
        except Deadline as e: return local_construction_limit(e, 'contract', 'contract')
        finally: ph['contract'] = tnow() - t0
        step_of = {v: i for i, (v, _) in enumerate(trace)}
        const_fns = [f for f in live if not f.scope]; live = [f for f in live if f.scope]
        for f in const_fns: const *= int(f.arr)
        if const == 0: return finish_('ZERO_EVIDENCE')
        S = sorted({v for f in live for v in f.scope}); out['mechanism'].update(blocks=len(live), separator_vars=len(S), eliminated_vars=len(order), elim_work=stats['elim_work'], const_blocks=len(const_fns), factorless=len(factorless), N_S_log2=float(sum(log2(cards[v]) for v in S)))
        for b in const_fns:
            gb = int(b.arr)
            if gb == 0: continue
            bl = BR.Block(0, b, cards)
            for x in b.interior:
                if not wanted(x): continue
                try: r = BR.recover_query_table(bl, x, cards, table_cap * cards[x], trace, step_of, cdead, stats)
                except Deadline as e: return local_construction_limit(e, 'constant_block_recovery', 'recover')
                if r is None: failed.append(x); continue
                for v in range(cards[x]): val = F(int(r[v]), gb); pending[qix[(x, v)]] = dict(lo=val, hi=val, point=val, guarantee='EXACT')
        if not live: out['Z'] = str(F(const * mult, scale)); return finish_('EXACT' if len(pending) == K else 'PARTIAL_EXACT', witness=True)     # fully contracted: Z = the product of the constant blocks x the factorless multiplicity / the integerization scale
        if target_variables is not None and not target_variables.intersection(set(S).union(*(set(b.interior) for b in live))):
            # Fixed/factorless requested coordinates still need a witness for
            # EVERY remaining component. Retain the established global route
            # instead of turning an empty response family into a mass proof.
            target_variables = None
            out['mechanism']['query_scope']['fallback'] = 'global recovery retained to establish positive mass for fixed/factorless targets'
        N_S = prod(cards[v] for v in S)
        if N_S <= enum_cap and not force_approx:
            blocks_i = [BR.Block(i, f, cards) for i, f in enumerate(live)]; fac_fns = {next(iter(f.facs)): f for f in fns}
            for b in blocks_i:
                tabs = []
                for x in b.interior:
                    if not wanted(x): continue
                    r = BR.recover_query_table(b, x, cards, table_cap * cards[x], trace, step_of, cdead, stats)
                    if r is None: failed.append(x); continue
                    tabs.append((x, r))
                b.set_queries(tabs, cards)
            inter = {x for b in blocks_i for x in b.interior if x not in set(failed)}; sq = [(x, v) for (x, v) in queries if wanted(x) and (x in set(S) or x in inter)]; qmap = {q: qix[q] for q in sq}
            sep = BR.Separator(blocks_i, cards, S, sq, 'block', fac_fns, deadline); t0 = tnow(); sep.close(next(iter(sep.open))); ph['enumerate'] = tnow() - t0; Z = sep.mass
            if Z == 0: return finish_('ZERO_EVIDENCE')
            for j, q in enumerate(sq): r = F(int(sep.num[j]), Z); publish(qmap[q], r, r, r, 'EXACT')
            out['Z'] = str(F(Z * const * mult, scale)); return finish_('EXACT' if len(ans) + len(pending) == K else 'PARTIAL_EXACT', witness=True)
        # ---- float representation of the blocks and the elimination trace (needed by both routes)
        phase('block.float_conversion')
        t0 = tnow()
        try:
            cache = {}
            def conv(f):
                if id(f) not in cache: cache[id(f)] = ft_from_int(f, cards)
                return cache[id(f)]
            blocks = [conv(f) for f in live]; trace_var = {}; trace_ft = []
            # Plans borrow immutable reference containers; FT values still undergo
            # their complete binding/revalidation checks on every use.
            for st, (v, snap) in enumerate(trace): trace_var[st] = v; trace_ft.append(tuple(map(conv, snap)))
        except RangeRefused as e: out['refusal'] = str(e); return finish_('NUMERIC_RANGE_REFUSED')
        ph['float_convert'] = tnow() - t0; pos = {v: i for i, v in enumerate(S)}; sep_q = [(x, v) for (x, v) in queries if x in pos and wanted(x)]
        base_bytes = sum(f.M.nbytes for f in cache.values()) + sum(f.arr.size * 48 for f in fns) + PROCESS_HEADROOM_BYTES          # live FTs + integer factors + process overhead / numpy headroom
        # ---- MEMORY POLICY (one process-wide plan before any large array): usable ceiling 2.5 GiB of the 3 GiB contract
        from pgm.planning.table_sizes import TableChooser, TableInstruction
        prepared_base_bytes=base_bytes
        table_problem=(query_problem.fingerprint if query_problem is not None else
                       hashlib.sha256(repr((binding,requested_queries,str(eps),seed)).encode()).hexdigest())
        chooser=None
        phase('block.table_planning')
        if table_adaptive:
            chooser=TableChooser(scopes=[b.scope for b in blocks],cards=cards,maximum=mb_cap,
                ladder=CAP_LADDER,delta=delta,problem=table_problem,base_bytes=base_bytes,
                usable_bytes=USABLE_BYTES,recovery_bytes=RECOVERY_BYTE_BUDGET,batch_bytes=BATCH_BUDGET,
                compile_program=mb_plan,clock=tnow,deadline=deadline,
                forced_cap=forced_mb_cap if table_policy=='forced' else None,full_risk=forced_full_risk,
                exact_targets=(tuple(sorted({v for v,_ in sep_q}))
                    if route in ('auto','exact') and not crosscheck
                    and all(q[0] in pos for q in queries if wanted(q[0])) else None),
                exact_tile_bytes=TILE_BUDGET,exact_headroom_bytes=64<<20,
                sampling_permitted=route!='exact' and delta>0)
            out['mechanism']['table_adaptation']=chooser.log
            instruction=chooser.first()
            if instruction is None:
                return finish_('MEMORY_POLICY_REFUSED' if chooser.sampling_permitted else 'EXACT_ROUTE_UNAVAILABLE')
        else:instruction=None
        common_phases=dict(ph);stage_phase_totals={}
        outer_deadline=deadline
        def execute_table_stage(instruction, stage_deadline, challenger=False):
            nonlocal failed, table_witness, recovery_packet
            global BLOCK_CARDS
            deadline=stage_deadline;stage_pause=None
            retained_incumbent=(instruction.record.get('retained_incumbent_bytes',0) if instruction is not None else 0)
            retained_recovery=(recovery_packet['plan'].retained_bytes if recovery_packet is not None else 0)
            base_bytes=prepared_base_bytes+retained_recovery;stage_delta=delta;stage_start=tnow()
            stage_record=chooser.stages[-1] if chooser is not None else None
            if chooser is not None:ph.clear();ph.update(common_phases)
            recovery_attempts=[];blockQ=[];Q=None;artifact=None
            try:
                USABLE = USABLE_BYTES-retained_incumbent
                if instruction is None:
                    cap_used, plan, tried = memory_plan([b.scope for b in blocks], cards, mb_cap, base_bytes, deadline, cdead)
                else:
                    instruction.verify(table_problem,retained_recovery,retained_incumbent)
                    cap_used,plan=instruction.cap,instruction.memory
                    tried=[dict(cap=cap_used,fits=True,fits_memory=True,fits_time=None,
                                forecast_s=None,reason='shared table instruction')]
                    stage_delta=instruction.risk
                out['mechanism'].update(memory_policy=dict(usable_bytes=USABLE, base_bytes=base_bytes, cap_requested=mb_cap, cap_used=cap_used, ladder_tried=tried))
                if plan is None:
                    # A time forecast is not a memory failure or a global deadline.
                    # Preserve that distinction so another independently checked
                    # computation can use the remaining request window.
                    if tnow() >= deadline:
                        raise Deadline('mb_plan')
                    time_refused = any(t.get('fits_memory') is True and t.get('fits_time') is False
                                       for t in tried)
                    out['refusal'] = ('no mini-bucket cap fits the construction-time forecast' if time_refused
                                      else 'no mini-bucket cap in the ladder fits the memory policy')
                    return finish_('CONSTRUCTION_FORECAST_REFUSED' if time_refused else 'MEMORY_POLICY_REFUSED')
                base_bytes += plan['metadata_bytes'] + plan['sampler_row_bytes']
                out['mechanism']['memory_policy'].update(planned_forward_bytes=plan['forward_bytes'], planned_log_bytes=plan['log_bytes'], planned_peak_step_bytes=plan['peak_step_bytes'], planned_splits=plan['splits'])
                # ---- mini-bucket construction (forward only; no sampler tables, no PAC query tables yet)
                phase('block.table_build')
                t0 = tnow()
                try: mbp = MBFloat(blocks, cards, cap_used, deadline, program=plan['program'])
                except RangeRefused as e: out['refusal'] = str(e); return finish_('NUMERIC_RANGE_REFUSED')
                finally:
                    ph['mb_construct'] = tnow() - t0
                    if stage_record is not None:stage_record['construction_s']=ph['mb_construct']
                out['mechanism'].update(mb_cap=cap_used, mb_logU=mbp.logU, mb_max_table=mbp.max_table, mb_max_range_sum_bits=mbp.max_range_sum, block_max_range_bits=max(b.R for b in blocks), sep_queries=len(sep_q),
                                        mb_splits=mbp.splits, mb_split_steps=mbp.split_steps[:12], mb_unsplit=(mbp.splits == 0), mb_forward_bytes_actual=sum(R.M.nbytes for _, _, R in mbp.fwd))
                if mbp.logU == -inf: return finish_('ZERO_EVIDENCE')
                if construct_only: out['outcome'] = 'CONSTRUCT_ONLY'; return BR.finish(out, t_start, queries, {}, failed)
                blockfac, iorder = _recovery_inventory(live, fns, conv, trace_var, step_of, wanted)
                fwd_actual = sum(R.M.nbytes for _, _, R in mbp.fwd if R.M is not None); exact_peak = base_bytes + plan['reverse_live_bytes'] + TILE_BUDGET + sum(b.M.nbytes for b in blocks) + (64 << 20)   # simulated reverse live payload (persistent + transient) + one tiled step's scratch + block derivatives + headroom
                from pgm.planning.elimination import plan_reverse_lifetime
                reverse_lifetime = plan_reverse_lifetime(exact_peak, fwd_actual, USABLE,
                                                         fallback_possible=route == 'auto' and delta > 0)
                exact_peak = reverse_lifetime.peak_bytes
                out['mechanism']['memory_policy'].update(exact_route_peak_estimate=exact_peak, exact_route_fits=(exact_peak <= USABLE),
                    reverse_release_forward=reverse_lifetime.release_forward,
                    reverse_retained_forward_bytes=reverse_lifetime.retained_forward_bytes)
                # ---- EXACT ROUTE first (unsplit): needs the forward messages, not the sampler tables or PAC query tables; only when its estimated peak fits the policy
                if mbp.splits == 0 and route in ('auto', 'exact') and exact_peak > USABLE:
                    out['mechanism']['exact_route'] = dict(status='MEMORY_POLICY_SKIPPED: estimated peak %d MiB > usable %d MiB' % (exact_peak >> 20, USABLE >> 20))
                    if route == 'exact': return finish_('EXACT_ROUTE_MEMORY_POLICY_SKIPPED')
                if mbp.splits == 0 and route in ('auto', 'exact') and exact_peak <= USABLE:
                    phase('block.exact_recovery')
                    t0 = tnow(); exact_note = None
                    try:
                        Zft = ft_scalar_product(mbp.scalars); unresolved = 0
                        if float(Zft.M) == 0.0: return finish_('ZERO_EVIDENCE')
                        if Zft.rho >= 1: raise RangeRefused('normalizer enclosure reaches zero (rho_Z = %s): deterministic ratios unresolved' % float(Zft.rho))
                        separator_blocks = None; macro_record_bytes = 0
                        # A legacy direct caller's binding may be diagnostic text.
                        # Only the shared query contract checked at solve entry admits
                        # optional source-bound macro planning and its metadata charge.
                        if target_variables is None or query_problem is None:
                            D = backward_derivatives(mbp, cards, deadline, release=reverse_lifetime.release_forward)
                            Dblk = [D[id(fi)] for fi in mbp.inputs]
                        else:
                            D, separator_blocks, macro_record = _macro_backward_for_queries(
                                mbp, blocks, live, S, target_variables, cards, deadline,
                                min(1 << 20, max(0, USABLE - exact_peak)), binding,
                                query_problem, closure, release=reverse_lifetime.release_forward)
                            Dblk = [D.get(id(fi)) for fi in mbp.inputs]
                            charge = _computation_record_bytes(macro_record)
                            if charge <= max(0, USABLE - exact_peak):
                                out['mechanism']['macro_adjoint'] = macro_record
                                macro_record_bytes = charge
                            else:
                                out['mechanism']['macro_adjoint_record_omitted'] = True
                            del macro_record
                        pub_exact = {}; ph['exact_backward'] = tnow() - t0
                        for x in S:
                            if not wanted(x): continue
                            if tnow() >= deadline: raise Deadline('exact_separator')
                            bi = (separator_blocks[x] if separator_blocks is not None else
                                  min((i for i, b in enumerate(blocks) if x in b.scope), key=lambda i: blocks[i].M.size)); b = blocks[bi]
                            if Dblk[bi] is None: raise ValueError('macro demand omitted a requested separator adjoint')
                            union, P, e, rho = ft_product([b, Dblk[bi]], cards); axes = tuple(ai for ai, u in enumerate(union) if u != x); nsum = prod(cards[union[ai]] for ai in axes) if axes else 1
                            Nx = P.sum(axis=axes) if axes else P; rho = comb(rho, pow1pu(nsum - 1)); Nx, e = _rescale(np.asarray(Nx, dtype=float).reshape([cards[x]]), e); Nft = FT((x,), Nx, e, rho)
                            for v in range(cards[x]):
                                r_ = interval_ratio(Nft, v, Zft)
                                if r_ is not None and valid_publication(r_[0], r_[1], eps): pub_exact[qix[(x, v)]] = r_
                                else: unresolved += 1
                        # interior variables: ONE shared forward / backward pass per block seeded by D_b (replaces the per-variable retained elimination)
                        separator_blocks = None
                        unrec = []; exact_program_peak = 0; exact_program_total = 0; exact_record_bytes = macro_record_bytes; exact_metadata_peak = macro_record_bytes
                        for i, b in enumerate(blocks):
                            interior = [x for x in live[i].interior if wanted(x)]
                            if not interior: continue
                            if Dblk[i] is None: raise ValueError('macro demand omitted a requested interior adjoint')
                            program_record = dict(executor='block_exact', block_index=i)
                            try:
                                Ns = block_numerators_exact(blockfac[i], iorder[i], Dblk[i], cards, deadline, target_variables=target_variables,
                                    plan_byte_cap=min(1 << 20, max(0, USABLE - exact_peak - exact_record_bytes)), plan_record=program_record)
                            except RangeRefused as e: unrec += interior; out['mechanism'].setdefault('exact_block_refusals', []).append(str(e)[:120]); continue
                            finally:
                                # Exact recovery owns one tape only for this call. The
                                # returned numerators do not retain it. Charge the next
                                # call for compact records that actually remain live,
                                # rather than accumulating discarded tapes. PAC tapes
                                # stay attached to SharedBlock and remain cumulative.
                                program_bytes = program_record.get('metadata_bytes', 0)
                                exact_program_peak = max(exact_program_peak, program_bytes)
                                exact_program_total += program_bytes
                                exact_metadata_peak = max(exact_metadata_peak, exact_record_bytes + program_bytes)
                                if program_record.get('status') in ('READY', 'FALLBACK'):
                                    exact_record_bytes += _record_computation_plan(out['mechanism'], program_record,
                                        byte_cap=max(0, USABLE - exact_peak - exact_record_bytes))
                                exact_metadata_peak = max(exact_metadata_peak, exact_record_bytes)
                                out['mechanism'].update(exact_recovery_program_bytes_reserved=exact_program_peak,
                                    exact_recovery_program_bytes_constructed=exact_program_total,
                                    exact_recovery_retained_record_bytes=exact_record_bytes,
                                    exact_recovery_metadata_peak_bytes=exact_metadata_peak)
                            for x in live[i].interior:
                                if not wanted(x): continue
                                Nft = Ns.get(x)
                                if Nft is None: unrec.append(x); continue
                                for v in range(cards[x]):
                                    r_ = interval_ratio(Nft, v, Zft)
                                    if r_ is not None and valid_publication(r_[0], r_[1], eps): pub_exact[qix[(x, v)]] = r_
                                    else: unresolved += 1
                        ph['exact_route'] = tnow() - t0
                        xc = None
                        if crosscheck:
                            BLOCK_CARDS = cards; t0 = tnow()
                            if target_variables is None:
                                xc = executor_crosscheck(live, S, mbp.order, deadline, 3 * 1024 ** 3)
                            else:
                                check_variables = [x for x in S if any(qix[(x, v)] in pub_exact for v in range(cards[x]))]
                                xc = executor_crosscheck(live, S, mbp.order, deadline, 3 * 1024 ** 3,
                                                        query_variables=check_variables)
                            ph['executor_crosscheck'] = tnow() - t0; dis = 0; cmp_ = 0; need = 0; missing = 0
                            rows_ = xc.get('rows')
                            for si, x in enumerate(S):
                                for v in range(cards[x]):
                                    j = qix[(x, v)]
                                    if j not in pub_exact: continue
                                    need += 1
                                    if not rows_ or rows_[si] is None or len(rows_[si]) <= v: missing += 1; continue
                                    cmp_ += 1; lo, hi = pub_exact[j]; xlo, xhi = rows_[si][v]
                                    if hi < xlo or xhi < lo: dis += 1
                            xc = dict(xc, required=need, compared=cmp_, missing=missing, disjoint=dis); xc.pop('rows', None)
                            if xc['status'] != 'CERTIFIED' or missing or cmp_ != need: exact_note = 'CROSSCHECK_FAILED'; out['mechanism']['exact_route'] = dict(status='CROSSCHECK_FAILED: %s (required %d, compared %d, missing %d)' % (xc['status'], need, cmp_, missing), crosscheck=xc)
                            elif dis: exact_note = 'INVESTIGATE'; out['mechanism']['exact_route'] = dict(status='INVESTIGATE: executor disagrees on %d separator coordinates' % dis, crosscheck=xc)
                        if exact_note is None:
                            compact = {}; too_wide = 0
                            for j, (lo, hi) in pub_exact.items():
                                L, H = compact_outward(lo, hi)
                                if L <= lo and H >= hi and valid_publication(L, H, eps): compact[j] = (L, H)
                                else: too_wide += 1
                            out['mechanism'].update(route='exact', response_representation='shared_block_backward', exact_route=dict(status='OK', published=len(compact), too_wide_after_compaction=too_wide, unresolved_ratios=unresolved, unrecovered_interior=len(unrec), Z_log2=lg(F(float(Zft.M)) * F(2) ** Zft.e), rho_Z=fup(Zft.rho), crosscheck=xc, compaction='dyadic grid 2^-52, outward'))
                            ans.update(pending)
                            for j, (L, H) in compact.items(): publish(j, L, H, (L + H) / 2, 'DETERMINISTIC')
                            failed += unrec; out['positive_mass_witness'] = True
                            if chooser is not None and all(qix[q] in ans for q in queries if wanted(q[0])):chooser.complete(0)
                            return finish_('COMPLETE' if len(ans) == K else 'DEADLINE_PARTIAL', witness=True)
                    except RangeRefused as e: out['mechanism']['exact_route'] = dict(status='REFUSED: ' + str(e)); ph['exact_route'] = tnow() - t0
                    if route == 'exact': return finish_('EXACT_ROUTE_UNAVAILABLE' if exact_note is None else 'EXACT_ROUTE_' + exact_note)
                    out['mechanism']['exact_route_fallback'] = 'PAC route after the exact route did not publish (%s)' % (exact_note or 'refused')
                    # Optional reverse temporaries have no consumer in the PAC stage.
                    # Its original forward messages are reusable when the shared
                    # lifetime plan reserved them; no numerical work is repeated.
                    D = Dblk = Ns = Nft = separator_blocks = None
                    out['mechanism']['mb_forward_reused_for_pac'] = not any(R.M is None for _, _, R in mbp.fwd)
                    if any(R.M is None for _, _, R in mbp.fwd):                   # the exact route released the forward tables: rebuild the (deterministic) construction for the PAC route
                        t0 = tnow()
                        try: mbp = MBFloat(blocks, cards, cap_used, deadline, program=plan['program'])
                        except RangeRefused as e: out['refusal'] = str(e); return finish_('NUMERIC_RANGE_REFUSED')
                        ph['mb_rebuild_for_pac'] = tnow() - t0; out['mechanism']['mb_rebuilt_for_pac'] = True
                # A split construction is not an exact route. The earlier refusal is
                # inside the unsplit branch; this boundary also covers the split case.
                # Refuse before recovery, sampler preparation or certificate allocation.
                if route == 'exact':
                    out['mechanism']['exact_route'] = dict(status='UNAVAILABLE: mini-bucket construction requires splits')
                    return finish_('EXACT_ROUTE_UNAVAILABLE')
                if delta <= 0:
                    out['refusal'] = 'PAC requires a positive failure allowance'
                    return finish_('PAC_NOT_PERMITTED')
                out['mechanism']['route'] = 'pac'
                E_z = sum(b.e for b in blocks); E_tot = E_z - mbp.E_U
                if abs(E_tot) >= 1 << 50: out['refusal'] = 'exponent sum %d too large for an exact float' % E_tot; return finish_('NUMERIC_RANGE_REFUSED')
                # ---- PAC preparation (only now): recovery representation per block by the memory policy, then the sampler tables (forward messages released)
                # Retained responses are independent of the mini-bucket proposal.
                # Construction/exact admission counted them in base_bytes above;
                # PAC accounting below charges them through bytes_used instead.
                base_bytes-=retained_recovery
                from pgm.planning.computation import PlanRefused
                phase('block.query_recovery')
                if recovery_packet is not None:
                    t_reuse=tnow();reuse=recovery_packet['plan']
                    reuse.verify(table_problem,binding,cards,S,recovery_packet['qcols'])
                    blockQ=list(recovery_packet['blockQ'])
                    qcols=list(recovery_packet['qcols'])
                    qrhos=list(recovery_packet['qrhos'])
                    conditional_dense=recovery_packet['conditional_dense']
                    resource_plan=recovery_packet['resource_plan']
                    bytes_used=recovery_packet['bytes_used']
                    program_bytes=recovery_packet['program_bytes']
                    dense_blocks=recovery_packet['dense_blocks']
                    shared_blocks=recovery_packet['shared_blocks']
                    recovered=recovery_packet['recovered']
                    range_refused=list(recovery_packet['range_refused'])
                    window_to_shared=recovery_packet['window_to_shared']
                    ph['query_response_reuse']=tnow()-t_reuse
                    out['mechanism']['recovery_reuse']['uses']+=1
                    stage_record['recovery_reused']=True
                else:
                    t0 = tnow(); recovered = 0; skipped = []; bytes_used = 0; program_bytes = 0; blockQ = []; qcols = []; qrhos = []; shared_blocks = 0; dense_blocks = 0; range_refused = []; window_to_shared = 0
                    conditional_dense = set(); adaptive = query_problem is not None and recovery_policy == 'common-core-1'
                    recovery_plan_deadline = min(cdead, t0 + _recovery_construction_allowance(cdead - t0))
                    recovery_reduction = None; recovery_widening = None; recovery_live = None
                    recovery_decisions = dict(policy='recovery-common-core-1' if adaptive else 'legacy',
                        bound_query_fingerprint=query_problem.fingerprint if query_problem is not None else None,
                        optional_planning_deadline=recovery_plan_deadline, planning_window_restarts=0,
                        unrecorded_local_refusals=0, last_local_refusal=None,
                        no_interior_blocks=0, dense_ineligible_blocks=0, planning_window_bypassed_blocks=0, blocks=[])
                    if adaptive: out['mechanism']['recovery_lowering'] = recovery_decisions
                    from pgm.planning.recovery_resources import recovery_inventory
                    recovery_items = recovery_inventory(blocks, live, cards, step_of, target_variables)
                    order_blocks = tuple(item.index for item in recovery_items)
                    recovery_targets = {item.index:item.targets for item in recovery_items}
                    # Prepare and admit continuations before optional numerical recovery.
                    from pgm.planning.recovery_resources import plan_recovery_resources
                    from pgm.planning.computation import PlanRefused
                    recovery_layouts = {}; recovery_options = []; prepared_bytes = 4096 + 256 * len(blocks)
                    planned_Kq = len(sep_q)
                    for i in order_blocks:
                        interior = [x for x in live[i].interior if wanted(x)]
                        if not interior: continue
                        columns = sum(cards[x] for x in interior); planned_Kq += columns
                        need = blocks[i].M.size * columns * 8
                        layout = None; refusal = None
                        try:
                            layout, _ = SharedBlock.plan(live[i], blockfac[i], iorder[i], cards, target_variables,
                                deadline=deadline, plan_byte_cap=max(0, RECOVERY_BYTE_BUDGET - prepared_bytes))
                        except RangeRefused as error:
                            refusal = str(error)
                        if layout is not None:
                            prepared_bytes += layout.program.metadata_bytes
                            recovery_layouts[i] = layout
                        recovery_options.append((i, need, layout, refusal))
                    try:
                        resource_plan = plan_recovery_resources(recovery_options, coordinates=planned_Kq,
                            separator_variables=len(S), retained_cap=RECOVERY_BYTE_BUDGET, batch_cap=BATCH_BUDGET)
                    except PlanRefused as error:
                        out['refusal'] = str(error)
                        if error.kind != 'MEMORY': raise
                        return finish_('MEMORY_POLICY_REFUSED')
                    continuation = {c.index:c for c in resource_plan.continuations}
                    bytes_used = resource_plan.metadata_bytes
                    mandatory_remaining = resource_plan.required_dense_bytes
                    out['mechanism']['recovery_resource_plan'] = resource_plan.record()

                    for i in order_blocks:
                        b = blocks[i]; interior = [x for x in live[i].interior if wanted(x)]
                        recovery_record = None; legacy_work_before = stats['query_work']
                        if not interior:
                            recovery_decisions['no_interior_blocks'] += 1
                            blockQ.append((i, None, [], None)); continue
                        need = b.M.size * sum(cards[x] for x in interior) * 8
                        recovery_choice = continuation[i]
                        required_here = need if recovery_choice.dense_required else 0
                        reserved_later = mandatory_remaining - required_here
                        recovery_cap = RECOVERY_BYTE_BUDGET - reserved_later
                        dense_deadline = recovery_choice.construction_deadline(cdead, deadline)
                        if adaptive and bytes_used + need > recovery_cap:
                            recovery_decisions['dense_ineligible_blocks'] += 1
                        elif adaptive and tnow() >= recovery_plan_deadline:
                            recovery_decisions['planning_window_bypassed_blocks'] += 1
                        if bytes_used + need <= recovery_cap:                                      # DENSE precomputed responses (fast lookups) when they fit the budget
                            if adaptive and not recovery_choice.dense_required and tnow() < recovery_plan_deadline:
                                from pgm.algorithms.quotient import coarse_envelope as CE
                                # Forward messages and original/reduced source objects are
                                # still live here. Admission uses both this conservative
                                # construction inventory and fresh process RSS.
                                try:
                                    if recovery_live is None:
                                        recovery_live = RP.construction_live_bytes(
                                            source_models=[model_orig] if model is model_orig else [model_orig, model],
                                            integer_factors=fns + live, integer_trace=trace,
                                            float_cache=cache, forward=mbp.fwd, scalars=mbp.scalars, deadline=recovery_plan_deadline)
                                    live_base = PROCESS_HEADROOM_BYTES + recovery_live['total']
                                    rss_now = SE.rss_bytes_now()
                                    if rss_now >= USABLE:
                                        out['refusal'] = 'current process RSS exhausts recovery construction memory ceiling'
                                        return finish_('MEMORY_POLICY_REFUSED')
                                    headroom = max(0, min(USABLE - live_base - bytes_used - reserved_later, USABLE - rss_now - reserved_later))
                                    optional_budget = CE.Budget(headroom)
                                    if recovery_reduction is None:
                                        recovery_reduction = RP.reduction_fingerprint(cards, closure, binding, recovery_plan_deadline)
                                    if recovery_widening is None:
                                        recovery_widening = numerical_widening(blocks, mbp, [], len(S), max(cards), E_tot)
                                    if recovery_widening['delta_log_total'] > F(1, 4):
                                        raise RP.RecoveryRefused('ARITHMETIC', 'global log-domain envelope is not admitted')
                                    margin = eps - recovery_widening['eps_num']
                                    if margin <= 0:
                                        raise RP.RecoveryRefused('ARITHMETIC', 'global numerical envelope exhausts requested epsilon')
                                    dense_order = recovery_targets[i]
                                    attempt = RP.attempt_conditional(block=b, factors=blockfac[i], order=iorder[i], cards=cards,
                                        targets=interior, output_target_order=dense_order,
                                        trace_ft=trace_ft, trace_var=trace_var, step_of=step_of, source_binding=binding,
                                        query_fingerprint=query_problem.fingerprint, reduction_fingerprint=recovery_reduction,
                                        budget=optional_budget, deadline=recovery_plan_deadline, execution_deadline=cdead,
                                        outer_deadline=deadline, retained_byte_cap=recovery_cap - bytes_used,
                                        max_response_error=min(F(1), margin + b.rho + 4 * UF),
                                        numerical_base=recovery_widening['eps_num'], previous_rho=max(qrhos, default=F(0)), epsilon=eps)
                                    recovery_attempts.append(attempt)
                                    recovery_record = attempt.record
                                    attempt.record.update(block_index=i, construction_live_base_bytes=live_base,
                                                          construction_live_inventory=dict(recovery_live))
                                    recovery_decisions['blocks'].append(attempt.record)
                                    bytes_used += attempt.retained_bytes
                                    if attempt.artifact is not None:
                                        artifact = attempt.artifact
                                        Q = artifact.values(source_binding=binding, query_fingerprint=query_problem.fingerprint,
                                            demand_fingerprint=artifact.demand.fingerprint, representation=RP.CONDITIONAL)
                                        blockQ.append((i, Q, artifact.rhos, None)); qcols += list(artifact.demand.columns)
                                        qrhos += list(artifact.rhos); conditional_dense.add(i); dense_blocks += 1
                                        recovered += len(interior)
                                        mandatory_remaining -= required_here
                                        continue
                                except (RP.RecoveryRefused, CE.Refused, RangeRefused) as error:
                                    now = tnow()
                                    if now >= deadline: raise Deadline('adaptive recovery at global compute deadline') from error
                                    if isinstance(error, RP.RecoveryRefused):
                                        if error.kind == 'DEADLINE':
                                            if now < recovery_plan_deadline: raise
                                        elif error.kind not in ('MEMORY', 'ARITHMETIC', 'UNSUPPORTED', 'INCOMPARABLE'): raise
                                    elif isinstance(error, CE.Refused) and error.kind != 'MEMORY': raise
                                    recovery_decisions['unrecorded_local_refusals'] += 1
                                    recovery_decisions['last_local_refusal'] = dict(
                                        kind=getattr(error, 'kind', type(error).__name__), reason=str(error)[:240])
                                # Optional metadata can exhaust a formerly fitting output
                                # allowance. Preserve the ordinary shared fallback then.
                                if bytes_used + need > recovery_cap and recovery_decisions['blocks']:
                                    recovery_decisions['blocks'][-1]['fallback'] = 'retained output allowance exhausted'
                            # Only a viable shared continuation makes this dense build
                            # optional. Indispensable dense work uses the hard compute cut.
                            if bytes_used + need > recovery_cap or tnow() >= dense_deadline:
                                Q = None
                            else:
                                Q = np.zeros((b.M.size, sum(cards[x] for x in interior)), dtype=float); cols = []; rhos = []; c0 = 0; okb = True
                            for x in recovery_targets[i] if Q is not None else ():
                                if tnow() >= dense_deadline: okb = False; break
                                try: r = recover_query_table_float(b, x, cards, trace_ft, trace_var, step_of, dense_deadline, stats)
                                except Deadline: okb = False; break
                                except RangeRefused as e: out['refusal'] = str(e); return finish_('NUMERIC_RANGE_REFUSED')
                                if r is None: okb = False; break
                                scale_ = ldexp(1.0, r.e - b.e)
                                for v in range(cards[x]):
                                    col = r.M[..., v].reshape(-1) * scale_; pos_ = col[col > 0]
                                    if not np.all(np.isfinite(col)) or (pos_.size and float(pos_.min()) < ldexp(1.0, -1000)): out['refusal'] = 'query-table alignment leaves the normal range'; return finish_('NUMERIC_RANGE_REFUSED')
                                    Q[:, c0] = col; cols.append((x, v)); rhos.append(r.rho); c0 += 1
                                del r; recovered += 1
                            if Q is not None and okb:
                                blockQ.append((i, Q, rhos, None)); qcols += cols; qrhos += rhos; bytes_used += need; dense_blocks += 1
                                if recovery_record is not None:
                                    recovery_record.update(executed=RP.ALIGNED, incumbent_completed=True,
                                        incumbent_completed_targets=len(interior), incumbent_query_work=stats['query_work'] - legacy_work_before)
                                mandatory_remaining -= required_here
                                continue
                            del Q                                                                           # dense did not complete (deadline / range): fall back to the shared path for this block
                        if not recovery_choice.shared_admitted:
                            out['refusal'] = 'required dense recovery did not complete; no admitted shared continuation'
                            return finish_('LOCAL_CONSTRUCTION_LIMIT' if tnow() < deadline else 'DEADLINE')
                        if tnow() >= dense_deadline: window_to_shared += 1                                       # round 15: the optional dense precomputation has consumed its window; the block keeps ALL its queries through the shared representation (construction is a scopes-only simulation)
                        try: sb = SharedBlock(live[i], blockfac[i], iorder[i], cards, pos, target_variables=target_variables,
                                              deadline=deadline, plan_byte_cap=max(0, recovery_cap - bytes_used), layout=recovery_layouts[i])
                        except RangeRefused as e: skipped += interior; range_refused.append('block %d: %s' % (i, str(e)[:160])); continue
                        program_bytes += sb.program_metadata_bytes  # metadata was reserved before construction
                        sb.computation_plan.update(executor='block_pac', block_index=i)
                        _record_computation_plan(out['mechanism'], sb.computation_plan)
                        out['mechanism'].update(recovery_program_bytes_retained=program_bytes, recovery_bytes_retained=bytes_used)
                        blockQ.append((i, None, [sb.rho_f] * len(sb.cols), sb)); qcols += sb.cols; qrhos += [sb.rho_f] * len(sb.cols); shared_blocks += 1; recovered += len(interior)
                        if recovery_record is not None:
                            recovery_record.update(executed='on_demand_shared', incumbent_completed=False,
                                                   on_demand_prepared=True)
                    failed += skipped; ph['query_tables'] = tnow() - t0
                    if range_refused: out['mechanism']['shared_blocks_range_refused'] = range_refused; out['refusal'] = 'shared recovery refused %d block(s) by the range preflight: %s' % (len(range_refused), range_refused[0])
                    out['mechanism'].update(interior_queries_recovered=recovered, interior_queries_failed=0, interior_queries_skipped_window=len(skipped), interior_queries_resource_skipped=0, blocks_window_to_shared=window_to_shared, recovery_bytes_retained=bytes_used, recovery_program_bytes_retained=program_bytes, recovery_byte_budget=RECOVERY_BYTE_BUDGET, query_work=stats['query_work'],
                                            response_representation=('dense' if shared_blocks == 0 else ('shared' if dense_blocks == 0 else 'mixed')), dense_blocks=dense_blocks, shared_blocks=shared_blocks,
                                            conditional_dense_blocks=len(conditional_dense))
                    if chooser is not None and not skipped and not range_refused:
                        from pgm.planning.recovery_resources import plan_recovery_reuse
                        try:
                            reuse=plan_recovery_reuse(table_problem,binding,cards,S,qcols,
                                payload_bytes=bytes_used,byte_cap=RECOVERY_BYTE_BUDGET)
                        except PlanRefused as error:
                            if error.kind!='MEMORY':raise
                            out['mechanism']['recovery_reuse']={'status':'not retained','reason':str(error)}
                        else:
                            bytes_used=reuse.retained_bytes
                            recovery_packet=dict(plan=reuse,owners=tuple(recovery_attempts),
                                blockQ=tuple(blockQ),
                                qcols=tuple(qcols),
                                qrhos=tuple(qrhos),
                                conditional_dense=frozenset(conditional_dense),
                                resource_plan=resource_plan,
                                bytes_used=bytes_used,
                                program_bytes=program_bytes,
                                dense_blocks=dense_blocks,
                                shared_blocks=shared_blocks,
                                recovered=recovered,
                                range_refused=tuple(range_refused),
                                window_to_shared=window_to_shared,
                            )
                            # Ownership extends to the solve boundary. Stage cleanup
                            # drops its views, but cannot release these reservations.
                            recovery_attempts=[]
                            chooser.retain_recovery(reuse)
                            out['mechanism']['recovery_reuse']=dict(reuse.record(),uses=1,status='retained')
                            stage_record['recovery_reused']=False
                sq = sep_q + qcols; Kq = len(sq); qmap = {q: qix[q] for q in sq}
                out['mechanism'].update(Kq=Kq, interior_query_cols=len(qcols))
                if target_orig is not None:
                    out['mechanism']['query_scope'].update(certificate_coordinates=Kq, risk_rule='stage delta / Kq fixed before sampling; fresh certificate per table stage', stage_delta=str(stage_delta))
                    if Kq == 0: return finish_('QUERY_RECOVERY_UNAVAILABLE')
                # batch size under the memory policy: the shared path's per-batch workspace is B x largest union table; the certificate batch is B x Kq
                max_union = max([sb.max_union for _, _, _, sb in blockQ if sb is not None] + [1])
                try:
                    batch_used,chunk,max_bps,fixed_ws = resource_plan.batch_layout(batch,
                        [(i,sb.layout) for i,_,_,sb in blockQ if sb is not None],
                        coordinates=Kq,separator_variables=len(S))
                except PlanRefused as error:
                    if error.kind != 'MEMORY': raise
                    out['refusal'] = str(error); return finish_('MEMORY_POLICY_REFUSED')
                out['mechanism'].update(batch_requested=batch, batch_used=batch_used, shared_max_union=max_union, shared_bytes_per_sample_max=max_bps, shared_fixed_workspace_bytes=fixed_ws, shared_chunk=chunk, batch_budget_bytes=BATCH_BUDGET)
                phase('block.sampler_preparation')
                t0 = tnow(); mbp.prepare_sampler(release_forward=True); (mbp.bind_sampler(pos, deadline) if isinstance(mbp, MBFloat) else None); ph['sampler_prep'] = tnow() - t0
                if proposal == 'wmb':                                             # QUARANTINED candidate (controls only; the frozen panel runs proposal=mb): weighted mini-buckets on the SAME partition and order, selection by CERTIFIED caps
                    t0 = tnow(); wrec = dict(requested='wmb')
                    try:
                        wmbp = WMBFloat(mbp, blocks, cards, deadline, opt_s=opt_s); wrec.update(construct_s=tnow() - t0, opt_s=wmbp.opt_s, weights=[[str(x) for x in w] for w in wmbp.weights if len(w) > 1][:12], splits=wmbp.splits)
                        if wmbp.logU == -inf: return finish_('ZERO_EVIDENCE')
                        E_w = sum(b.e for b in blocks) - wmbp.E_U
                        wid_m = numerical_widening(blocks, mbp, qrhos, len(S), max(cards), E_tot); wid_w = numerical_widening(blocks, wmbp, qrhos, len(S), max(cards), E_w)
                        if wid_w['delta_log_total'] > F(1, 4): raise RangeRefused('wmb: log-domain error budget %s too large' % float(wid_w['delta_log_total']))
                        cap_m = mbp.logU_f + math.log2(1.0 + fup(wid_m['rho_cap'])); cap_w = wmbp.logU_f + math.log2(1.0 + fup(wid_w['rho_cap'])); dE = wmbp.E_U - mbp.E_U
                        if abs(dE) >= 1 << 50: raise RangeRefused('wmb: exponent difference too large to compare')
                        diff = (cap_w - cap_m) + float(dE)
                        wrec.update(raw_logU_mb=mbp.logU, raw_logU_wmb=wmbp.logU, raw_diff_log2=(wmbp.logU - mbp.logU), rho_cap_mb=fup(wid_m['rho_cap']), rho_cap_wmb=fup(wid_w['rho_cap']), certified_diff_log2=diff, rho_msgs_wmb=fup(wid_w['rho_msgs']))
                        use_wmb = diff < 0; wrec.update(selected=('wmb' if use_wmb else 'mb'), reason=('certified weighted cap smaller' if use_wmb else 'certified weighted cap not smaller'))
                        if use_wmb: mbp = wmbp; E_tot = E_z - mbp.E_U
                    except RangeRefused as e: wrec.update(selected='mb', status='WMB INELIGIBLE: ' + str(e))
                    out['mechanism']['wmb'] = wrec; ph['wmb_construct'] = tnow() - t0
                wid = numerical_widening(blocks, mbp, qrhos, len(S), max(cards), E_tot); eps_num = fup(wid['eps_num']); rho_X = fup(wid['rho_X']); rho_cap = fup(wid['rho_cap'])
                if wid['delta_log_total'] > F(1, 4): out['refusal'] = 'log-domain error budget %s too large' % float(wid['delta_log_total']); return finish_('NUMERIC_RANGE_REFUSED')
                out['mechanism'].update(eps_num=eps_num, eps_num_log2=log2(eps_num), rho_X=rho_X, rho_cap=rho_cap, rho_f=fup(wid['rho_f']), mb_rhoU=fup(mbp.rhoU), E_tot=E_tot, delta_log_total=float(wid['delta_log_total']), max_log_magnitude=float(wid['max_log_mag']))
                logU_capf = up(mbp.logU_f + up(log2(1.0 + rho_cap)) + 2 ** -40); cap_tol = up(log2(1.0 + 2 * rho_X)) + 2 ** -40
                alpha = float(stage_delta) / Kq; cert = Certificate(Kq, alpha, eps_num, float(eps), schedule); zcert = ZCertificate(float(stage_delta))
                bLM = []; bstr = []; bscope = []; bMflat = []
                for b in blocks:
                    with np.errstate(divide='ignore'): bLM.append(np.where(b.M > 0, np.log2(np.maximum(b.M, 1e-300)), -inf).reshape(-1))
                    strides = {}; s_ = 1
                    for u in reversed(b.scope): strides[u] = s_; s_ *= cards[u]
                    bstr.append(strides); bscope.append(b.scope); bMflat.append(b.M.reshape(-1))
                sep_pos = np.array([pos[x] for (x, v) in sep_q], dtype=np.int64); sep_val = np.array([v for (x, v) in sep_q], dtype=np.int64)
                dense_tape = None
                if not shared_blocks:
                    from pgm.planning.responses import compile_indicators, compile_dense_responses
                    from .sampler_native import DenseResponseTape
                    indicators = compile_indicators(sep_q, cards, pos)
                    try:
                        response_plan = compile_dense_responses(bMflat, bscope, bstr, pos, blockQ,
                            indicators, Kq, conditional=conditional_dense,
                            byte_cap=max(0, USABLE-base_bytes-plan['log_bytes']-bytes_used-BATCH_BUDGET))
                    except PlanRefused as error:
                        if error.kind != 'MEMORY': raise
                        out['refusal'] = str(error); return finish_('MEMORY_POLICY_REFUSED')
                    dense_tape = DenseResponseTape(bLM, bMflat, bscope, bstr, pos, blockQ,
                        indicators, Kq, program=response_plan)
                    base_bytes += dense_tape.metadata_bytes
                    out['mechanism']['response_plan'] = response_plan.record()
                witness = False; draws = 0; zero_draws = 0; pub = {j:(ans[qmap[q]]['lo'],ans[qmap[q]]['hi'],ans[qmap[q]]['guarantee']) for j,q in enumerate(sq) if qmap[q] in ans} if chooser is not None else {}; trace_rows = []; t_loop = 0.0; t_cert = 0.0; next_chk = tnow() + check_s; sumX = 0.0; maxlogX = -inf; sumX2 = 0.0; maxX = 0.0
                last_width = np.full(Kq, inf); abandoned = 0; shared_rows = dict(draws=0, active=0, unique=0, chunks=0, cache_hits=0, cache_misses=0); t_shared = 0.0; stream_refusal = None
                checked_draws = None; batch_cost_max = 0.0; check_cost_max = 0.0; stop_reason = 'compute deadline'
                from pgm.planning.sampling import BatchSchedule
                sampling_schedule = BatchSchedule(batch_used)
                inversion_counts = dict(evaluated=0, skipped_already_published=0)
                pac_peak_planned = base_bytes + plan['log_bytes'] + min(RECOVERY_BYTE_BUDGET, 1 << 62) + BATCH_BUDGET; cache_allow = (max(0, min(RESPONSE_CACHE_BUDGET, USABLE - pac_peak_planned)) if shared_blocks else 0)   # optional: from the capacity the mandatory plan leaves
                rcache = dict(entries={}, bytes=0, budget=cache_allow); out['mechanism']['response_cache_budget_bytes'] = cache_allow
                # Optional demand bookkeeping uses only headroom remaining AFTER the
                # unchanged response-cache admission. It never changes batch/chunk sizes.
                retirement_allow = max(0, USABLE - pac_peak_planned - cache_allow)
                retirement_enabled = cert.enable_retirement(retirement_allow)
                skipped_block_responses = dict(dense=0, shared=0)
                class BatchCut(Exception): pass
                def flat_index(Sb, i):
                    idx = np.zeros(Sb.shape[0], dtype=np.int64)
                    for u in bscope[i]: idx += Sb[:, pos[u]] * bstr[i][u]
                    return idx
                def check_publish(schedule=sampling_schedule):
                    nonlocal t_cert, checked_draws, check_cost_max, table_witness
                    phase('block.certificate')
                    t0 = tnow(); omitted = len(pub)
                    # First-passing rows are immutable. Later inversions of those same
                    # coordinates cannot affect publication or any live accumulator.
                    lo, hi = cert.sets(omit=pub) if pub else cert.sets(); width = hi - lo
                    inversion_counts['evaluated'] += Kq - omitted
                    inversion_counts['skipped_already_published'] += omitted
                    for j in range(Kq):
                        if j in pub or not np.isfinite(width[j]): continue
                        L_, H_ = F(float(lo[j])), F(float(hi[j]))
                        if valid_publication(L_, H_, eps):
                            pub[j] = (L_, H_, 'PAC_EB')
                            if cert.t: cert.retire(j)
                    unpub = np.array([j for j in range(Kq) if j not in pub], dtype=int); w = width[unpub] if unpub.size else np.zeros(0); wf = w[np.isfinite(w)]
                    trace_rows.append(dict(t=round(tnow() - t_start, 2), draws=draws, zero_draws=zero_draws, X_mean=(sumX / max(1, draws)), published=len(pub), remaining=int(unpub.size), max_remaining_width=(float(wf.max()) if wf.size else 0.0), median_remaining_width=(float(np.median(wf)) if wf.size else 0.0), empty_sets=int((~np.isfinite(w)).sum())))
                    if witness and len(pub)>omitted:
                        table_witness=True
                        for j,q in enumerate(sq):
                            if j in pub:
                                l,h,g=pub[j];publish(qmap[q],l,h,(l+h)/2,g)
                        phase('block.checkpoint');checkpoint_rows(True)
                    cost = tnow() - t0; t_cert += cost; check_cost_max = max(check_cost_max, cost); checked_draws = draws
                    schedule.observe_check(cost)
                    return width
                if chooser is not None:
                    chooser.ready(ph['mb_construct'], max(0.,tnow()-stage_start-ph['mb_construct']),batch_used,
                        reusable_preparation_s=ph.get('query_tables',0.) if recovery_packet is not None else 0.)
                    stage_record['fresh_certificate_start_draws']=cert.t
                    stage_record['rng_state_at_start']=hashlib.sha256(repr(rng.bit_generator.state).encode()).hexdigest()
                pilot_ready=False
                while tnow() < deadline and len(pub) < Kq:
                  # Predictable scheduling only: no change to draws, lambda updates or
                  # the certificate. Keep enough of the compute window for one check
                  # rather than starting a batch whose measured work already will not fit.
                  next_batch = sampling_schedule.next_batch(deadline-tnow()) if anytime_return else batch_used
                  if not next_batch:
                    stop_reason = 'next batch and certificate do not fit measured compute window'; break
                  try:
                    phase('block.sampling')
                    t0 = tnow(); Sb, logq, zero_row = mbp.sample_batch(rng, next_batch, pos, deadline=deadline); B = Sb.shape[0]
                    if dense_tape is not None:
                        try:
                            X, f, zero, mx = dense_tape.execute(Sb, logq, zero_row, logU_capf,
                                E_tot, cap_tol, remaining=max(0., deadline-tnow()), has_live=cert.has_live)
                        except TimeoutError as error: raise Deadline(str(error)) from error
                        except ArithmeticError as error: raise RangeRefused(str(error)) from error
                        maxlogX = max(maxlogX, mx)
                        if (X > 0).any(): witness = True
                        skipped_block_responses['dense'] += int((dense_tape.live_blocks == 0).sum())
                    else:
                        logz = np.zeros(B); gv = []
                        for i in range(len(blocks)):
                            idx = flat_index(Sb, i); logz += bLM[i][idx]; gv.append(bMflat[i][idx])
                        zero = ~np.isfinite(logz) | zero_row; logX = np.where(zero, -2000.0, (logz - logq - logU_capf) + float(E_tot)); mx = float(logX[~zero].max()) if (~zero).any() else -inf
                        assert mx <= cap_tol, 'importance weight exceeds the mini-bucket cap beyond its proved error bound (certificate defect): log2 X = %r > %r' % (mx, cap_tol)
                        X = np.where(zero, 0.0, np.minimum(1.0, np.exp2(logX))); maxlogX = max(maxlogX, mx)
                        if (X > 0).any(): witness = True
                        f = np.zeros((B, Kq))
                        if len(sep_q): f[:, :len(sep_q)] = (Sb[:, sep_pos] == sep_val[None, :]).astype(float)
                        col = len(sep_q)
                        for i, Q, rhos, sb in blockQ:
                            if Q is None and sb is None: continue
                            Kb = Q.shape[1] if Q is not None else len(sb.cols)
                            if not cert.has_live(col, Kb):
                                # Only response numerators become dead. Every block already
                                # contributed to logz, gv, X and the global mass witness.
                                # Keep partial blocks and full cache payloads unchanged.
                                skipped_block_responses['dense' if Q is not None else 'shared'] += 1
                                col += Kb
                                continue
                            if Q is not None:
                                idx = flat_index(Sb, i); g = gv[i]
                                if i in conditional_dense:
                                    f[:, col:col + Kb] = Q[idx]; col += Kb
                                else:
                                    with np.errstate(divide='ignore', invalid='ignore'): ratio = np.where(g[:, None] > 0, Q[idx] / np.where(g > 0, g, 1.0)[:, None], 0.0)
                                    f[:, col:col + Kb] = np.clip(ratio, 0.0, 1.0); col += Kb
                            else:
                                # shared path: responses only for ACTIVE rows (X > 0): every certificate term involving the response carries X f or X^2 f, so any bounded response (0 here) stands on
                                # zero-weight rows; among the active rows each DISTINCT boundary assignment is evaluated once and scattered back (the Rao-Blackwellized response is unchanged);
                                # every original draw, including the zero-weight ones, still enters the certificate with the batch's predictable parameters
                                if tnow() >= deadline: raise BatchCut()
                                act = np.nonzero(X > 0)[0]; ts = tnow()
                                fb, stt = evaluate_shared(sb, Sb, act, chunk, deadline, rcache); f[act, col:col + Kb] = fb[act]
                                shared_rows['unique'] += stt['unique']; shared_rows['chunks'] += stt['chunks']; shared_rows['cache_hits'] += stt['hits']; shared_rows['cache_misses'] += stt['misses']
                                shared_rows['draws'] += B; shared_rows['active'] += int(act.size); t_shared += tnow() - ts; col += Kb
                    cert.update_batch(X, f); zcert.update_batch(X); draws += B; zero_draws += int(zero.sum()); sumX += float(X.sum()); sumX2 += float((X * X).sum()); maxX = max(maxX, float(X.max())); batch_cost = tnow() - t0; t_loop += batch_cost; batch_cost_max = max(batch_cost_max, batch_cost)
                    sampling_schedule.observe_batch(B,batch_cost)
                    decision_due = chooser is not None and draws >= chooser.next_check
                    if decision_due or tnow() >= next_chk:
                        last_width = check_publish(); next_chk = tnow() + check_s
                    if chooser is not None:
                        if not pilot_ready and checked_draws == draws and witness:
                            pilot_ready=True
                            if challenger:
                                # A usable replacement has a complete checked pilot.
                                # The driver commits it before releasing the incumbent.
                                stage_record['pilot_sampling_s']=t_loop+t_cert
                                yield ('ready', None)
                                deadline=outer_deadline;USABLE=USABLE_BYTES
                            stage_record['usable_pilot_draws']=draws
                        stage_record.update(draws=draws,stream_s=t_loop,certificate_s=t_cert,
                            published=len(pub),elapsed_s=tnow()-stage_start)
                        if len(pub)==Kq:
                            chooser.complete(draws)
                        elif decision_due and pilot_ready:
                            # Conservative live ownership, excluding common source and
                            # reusable response payload. Scratch is deliberately charged
                            # at its admitted ceiling while the old frame is suspended.
                            retained=(plan['metadata_bytes']+plan['log_bytes']+plan['sampler_row_bytes']
                                +sum(x.nbytes for x in bLM)+BATCH_BUDGET+cache_allow
                                +4096+512*Kq+(dense_tape.metadata_bytes if dense_tape is not None else 0)
                                +(bytes_used if recovery_packet is None else 0))
                            chooser.pilot(retained_bytes=int(retained),sampling_s=t_loop+t_cert)
                            if not chooser.needs_forecast(draws,batch_used):continue
                            phase('block.forecast')
                            forecast_started=tnow()
                            from pgm.planning.table_sizes import remaining_sampling, ideal_sampling_forecast
                            variances,means=cert.variance(); active=variances[np.isfinite(variances)]
                            finite=last_width[np.isfinite(last_width)]
                            forecast=remaining_sampling(draws=draws,
                                variance=float(active.max()) if active.size else float('nan'),
                                mean_weight=sumX/max(1,draws),epsilon=float(eps),numerical_error=eps_num,
                                alpha=alpha,batch=batch_used,batch_seconds=batch_cost_max,
                                check_seconds=check_cost_max,
                                width=float(finite.max()) if finite.size==Kq else None)
                            live_moments=np.isfinite(means); pilot_mass=float(X.sum())
                            absolute_deviation=(float((X @ np.abs(f[:,live_moments]-means[live_moments])).max())/pilot_mass
                                if pilot_mass>0 and live_moments.any() else float('nan'))
                            ideal_forecast=ideal_sampling_forecast(absolute_deviation=absolute_deviation,
                                epsilon=float(eps),alpha=alpha,batch=batch_used,
                                batch_seconds=batch_cost_max,check_seconds=check_cost_max,
                                certificate_work_factor=forecast.get('certificate_work_factor',1.))
                            forecast_s=max(0.,tnow()-forecast_started)
                            chooser.log['planning_s']+=forecast_s;chooser.charge(forecast_s)
                            try:
                                next_instruction=chooser.consider(draws=draws,batch=batch_used,
                                    batch_seconds=batch_cost_max,check_seconds=check_cost_max,
                                    forecast=forecast,ideal_forecast=ideal_forecast)
                            except Deadline as error:
                                chooser.decision('vetoed','planning_window_expired',reason=str(error))
                                next_instruction=None
                            if next_instruction is not None:
                                if witness:
                                    table_witness=True;ans.update(pending)
                                    for j,q in enumerate(sq):
                                        if j in pub:
                                            lo_,hi_,g=pub[j];publish(qmap[q],lo_,hi_,(lo_+hi_)/2,g)
                                ph.update(stream=t_loop,certificate=t_cert)
                                stage_record.update(end_reason='suspended',
                                    rng_state_at_suspend=hashlib.sha256(repr(rng.bit_generator.state).encode()).hexdigest(),
                                    rng_state_at_end=hashlib.sha256(repr(rng.bit_generator.state).encode()).hexdigest())
                                stage_pause=tnow()
                                yield ('upgrade',next_instruction)
                                stage_start+=tnow()-stage_pause;stage_pause=None
                                stage_record['resumed_certificate_draws']=cert.t
                                # This is the same certificate and risk slot. Challenger
                                # draws advanced the RNG but never entered these sums.
                                next_chk=tnow()+check_s
                  except (BatchCut, Deadline) as e: abandoned += 1; out['deadline_phase'] = 'shared_responses (%s): the batch in flight at the deadline was abandoned; %d completed batches retained' % (str(e) or 'between blocks', draws // max(1, batch_used)); break
                  except RangeRefused as e: abandoned += 1; stream_refusal = str(e); break                   # typed numerical refusal of THIS batch; the certificate holds only completed batches, whose publications stand
                # Reusing an inversion at the same complete draw prefix changes no
                # interval or publication. Legacy callers retain their historical trace.
                reuse_final_check = anytime_return and checked_draws == draws
                width = last_width if abandoned or reuse_final_check else check_publish(); unpub = [j for j in range(Kq) if j not in pub]
                if target_orig is not None:
                    finite_width = width[np.isfinite(width)]
                    out['mechanism']['query_scope'].update(
                        candidate_worst_radius_before_publication=(float(finite_width.max()) / 2 if finite_width.size == Kq else None),
                        candidate_current_radius_coordinates=int(finite_width.size),
                        candidate_radius_unavailable_reason=('not every coordinate has a finite current-prefix inversion at the last completed check' if finite_width.size != Kq else None),
                        candidate_radius_note='current-prefix confidence-sequence radius only when every coordinate was inverted at the last completed check; retired coordinates are omitted, never replaced with historical intervals')
                if anytime_return:
                    out['mechanism']['sampling_plan'] = sampling_schedule.record()
                    out['mechanism']['anytime_return'].update(stop_reason=('all coordinates certified' if len(pub) == Kq else stop_reason),
                        largest_completed_batch_s=batch_cost_max, largest_certificate_check_s=check_cost_max,
                        redundant_final_check_skipped=bool(reuse_final_check), completed_draws=draws,
                        last_checked_draws=checked_draws, completed_checkpoint_count=len(trace_rows))
                assert all(valid_publication(l_, h_, eps) for l_, h_, _ in pub.values()), 'a PAC publication failed the exact acceptance test (certificate defect)'; wf = width[unpub]; wf = wf[np.isfinite(wf)]
                zi = zcert.interval(); per_draw = t_loop / max(1, draws); total = t_loop + t_cert
                ess = (sumX * sumX / sumX2) if sumX2 > 0 else 0.0
                var_resid, _ = cert.variance(); lam_last = cert.lam()
                active_var = var_resid[np.isfinite(var_resid)]; active_lam = lam_last[np.isfinite(lam_last)]
                moments_current = not cert.retired_count
                out['mechanism'].update(sum_X=sumX, sum_X2=sumX2, max_X=maxX, zero_weight_fraction=zero_draws / max(1, draws), ESS=ess, ESS_per_s=ess / max(1e-9, t_loop), largest_share=(maxX / sumX if sumX > 0 else None), draws_per_s=draws / max(1e-9, t_loop),
                                        response_residual_variance_median=(float(np.median(var_resid)) if moments_current else None), response_residual_variance_p90=(float(np.percentile(var_resid, 90)) if moments_current else None), proposal_used=proposal,
                                        current_coordinate_moments=dict(coordinates=Kq - cert.retired_count, total_coordinates=Kq,
                                            residual_variance_median=(float(np.median(active_var)) if active_var.size else None),
                                            residual_variance_p90=(float(np.percentile(active_var, 90)) if active_var.size else None),
                                            lam_median=(float(np.median(active_lam)) if active_lam.size else None),
                                            all_coordinate_unavailable_reason=(None if moments_current else 'published coordinate histories stopped at their first accepted complete prefix; only live coordinates have current moments')))
                shared_rows['cache_entries'] = sum(len(e) for e in rcache['entries'].values()); shared_rows['cache_bytes'] = rcache['bytes']
                out['mechanism'].update(abandoned_batches=abandoned, shared_rows=shared_rows, shared_active_fraction=(shared_rows['active'] / shared_rows['draws'] if shared_rows['draws'] else None), shared_unique_per_active=(shared_rows['unique'] / shared_rows['active'] if shared_rows['active'] else None), shared_responses_s=t_shared, draws=draws, zero_draws=zero_draws, X_mean=sumX / max(1, draws), log2_Zhat_over_Ucap_DIAGNOSTIC=(log2(sumX / draws) if sumX > 0 else None), max_log2_X_observed=maxlogX, ms_per_draw=1000 * per_draw, cert_evals=len(trace_rows), cert_s=t_cert,
                                        certificate_coordinate_inversions=inversion_counts,
                                        pac_retirement=dict(enabled=retirement_enabled, metadata_allowance_bytes=retirement_allow,
                                            retirement_kernel=cert.retirement_kernel,
                                            metadata_bytes=cert.retirement_metadata_bytes, retired_coordinates=cert.retired_count,
                                            live_coordinates=Kq-cert.retired_count, first_retirement_draws=cert.first_retirement_draws,
                                            last_retirement_draws=cert.last_retirement_draws, coordinate_updates=cert.coordinate_updates,
                                            coordinate_updates_skipped=cert.coordinate_updates_skipped,
                                            coordinate_update_meaning='logical histories committed or frozen, not matrix arithmetic',
                                            matrix_elementwise_entries=cert.matrix_elementwise_entries,
                                            matrix_elementwise_entries_skipped=cert.matrix_elementwise_entries_skipped,
                                            matrix_elementwise_scope='seven BxK elementwise operations (fused native for vectorized); excludes reductions, allocation/zeroing and scalar/vector work',
                                            full_width_reduction_entries=cert.full_width_reduction_entries,
                                            skipped_block_responses=skipped_block_responses,
                                            coordinate_work_scope='completed batches only',
                                            skipped_block_responses_scope='attempted response work, including an eventual abandoned batch'),
                                        published=len(pub), remaining=len(unpub), max_remaining_width=(float(wf.max()) if wf.size else (None if unpub else 0.0)), median_remaining_width=(float(np.median(wf)) if wf.size else (None if unpub else 0.0)),
                                        Z_over_Ucap_EB_interval=zi, Z_EB_relative_width=((zi[1] - zi[0]) / zi[0] if zi[0] > 0 else None), lam_last_median=(float(np.median(lam_last)) if moments_current else None), schedule=schedule,
                                        extrapolated_s_max_width=((total * (float(wf.max()) / (2 * float(eps))) ** 2) if wf.size else 0.0), extrapolated_s_median_width=((total * (float(np.median(wf)) / (2 * float(eps))) ** 2) if wf.size else 0.0))
                ph.update(stream=t_loop, certificate=t_cert); out['trace'] = trace_rows
                if witness:
                    ans.update(pending)
                    for j, q in enumerate(sq):
                        if j in pub: lo_, hi_, g = pub[j]; publish(qmap[q], lo_, hi_, (lo_ + hi_) / 2, g)
                else: out['withheld_without_witness'] = len(pub) + len(pending)
                if stream_refusal: out['refusal'] = 'shared recovery refused a batch: ' + stream_refusal; return finish_('NUMERIC_RANGE_REFUSED', witness=witness)
                if range_refused: return finish_('NUMERIC_RANGE_REFUSED', witness=witness)
                return finish_('COMPLETE' if len(ans) == K else 'DEADLINE_PARTIAL', witness=witness)
            except Deadline as error:
                out['deadline_phase']=str(error)
                return finish_('DEADLINE')
            except RangeRefused as error:
                out['refusal']=str(error)
                return finish_('NUMERIC_RANGE_REFUSED')
            except MemoryError as error:
                if not challenger:raise
                out['refusal']=str(error)
                return finish_('MEMORY_POLICY_REFUSED')
            finally:
                if stage_record is not None:
                    stage_record['elapsed_s']=tnow()-stage_start-(tnow()-stage_pause if stage_pause is not None else 0.)
                    stage_record.setdefault('end_reason',out.get('outcome') or 'interrupted')
                    stage_phases={k:v for k,v in ph.items() if k not in common_phases or v!=common_phases[k]}
                    stage_record['phases_s']=stage_phases
                    for k,v in stage_phases.items():stage_phase_totals[k]=stage_phase_totals.get(k,0.)+v
                    ph.clear();ph.update(common_phases);ph.update(stage_phase_totals)
                    chooser.log['total_draws']=sum(s['draws'] for s in chooser.stages)
                    chooser.log['total_construction_s']=sum(s['construction_s'] or 0. for s in chooser.stages)
                    chooser.log['phase_accounting']='phases_s sums every stage; shared preprocessing counted once'
                blockQ.clear();Q=None;artifact=None
                for attempt in recovery_attempts:attempt.close()
        from copy import deepcopy
        def save_context():
            # Numerical arrays remain in the generator. Only diagnostic state
            # is copied; the planner ledger is one shared append-only object.
            mechanism=out['mechanism']; ledger=mechanism.pop('table_adaptation',None)
            try: state=deepcopy(out)
            finally:
                if ledger is not None:mechanism['table_adaptation']=ledger
            return state,dict(ph),list(failed)
        def restore_context(state):
            nonlocal_failed=state[2]
            out.clear();out.update(state[0]);ph.clear();ph.update(state[1]);out['phases_s']=ph
            failed[:]=nonlocal_failed
            if chooser is not None:out['mechanism']['table_adaptation']=chooser.log
            if recovery_packet is not None and 'recovery_reuse' in out['mechanism']:
                out['mechanism']['recovery_reuse']['uses']=sum('recovery_reused' in s for s in chooser.stages)
        active=execute_table_stage(instruction,outer_deadline); incumbent=None; transaction_start=None
        try:
            while True:
                try:
                    event,value=next(active)
                    completed=False
                except StopIteration as stop:
                    value=stop.value;event='finished';completed=True
                if incumbent is not None and (event=='ready' or completed):
                    old,old_state=incumbent
                    usable=(event=='ready' or (value.get('positive_mass_witness') is True and
                        all(qix[q] in ans for q in queries if wanted(q[0]))))
                    if completed and value.get('outcome') in ('CERTIFICATE_DEFECT','ZERO_EVIDENCE'):
                        # An explicit contradiction cannot be concealed by recovery.
                        return value
                    challenger_state=save_context()
                    chooser.resolve_upgrade(usable=usable,seconds=tnow()-transaction_start,
                        reason=None if usable else value.get('outcome'))
                    if usable:
                        restore_context(old_state);old.close();restore_context(challenger_state)
                        incumbent=None
                        if completed:return value
                    else:
                        failed_result=deepcopy(value)
                        restore_context(old_state);active=old;incumbent=None
                        if on_local_refusal is not None and tnow()<outer_deadline:
                            # The independent deterministic continuation may add rows
                            # before the incumbent resumes. It spends no PAC risk.
                            continued=on_local_refusal(failed_result)
                            from pgm.validation.publication import normalize_result
                            checked=normalize_result(continued,queries_orig,binding,eps)
                            if checked['published']:
                                for row in checked['answers']:
                                    if row['guarantee']!='NOT_PUBLISHED':
                                        continuation_rows.setdefault((row['var'],row['state']),row)
                                continuation_records.append(deepcopy(continued.get('mechanism',{}).get('conditional_bounds',{})))
                                table_witness=True
                                demanded={(v,a) for v,a in queries_orig if target_orig is None or v in target_orig}
                                if demanded<=continuation_rows.keys():return finish_('COMPLETE',witness=True)
                    continue
                if completed:return value
                if event=='ready':continue
                if event!='upgrade':raise AssertionError('unknown table executor event')
                incumbent=(active,save_context());transaction_start=tnow()
                cutoff=min(outer_deadline,transaction_start+chooser.exploration_left())
                active=execute_table_stage(value,cutoff,challenger=True)
        finally:
            if incumbent is not None:
                current=save_context();restore_context(incumbent[1]);incumbent[0].close();restore_context(current)
            active.close()
            if chooser is not None:
                ph.clear();ph.update(common_phases);ph.update(stage_phase_totals);out['phases_s']=ph
    except Deadline as e:
        out['deadline_phase'] = str(e); return finish_('DEADLINE')
    except AssertionError as e:
        out['error'] = str(e); return finish_('CERTIFICATE_DEFECT')
    finally:
        # Drop every table view before releasing the corresponding owned
        # reservation. Diagnostics become part of the returned result; the
        # construction arrays and tapes never escape this engine call.
        blockQ.clear(); Q = None; artifact = None
        for attempt in recovery_attempts:
            attempt.close()
        if recovery_packet is not None:
            owners=recovery_packet['owners'];recovery_packet.clear()
            for owner in owners:owner.close()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--input', required=True); ap.add_argument('--output', required=True); ap.add_argument('--budget', type=float, default=20.0); ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--table-cap', type=int, default=1 << 18); ap.add_argument('--enum-cap', type=int, default=1 << 16); ap.add_argument('--mb-cap', type=int, default=1 << 24); ap.add_argument('--epsilon', default='1/200'); ap.add_argument('--delta', default='1/1000000')
    ap.add_argument('--force-approx', action='store_true'); ap.add_argument('--no-support-closure', action='store_true', help='disable the exact support closure (with --no-evidence-expansion this is the v2.9.4 path)'); ap.add_argument('--no-evidence-expansion', action='store_true', help='disable the signed evidence-expansion operator only (= the accepted R18 comparator path when the closure stays enabled)'); ap.add_argument('--no-layered-contraction', action='store_true', help='disable the certified layered-contraction constructor only (= the accepted v2.11.2 comparator path)'); ap.add_argument('--no-ancestral-response', action='store_true', help='disable the normalized ancestral-response constructor only (= the accepted v2.12.1 comparator path)'); ap.add_argument('--batch', type=int, default=1024); ap.add_argument('--schedule', default='baseline', choices=['baseline', 'targeted']); ap.add_argument('--route', default='auto', choices=['auto', 'pac', 'exact']); ap.add_argument('--construct-only', action='store_true'); ap.add_argument('--no-crosscheck', action='store_true'); ap.add_argument('--proposal', default='mb', choices=['mb', 'wmb']); ap.add_argument('--opt-s', type=float, default=3.0)
    a = ap.parse_args()
    out = solve(a.input, a.budget, seed=a.seed, table_cap=a.table_cap, enum_cap=a.enum_cap, eps=F(a.epsilon), delta=F(a.delta), mb_cap=a.mb_cap, force_approx=a.force_approx, batch=a.batch, schedule=a.schedule, route=a.route, construct_only=a.construct_only, crosscheck=not a.no_crosscheck, proposal=a.proposal, opt_s=a.opt_s, support_closure=not a.no_support_closure, evidence_expansion=not a.no_evidence_expansion, layered_contraction=not a.no_layered_contraction, ancestral_response=not a.no_ancestral_response)
    out['input'] = os.path.abspath(a.input); out['argv'] = sys.argv[1:]
    t_ser = time.monotonic(); os.makedirs(os.path.dirname(os.path.abspath(a.output)), exist_ok=True); json.dump(out, open(a.output, 'w'), indent=1, default=str)
    json.dump(dict(solver_wall_s=out['wall_s'], serialize_s=time.monotonic() - t_ser, in_process_total_s=time.monotonic() - T_PROCESS_START, result_bytes=os.path.getsize(a.output), note='the SUPERVISOR receipt is the scored end-to-end measurement'), open(a.output + '.timing.json', 'w'), indent=1)
    m = out['mechanism']; print(json.dumps(dict(outcome=out['outcome'], guarantee=out.get('guarantee'), published=out.get('published'), K=out.get('K'), wall_s=round(out['wall_s'], 3), phases={k: round(v, 3) for k, v in out['phases_s'].items()},
                                   mech={k: (round(m[k], 4) if isinstance(m.get(k), float) else m.get(k)) for k in ('blocks', 'separator_vars', 'mb_cap', 'mb_logU', 'mb_splits', 'mb_unsplit', 'route', 'exact_route', 'wmb', 'ESS', 'largest_share', 'zero_weight_fraction', 'max_X', 'draws_per_s', 'mb_max_range_sum_bits', 'eps_num_log2', 'rho_X', 'E_tot', 'delta_log_total', 'draws', 'ms_per_draw', 'X_mean', 'log2_Zhat_over_Ucap_DIAGNOSTIC', 'max_log2_X_observed', 'published', 'remaining', 'max_remaining_width', 'median_remaining_width', 'lam_last_median', 'schedule', 'extrapolated_s_max_width', 'extrapolated_s_median_width', 'Z_EB_relative_width', 'interior_queries_recovered', 'interior_queries_failed')}), default=str))


if __name__ == '__main__': main()
