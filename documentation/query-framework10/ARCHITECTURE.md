# Query semantics before method selection

The library now has two shared boundaries above its existing inference methods.
`planning/problem.py` defines the question being solved;
`planning/decisions.py` checks and explains the ordered computation plan.
Neither boundary introduces a new numerical algorithm.

## 1. The query problem

`QueryProblem` contains immutable original cardinalities, evidence, factor scopes,
evidence-conditioned scopes, requested coordinates and the public error/resource
contract. It distinguishes the default all-nonobserved request, an explicit full
list, a strict subset, observed coordinates, and an empty list. State recovery is
the identity map in this first implementation. Every original factor remains.

For a model weight `w(a,b,c) = phi(a,b) psi(b,c)`, asking about `a` still requires
the influence of `sum_c psi(b,c)`. A disconnected factor may cancel from a
normalized marginal only when its mass is positive. A zero disconnected factor
makes the whole conditional model undefined. An observed-only or empty query
therefore does not bypass the global positive-mass obligation. The UAI BAYES
header alone does not establish normalized conditional tables.

The controller compiles the descriptor from bounded inspection. The worker
reconstructs it from the exact rational input and checks a digest before invoking
an adapter. The digest binds source hashes, graph/domain semantics, ordered
requested coordinates, epsilon, total request delta, mode, seed and memory cap.
Absolute attempt deadlines are separate: they remain owned by the controller.
The worker also checks its prospective delta equals its policy share of the
request delta. Direct internal worker probes retain their explicit local delta.

All public adapters receive this object. Their target coordinates come from it.
The worker still normalizes over the **full original nonobserved inventory**;
omitted coordinates remain unknown during simplex checks. The controller crops
to the requested public inventory only afterward. A mismatched descriptor cannot
contribute a result. An entry refusal before reconstruction can remain a typed
nonanswer, preserving the next admissible fallback.

Descriptor construction admits extra memory before allocation and polls the
existing clock. The charge includes retained inspection/parsed-model estimates.
The estimates are conservative; they are not measured RSS and can refuse a
near-cap request earlier than before. Process-tree supervision remains the
physical-memory guard. Compact diagnostics are prepared before publication.

## 2. The plan evidence

The existing policy proposes its ordered candidates. `validate_plan` checks
registered method eligibility, route/configuration compatibility, guarantee mode,
prospective risk, one attempt per allocated backend, bounded allowances, and the
query masks supporting discounted work forecasts. It records:

| Kind | Meaning | Limitation |
|---|---|---|
| Observed facts | Original domain/factor sizes, conditioned arity, source zeros | Zeros do not prove sparse intermediate messages |
| Structural checks | Forest, pairwise/bipartite form, addressability checks | These do not certify numerical output |
| Forecasts | Existing physical work/volume and frozen-rate estimates | Missing estimates remain unknown; work-only time excludes overhead |
| Required execution checks | Applicability, resource admission, mass, certificate, cleanup and deadline | Every method still crosses its numerical checker |

A chosen elimination order's physical volume is not the minimum treewidth.
Forecasts justify scheduling heuristics, not correctness or optimality. Optional
forecast refusals leave unpriced bounded fallbacks available. The existing choice
order, rates, configuration, allowance fractions and risk shares are unchanged.

## What each method actually does

| Method | Query-dependent work | Work retained |
|---|---|---|
| Compiled structural contraction | Requested reverse closure | Global forward elimination and admitted workspace |
| Projected bipartite stream | Requested recovery | Global enumeration and full workspace |
| Block and conditional bounds | Requested recovery and eligible local certificates | Required global model and normalizer/mass reasoning |
| Response sampler | Requested response observers | Global chain and checked confidence obligations |
| Quotient planner | Final public cropping | Full original model and output recovery |
| Other structural routes | Final public cropping | Existing full structural computation |

This makes query awareness mandatory at the interface without claiming every
method already avoids all unnecessary work. It does not perform Bayes-ball
pruning, eliminate new variables, change a sampling law or establish a new
complexity bound. Those can be added behind this common semantic boundary.

## Inspecting a decision

The public API remains automatic, with no policy/backend selector. In a result:

- `query_problem` gives the bound descriptor identity and compact obligations.
- `dispatch[i].planning_evidence` separates facts, structural checks, forecasts,
  query-work capability, allowed guarantees and prospective risk.
- `attempts[i].expected_problem` records the controller's required identity.
- `phase_timings.query_problem_s` records controller descriptor construction;
  each worker records its own independent reconstruction time.

The package is 0.3.3; scheduling provenance remains `structural-portfolio-8`
because its numerical policy is unchanged. The unrelated held round-8 allocation
optimization is absent. Framework schemas identify this change independently.

## Verification and limits

Tiny independent examples check semantic preservation, and adversarial tests
change the source/contract/digest/risk allocation before backend entry. Existing
publication and cleanup tests retain their assertions; fixtures now provide
complete semantic metadata and acknowledgments. Deadline tests inject expiry at
the publication boundary instead of counting unrelated earlier clock polls.

All preexisting algorithm and specialist blobs must match the published baseline.
Qualification and the external regression are recorded separately. Finite
wall-clock variation may change delivered partial coordinates even with identical
arithmetic. This round's small regression is descriptive, not a new statistical
noninferiority or libDAI speed-dominance claim. All benchmark inputs are exposed.
