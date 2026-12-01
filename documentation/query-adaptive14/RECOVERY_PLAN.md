# Executable block recovery plan and default-wiring candidate

`algorithms/block/recovery_plan.py` and `recovery_work.py` were first qualified
as optional modules. The subsequent candidate wiring is prospectively specified
in [RECOVERY_WIRING_PROTOCOL.md](RECOVERY_WIRING_PROTOCOL.md): a source-bound
public `QueryProblem` now enables the named partial common-core heuristic in
PAC dense recovery. Unbound direct compatibility callers retain legacy recovery.
This implementation is not itself evidence of a runtime gain. The sampler, proposal,
global weights, normalizer, mass witness, batch/RNG sequence, original query
family and confidence allocation are untouched.

One `RecoveryDemand` binds the original source/query hashes, checked exact
reduction identity, cardinalities, recorded interior order, ordered boundary,
full-state output and kernel column orders and the actual block/source/retained-trace tables. Table
digests include scope, shape, mantissa bytes, exponent, error/range metadata,
factor occurrences and interior provenance. Inputs require sorted unique axes,
contiguous finite nonnegative binary64 mantissas in the existing scaled FT
domain, and a valid range witness. Invalid values refuse; exact zeros merely
make positive-path operation counts unavailable. Upstream exact reduction is
still the caller's proof obligation; recording its identity does not invent a
proof. Empty interior demand constructs no shared kernel and computes no table.

The two artifacts have different tags and meanings:

| Tag | Stored value | Consumer obligation |
| --- | --- | --- |
| `aligned_numerator_table` | Existing per-target retained-elimination numerator, aligned to the bound block exponent | Divide once by the same bound block mantissa, then use the existing numerical widening. |
| `conditional_response_table` | Existing `SharedBlock.responses` result for every boundary assignment | Lookup the already normalized response; do not divide again. |

Artifact access checks source, query, local demand and representation identity.
The local demand includes boundary/reduction/column layout; matching only the
global source and query is insufficient. Owned tables are read-only, and views
must not outlive their artifact. Both lowerings commit only a complete table.
Normalized construction runs the real compiled shared kernel in admitted
boundary chunks, verifies completed calls/rows and forward/reverse/root/adjoint/
numerator counts against the bound tape, and records table entries written.
Scope-derived scalar counts are labeled as derived from completed tape work,
not direct instrumentation of NumPy instructions.

The normalized lowering inherits the existing shared response `rho_f`. Its
local response-widening admission is `2*rho_f + block.rho + 4*UF`, the same
per-block contribution used by current PAC numerical widening. This is not
the whole solver's `eps_num`: proposal/law/truncation/global-weight terms remain
the enclosing solver's responsibility. The aligned lowering carries the
existing per-target FT errors. Different reduction/rescaling orders need not
produce identical values, bounds or publication times. Exact zero boundary
mass permits a stored zero response only because its global importance weight
is zero; neither artifact publishes a marginal or establishes positive mass.

Preparation reserves metadata, input-digest/scoping work, shared source-copy
capacity and the complete compiler cap before construction. Materialization
reserves its full retained table/record and simultaneous chunk/replay scratch
while the plan remains owned. The legacy replay reserve derives from actual
live scopes and product/rescale buffers; it does not assume a hypothetical
full-clique array. Current NumPy allocation overhead retains a conservative
fixed allowance in addition to payload bounds. This is a logical constructor
ledger, not an assertion that allocator RSS equals array payload. The caller
must include borrowed original/forward state in its existing process budget.

An optional shared range/compiler/memory refusal retains the legacy descriptor;
a global expiry escapes. A partial table is discarded on every failure.
Materialization cannot extend its separately admitted absolute execution
deadline; optional preparation has an earlier phase-wide cutoff. Each plan
and artifact has an explicit close operation; closed access refuses and owned
array references are dropped. The ledger includes coexisting plan/table/scratch
objects, and diagnostic records distinguish retained capacity from completed
rows and actual shared calls.

## Honest comparison and selection boundary

