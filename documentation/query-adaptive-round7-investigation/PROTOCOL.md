# Round 7 preservation investigation

## Question and scope

Do the partial-answer losses reflect changed numerical computation, a
candidate-specific execution cost, or deadline-sensitive construction,
sampling and certificate-check prefixes also visible in same-source controls?

This is a bounded diagnosis of the four recorded full-suite loss models:
`1jer`, `1qt9`, `BN_13`, and `ObjectDetection_24`. It also checks the inherited
short-contract Grid sentinel and the four DBN_16 query gains. It introduces no
new inference family, fitted rate, model-identity rule or implicit relaxation
of the public contract. All these inputs are exposed diagnostic targets.

The original round-7 evidence and integration **HOLD remain unchanged**. A
faithful replay, an inherited intermittent test failure, a same-source A/A
disagreement, or a lack of statistical significance does not waive that HOLD.
No remote push or main merge belongs to this investigation.

`PLAN.json` is the machine-readable protocol. Its explicit `jobs` sequence is
the authoritative timed order; this document explains the comparisons. The
plan, diagnostic harness, controls and source identities must be committed
before timed cells. Any later amendment must be prospective, narrow and
recorded, with the original failures and measurements retained.

## Source and host identities

| Arm | Role | Exact source |
|---|---|---|
| A | Published baseline | `b26959890dcf75c1fa72f822d31482655d4dad39` |
| B | Same-source control, separate checkout/cache | `b26959890dcf75c1fa72f822d31482655d4dad39` |
| C | Published round-7 review candidate | `00e3c24e82e0f2aded73a0cdc6550bf9435c6067` |

Use clean detached roots and fresh processes, with source, loaded module,
native build/source/binary, input and contract bindings checked at launch and
completion. A and B must really use separate baseline roots; merely relabelling
one candidate result is not an A/A control. Record all import origins. Native
caches are separate, with necessary kernels built and qualified under one
recorded toolchain before timed execution. Do not let one arm pay an accidental
first compiler invocation while another uses a prepared binary.

Run timed cells serially. No other benchmark, compiler or heavy qualification
work may overlap them. Keep the existing runner's thread and resource policy
identical across arms. Record the environment rather than selecting a faster
setting after seeing outcomes.

The original Linux round used Python 3.12.14 and Clang 19.1.1 on x86_64; the
Mac qualification used a different architecture/toolchain. Record the actual
current host, dependency versions, compiler flags, native identities, cache
setup and hardware-visibility limitations. Every new timing claim is a
within-current-host comparison. Matching software versions alone does not
establish identical hardware or load. This investigation is not a reproduction
of the old host's elapsed times or a new libDAI campaign.

## Budget

The previously committed `BUDGET_DECLARATION.json`, with prospective
`BUDGET_AMENDMENT_1.json`, is binding. Before any timed cell, 250 seconds
were transferred from conditional repaired preservation to timed diagnosis
to reserve identity/hash/controller overhead above the 1,604-second sum
of outer contracts. The total remains unchanged:

| Phase | Ceiling, seconds |
|---|---:|
| Development, setup and qualification | 650 |
| Timed diagnosis and query guards | 1,900 |
| Fixed-work diagnostics | 600 |
| Conditional repaired full-suite preservation | 1,950 |
| Analysis, packaging and restoration | 400 |
| Contingency | 500 |
| Total | **6,000** |

Charge recorded enclosing command wall times. Report nested supervised cell
charges separately and never add them twice. Retain and charge failed or
superseded commands. Downloading, static inspection and implementation/prose
labor are disclosed separately. Reassign phase capacity before the affected
work; never silently enlarge the total. Reaching a ceiling can leave a phase
INCOMPLETE; it cannot turn unexecuted checks into passes.

## Timed matrix: 106 cells

The primary contract is unchanged: 20 seconds outer, 19.5 seconds internal,
3,072 MiB, epsilon `1/200`, delta `1/1000000`, automatic mode. Requested
coordinates, original input/evidence hashes and query contracts are inherited
from the committed round-7 inventories. The plan binds the relevant entries
from `CONDITIONAL_ROUND6_INPUT_BINDINGS.json`; no substitute fixture is allowed.

| Block | Seed | Arm order |
|---|---:|---|
| 1 | 1 | A, B, C |
| 2 | 2 | A, C, B |
| 3 | 1 | B, C, A |
| 4 | 2 | C, B, A |
| 5 | 1 | C, A, B |
| 6 | 2 | B, A, C |

Each arm occupies each position once per seed. For each block, process the
four loss models in the listed order, then the block's three arms consecutively
for that model. This gives **72 primary cells**. Record the exact execution
sequence; do not reorder according to intermediate outcomes.

