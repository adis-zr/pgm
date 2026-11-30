# Shared query and planning framework: implementation return

The common query semantics and planning boundary are implemented and functionally
qualified. The descriptive external regression is valid, with observed output
losses retained. Release remains **REVIEW_REQUIRED**. No remote ref was changed.

Published prerequisite: `53fd59435c21076299ba1585243da0999d238c88`.
Qualified and scored implementation: `323c789171a0c74aa01bc473b7f5d4e367c3d493`.
Package: `0.3.3`. Numerical policy: `structural-portfolio-8`, unchanged.
The delivery commit adds documentation only; the outer packet binds its identity.

## What changed

Every public request now compiles an immutable `QueryProblem` before method
selection. It binds the original model/evidence, requested original coordinates,
error and risk contract, seed and memory limit. Each worker reconstructs the
object from its exact parsed input and checks the binding before its adapter runs.
Original factors, normalization and positive-mass obligations remain, including
for disconnected, empty and observed-only queries. This is a common semantic
representation, not a new graph-pruning algorithm.

The existing switchboard now crosses `validate_plan`. It checks method/route
compatibility, guarantee mode, prospective risk, query masks, resource admission
and bounded allowances. Its decision records distinguish inspected properties,
structural checks, unknowns and cost forecasts. They state which query work a
method actually avoids. A chosen elimination order is not labelled minimum
treewidth, and a forecast is not a proof of correctness or runtime.

All 113 preexisting algorithm/specialist files keep their published blobs. Choice
order, rates, allowance fractions, risk shares and numerical certificates are
unchanged. The previously held round-8 allocation optimization is absent. Public
API selection remains automatic. See ARCHITECTURE.md and CHANGE_MANIFEST.json.

## Qualification

The clean frozen checkout passed the serial qualification chain:

| Check | Result |
|---|---|
| Pytest | 1,150 passed; 47 subtests; 6 private-fixture skips |
| Same-host parity against the published prerequisite | IDENTICAL |
| DGP10 controls / oracle | 12/12; PASS, 9 models, 7 nonvacuous |
| Inherited D1–D90 | 39 portable passed; 51 private-record dependencies BLOCKED |
| Specialists | 56 passed; 6 private-fixture skips |
| Native setup and enforcing installed-wheel relocation | PASS |

The blocked controls are not qualified here; the Mac handoff requests the actual
private records when available. The source review is in BOUNDARY_AUDIT.md.

First outcomes are preserved. An initial supervisor launch lacked outer
PYTHONPATH and ran no tests. The next supervised chain failed because the copied
libDAI binary lacked its execute bit and the oracle environment lacked mpmath.
The binary bytes were unchanged; its mode and the isolated environment were
corrected. The labelled third chain passed without a source edit. Failed-chain
receipts remain charged. Packet-verifier controls later passed 19/19.

## External regression

The frozen panel is the existing 61-model full suite and 60 query contracts,
with two paired PGM repeats and one libDAI JT/BP repeat: 726 selected cells. All
inputs are exposed. This small regression has no statistical promotion rule.

| Cohort | Baseline complete | Candidate complete | JT complete | BP point answers | Coordinate gains / losses | Complete-variable gains / losses |
|---|---:|---:|---:|---:|---:|---:|
| All marginals | 91/122 | 91/122 | 31/61 | 61/61 | 217 / 71 | 60 / 13 |
| Query contracts | 85/120 | 84/120 | 25/60 | 60/60 | 976 / 8 | 68 / 3 |

These are task/repeat or coordinate/repeat instances. BP outputs are uncertified
points and include unconverged outcomes. The 65 censored comparator nonanswers
remain censored. Both PGM arms complete the same 45 full-suite tasks in both
repeats; the query counts complete in both repeats are 41 baseline and 40
candidate. This does not reproduce a prior host's 52/61 result or supersede it.

Validity and inventory PASS: zero validation issues, zero deterministic or PAC
interval conflicts, and zero disagreements among 80,590 JT coordinate
comparisons. The selected PGM outputs contain 281,458 published coordinate
instances. Their validity does not erase delivery losses.

Candidate/baseline median paired wall ratios on mutual completions are 1.007
(all marginals, 90 pairs) and 1.025 (queries, 82 pairs). Candidate/JT ratios are
2.254 and 1.361 (30 and 24 pairs). No speed dominance follows. Controller query
compilation has median 1.745 ms, maximum 40.517 ms; returned worker records have
median 1.830 ms, maximum 48.371 ms. These component timers do not measure every
import/allocation consequence of the change.

## Observed losses and gains

ObjectDetection_30 loses one completed full-marginal cell in repeat 1 and gains
one in repeat 2; the missed result has 659 of 660 coordinates. Query completion
losses are CSP_12/single2 (repeat 2), DBN_16/single8 (repeat 2), and
Pedigree_13/single2 (repeat 1). Gains are DBN_16/single8_deterministic (repeat 2)
and ObjectDetection_56/all8 (repeat 1).

The two short-contract losses encounter tight structural sub-allowances: CSP_12
hits its structural deadline; Pedigree_13 expires while scouting an optional
order and returns FORECAST before fallbacks also run out of time. DBN_16 has
opposite completion changes on its automatic and deterministic contracts near
the stream cutoff. These are recorded mechanisms, not proof that the losses are
random or that the added framework has no causal cost. No tuning, result-driven
rerun or loss exclusion was performed. DIAGNOSTICS.json binds the raw attempt
summaries. Literal preservation and statistical noninferiority are **not**
established by this round.

## Declared continuation

The execution environment restarted after 507 terminal cells. The next baseline
cell had START/SPAWNED events but no terminal receipt. The original run is kept
unchanged as **INCOMPLETE** in `interrupted_regression/` in the evidence archive.

Before further cells ran, the continuation declaration preserved the exact
506-cell complete-pair prefix and named the interrupted pair:
`query--ObjectDetection_56--single2`, repeat 1. Both members were run anew under
the same frozen code, inputs, seed, contracts and order. The discarded completed
candidate remains in the original evidence and is charged. The old supervisor
and worker were confirmed absent; no stale process identifier was signalled.

The selected continuation has 726 complete cell records. All source, native,
input, runtime and comparator identities were rechecked. Its frozen analysis
passes, but this is a declared continuation across an environment restart, not
an uninterrupted timing campaign. The verifier checks original bytes, prefix
reuse, exact pair replacement, prospective batch admission and deduplicated
accounting independently of the frozen analyzer.

Measured regression/setup/all-attempt charge is 2,886.384 s, plus a conservative
600 s interruption reservation (not a manufactured terminal receipt), below the
6,000 s ceiling. Including both supervised qualification chains gives 3,341.366 s
measured, or 3,941.366 s including the reservation, below the 9,000 s round
ceiling. Lightweight development, toolchain preparation, analysis and packaging
are logged separately. See ACCOUNTING.json and the evidence ledgers.

## Delivery and interpretation

The self-contained bundle, source identities, all raw selected and interrupted
cells, qualification outcomes, independent verifier and Claude instructions ship
together. Restore/replay receipts are external to the immutable packet.

This implements the common framework requested above the accumulated methods.
It makes future query reductions and property-based scheduling changes
reviewable at one boundary. It does not yet add new reductions, optimize the
planner globally, solve the dense-graph frontier, or establish a new performance
claim. Review the observed losses and complete local Mac qualification before a
publication decision. Main remains untouched by this work.