The fixed helper reports separate value multiplications, logical reduction
additions, divisions and `ldexp` scalar arguments. Ordered broadcast products
use their actual intermediate union volumes. It also reports shape-derived
rescale/scanning, exponent, gather and output quantities. Existing cached
forward trace messages are inputs; their construction is not charged again
to the legacy replay. Shared recovery retains all forward/root work even for
a single requested variable.

Some value-dependent scans/masks, exact envelope arithmetic, Python scopes and
chunk overhead are not fully priced. Therefore every nonempty record currently
has `complete_model=False` and `unit_cost=None`. The sum with unit weights over
the four declared primary categories is a scoped logical heuristic, not a
whole-work comparison or time forecast. The low-level `materialize(automatic)`
contract still retains the aligned incumbent. The integrated caller separately
applies `recovery-common-core-1`, defined before measurement as strict comparison
of those four unit-weight totals. Every omitted cost remains in the record.
Only a smaller shared score, bound positive-path counts, complete memory
admission and strictly positive final numerical margin permit conditional
materialization. Ties, missing counts and local limits keep the existing path.

For the positive binary chain with 16 interiors, one binary boundary and all
interior outputs, the scope derivation is:

| Construction | Value multiply volume | Reduction-add volume | Divisions | `ldexp` scalar arguments |
| --- | ---: | ---: | ---: | ---: |
| Existing aligned numerator replay | 1,632 | 480 | 0 | 152 |
| Shared normalized materialization | 868 | 178 | 64 | 64 |

Legacy `ldexp` includes one scalar scale per nonzero rescale and one alignment
scale per target. Shared additionally uses `log2/exp2/floor/ceil` in its row
rescaling, exposed separately. The last-interior singleton instead requires
only 12 legacy multiplies and no reduction adds, versus 332/62 for shared.
These are static logical operation derivations, not measured machine work or
latency. They establish a real reuse opportunity and a real incumbent control,
not universal performance dominance.

`test_query_adaptive14_recovery_plan.py` builds the actual integer contraction
of a triangle separator plus a chain, then reuses its actual FT snapshots. It
runs both physical lowerings, counts real calls/steps/rows, checks a separate
exact rational chain oracle and a small exhaustive conditional oracle, and
tests single/empty/multiple queries, permuted source axes, zero boundary mass,
stale bindings, representation mismatches, invalid FT inputs, retained/error
limits, interrupted chunks, optional fallback and absolute expiry. The helper
tests separately check mixed cardinalities, broadcast volumes, scalar and
disconnected roots, tape tampering and bounded/polled inspection.

The optional-module controls were subsequently qualified by the serialized
root-run suite; wiring qualification is separate and pending at implementation.
No test, solver, build or numerical experiment was run by its implementers. The generic dense panel's
preserved failed block attempts have zero interior recovery, so even a
successful experiment here cannot explain those failures. BN12's real repeated
query-recovery work is a candidate application, whose timed benefit and
regression repair remain unmeasured.

The wiring's construction inventory additionally counts retained integer trace
messages with their limb widths, original/reduced rational source objects,
binary64 inputs, forward members and roots. It intersects conservative headroom
with fresh RSS under the existing process ceiling. One charged 64-KiB diagnostic
reservation per attempted block covers a fixed record limited to 16 KiB when
serialized; this reservation survives the temporary plan. Artifact retained
charges include the table and demand metadata, not only array bytes. After the
stream or an early return, all table views are dropped before closing owners.
These estimates are conservative logical reservations, not a replacement for
the supervisor's physical RSS enforcement.

`mechanism.recovery_lowering.blocks` distinguishes a proposed decision from
actual completed conditional materialization, actual completed legacy replay,
and on-demand shared preparation after a local fallback. The conditional subtype
also appears as `conditional_dense_blocks`; compatibility `dense_blocks` includes
both table tags. Complete shared calls/rows/steps are recorded by the real kernel.
No-interior demand starts no optional recovery plan. Global weights and mass
checks still include every block before any response-retirement skip.

The new owner controls cover the actual integrated consumer, stable incumbent
column order, local planning/memory/numerical refusal, an incomplete boundary
chunk followed by on-demand fallback, retained-diagnostic exhaustion, global
expiry, binding defects, heterogeneous cardinalities and independent rational
truth. The separate fixed-work control continues eight declared complete batches
and reports any publication differences without censoring early completion.