After the primary matrix, run **18 Grids_11--single2 sentinel cells** using the
same six blocks and A/B/C orders, with its existing 2-second outer and
1.5-second internal contract. This investigates the short-contract variability
already disclosed in the query ablation; it is separate from the full-suite
partial-output hold.

Finally run **16 DBN_16 guard cells**: `single8`, `small8`, `single8_loose`, and
`single8_deterministic`, A and C, seeds 1 and 2. Seed 1 uses A/C; seed 2 uses
C/A. Preserve all four original 8-second outer/7.5-second internal contracts,
including loose epsilon `1/20` and deterministic delta zero where specified.
Do not reinterpret those four contracts as four new model successes.

The sum of all outer contracts is 1,604 seconds: 1,440 primary, 36 sentinel,
128 query guard. The 1,900-second phase allocation also has to cover recorded
enclosing overhead. No automatic retry follows a failed cell.

## Measurements and interpretation

Validate all public outputs using the inherited binding, inventory, geometry,
risk, deadline, ownership/cleanup and resource rules. Retain typed nonanswers,
failures and the complete requested inventory. For every block report exact
A/B, A/C and B/C coordinate losses/gains, complete-variable losses/gains and
task completion. Never net away a loss with a gain elsewhere or with an average.

Retain the actual producer and dispatch, support-closure outcome and work,
reported construction/order/cap/recovery-column metadata, batch size, samples,
positive-mass witness, and any exposed work, check-prefix or phase-time fields.
The immutable public results do not expose full construction tables, complete
check traces or isolated sampling-phase timings. Record those fields as missing;
do not invent them or change production code to obtain new timed telemetry.
Matching reported mechanism metadata is weaker than matching complete tables
and construction objects; the latter belongs to the fixed-work diagnostics.

Define timed **work density** as recorded completed draws divided by recorded
attempt wall time. That denominator includes startup, construction and checking,
so this metric is not isolated sampler throughput. For triples with matching
reported mechanism metadata and observed numerator/denominator, report

\[
  R_C = v_C / \sqrt{v_A v_B}
\]

alongside A/B, with each value and per-model median/min/max. Label the match as
partial metadata, not complete construction identity. Missing fields or
mismatched metadata receive no ratio, with an explicit reason; their coverage
and validity remain in the tables. Latency ratios belong to matched mutual
completions; a fast refusal is not a faster answer.

Six balanced blocks provide bounded diagnostic evidence, not an equivalence
or noninferiority trial. Repeatedly lower candidate work density than both
controls supports investigating execution cost. A/A variation overlapping A/C
variation does not establish equivalence or show that the original losses were
harmless. No p-value or post-outcome threshold is used to clear the HOLD.

Keep the following explanations distinct:

- **Numerical/trajectory change:** matching construction, seed, batches and
  work nevertheless lead to different accumulators or enclosures.
- **Construction change:** elapsed-time cutoffs select different closure,
  recovery or proposal objects. Compare identities and same-source controls.
- **Execution cost:** comparable constructions receive comparable allowance,
  but the candidate repeatedly completes less physical work.
- **Timing-sensitive prefixes:** equal fixed-work states coexist with different
  construction, sample or check prefixes under wall limits. This supports a
  timing explanation without proving its randomness or harmlessness.

## Fixed-work diagnostics: no public answers

Use immutable production arithmetic with explicitly recorded diagnostic hooks,
real monotonic deadlines and an independent supervisor. Do not replace clocks,
relax a public deadline, or publish a diagnostic quota as a certified public
COMPLETE result. This phase has eight PAC jobs, A/C and seeds 1/2 on two models,
each bounded by 60 seconds outer and 55 seconds internal:

| Model | Snapshot draw counts, in one pass |
|---|---|
| ObjectDetection_24 | 262,144; 327,680 |
| BN_13 | 786,432; 1,048,576 |

These counts are fixed from the already disclosed completed prefixes, before
the new measurements. The archived public request delta was `1/1000000`; its
block worker received `1/2000000` from the existing risk allocation. Retain
that distinction, the 3,072-MiB policy and all configured risk/epsilon values.

At each prefix capture the certificate's exact state, including `t`, `SA`,
`SB`, `SXX`, `SXXf`, `SXXff`, `A`, `B`, `Lam`, `Psi`, `P`, `Q`, `Qabs` and `R`,
its current interval sets, weight-moment state and a trajectory/batch digest.
Bind array shapes, dtypes and bytes; report a first mismatch without a numeric
tolerance. Require matching proposal/table/order, construction/partition/cap,
recovered-coordinate order, batch size, seed/RNG, schedule, risk allocation,
numerical widening and source/native identities before interpreting a state
difference as a numerical regression.

`Certificate.sets()` is pure in this engine. Its current enclosures at identical
work are distinct from intervals first accepted and retained at wall-triggered
checks. The latter may differ when the check schedule differs, even when the
certificate accumulator trajectory is the same. Preserve both facts.

An extended diagnostic budget can change construction. Compare the actual
diagnostic signature between arms and against all available archived/timed
fields. When the old archive lacks complete table/object digests, label the
comparison **PARTIAL_METADATA**; do not claim the full original construction
was recovered. Agreement within a new matched construction is not replay of
a different historical construction. If a deadline, memory cap, early exact
completion or unmatched structure prevents a prefix, record INCOMPLETE,
UNAVAILABLE or INCOMPARABLE with the reason.

Eight additional constructor jobs use A/C and seeds 1/2 for `1jer` and `1qt9`,
each at 10 seconds outer and 9 seconds internal. For `1jer`, conditional mode
captures the state after exactly **20,000 and 50,000 admitted rational
operations**, retains completed boxes, and records the current variable and
partial construction. This is a diagnostic operation prefix, not the original
76/77-variable wall-timed prefix. It does not promise an equal number of
completed variables before the work signatures have been compared. For
`1qt9`, closure mode compares the completed full support closure and its
logical work/state signature. The seed labels distinguish repeated launches
even where construction is deterministic. Identical operation counts alone
do not establish identical work: require the operation and state signatures.
A bounded unfinished run can be INCOMPLETE or INCOMPARABLE; an unavailable
hook stays NOT_IMPLEMENTED. Neither elapsed time nor answer count substitutes
for construction-state identity.

The fixed-work outer contracts sum to 560 seconds, leaving 40 seconds within
the phase for enclosing overhead. Every output is explicitly nonpublishing.

## Repair and conditional full-suite phase

A concrete inference or performance defect can justify a general repair. Give
it a reproducer, causal explanation and before/after controls; do not tune
rates, deadlines or task-specific dispatch until the desired results appear.
Commit and qualify the repair before measuring it. The inherited intermittent
supervisor test is a separate issue: failures on both sources establish that
it predates round 7, but do not alone establish clean worker termination or
harmlessness. A demonstrated test-only fix does not repair the inference hold.

The full preservation phase is initially disabled. It can be released only
after a genuine inference/performance repair, passing mandatory qualification,
an immutable repaired commit and a prospective budget reservation/reassignment.
It uses all 61 existing external all-marginal models, baseline and repaired
automatic arms, two repeats: **244 cells** under the original contracts. Its
worst-case outer-contract sum is 4,880 seconds, exceeding the initial
1,950-second allocation. Lower historical observed cost is not a guarantee.
If there is insufficient reserved capacity, leave it unexecuted or explicitly
INCOMPLETE; never silently enlarge the 6,000-second ceiling.

A new repaired delivery requires a complete valid matrix, preservation of every
same-repeat baseline completion, coordinate and complete-variable distribution,
no confirmed own-policy overhead under the existing `>1.25x AND >0.1s` rule,
and the four DBN_16 query gains preserved in both seeds. Any new loss is retained
and keeps integration held. This prospective evidence is separate from the
original round-7 HOLD and cannot rewrite it.

If no causal defect is identified, return the bounded diagnosis and the retained
HOLD. Do not manufacture a production change or infer release eligibility from
a green rerun, identical source text, A/A variability or absence of significance.

## Evidence return

Return committed protocol and harness identities; every raw cell, launch, log
and receipt; exact coverage differences; phase/work and construction tables;
fixed-work states/digests and all missing-data classifications; controls and
failed first attempts; reproducible analysis; a claims/HOLD disposition; and a
review bundle with restoration evidence. Keep the original round-7 records
unchanged. Report any host/toolchain difference and any unexecuted conditional
phase plainly. This task authorizes investigation and a reviewable repair,
not publication to main.

## Retained stream-loop timing clarification, before freeze

The public PAC mechanism also retains `draws_per_s`. In the unchanged engine
this is draws divided by the sum of completed batch durations: sampling,
response recovery and certificate accumulator updates. It excludes construction
and certificate inversion. Report this as a secondary **stream-loop rate**,
not as pure sampler throughput. The primary work-density comparison remains
draws divided by the block attempt wall time. Neither rate substitutes for
complete construction/trajectory identity; both use the explicitly weaker
recorded-metadata stratum in timed cells.
