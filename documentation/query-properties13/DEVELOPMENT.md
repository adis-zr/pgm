# Development and first outcomes

The round protocol was committed before new source changes. The original bundle
was restored into an empty repository and its historical mechanism/regression
analyses reproduced byte for byte. Historical incomplete round12 measurements
are preserved separately and supply no cells to this round.

Initial source review found three distinct boundaries: optional query-price
construction could discard a completed forecast; a local block construction
cutoff could bypass existing conditional certificates; accepted answers could
be lost during return/publication. Additional shared-compiler allowance and
call-local memory accounting controls address generic architectural defects,
without claiming they caused cells that never executed a shared program.

First supervised development snapshot ccfac35: 38 forecast/fallback/legacy
adapter controls passed (0.520s outer receipt). The same 26 new tests were then
run against clean held d1d6520 with its source path forced: 14 failed and 12
passed (0.699s). Six failures reproduce the discarded-full-forecast branches,
one exercises the missing adapter behavior, and seven are expected absence of
the newly introduced helper interface; the latter are not independent causal
regression reproducers. Both first outputs and receipts are retained. No test
was rerun merely to obtain a preferred timed outcome.

Source inspection confirmed that exact lexical zeros, exact factor identities
and scope/cardinality plans refer to the supplied model. No sampled support or
fitted numerical rank was promoted to an exact property in the reviewed public
paths. The new dense inputs explicitly preserve this distinction.

The public policy record now identifies the expanded typed local fallback and
its query-properties13 adapter revision. Candidate ordering, numerical rates
and prospective risk shares retain structural-portfolio-8; package/source
identities distinguish this implementation. Historical protocols stay unchanged.

Further qualification, mechanism and scored outcomes are recorded in their own
frozen receipts and the final report. This note records development, not a
performance result or promotion decision.

Construction snapshot b963eb5 passed all 58 construction, arithmetic-harness and
shared-execution controls (1.476s supervised). The five selected new construction
controls failed against held d1d6520 (0.462s): optional-compiler allowance in exact
and PAC recovery, both precise local construction boundaries, and sequential
temporary tape release. These are observed behavioral failures, not missing
helper names. The after controls retain hard-expiry, independent truth and
unpublished-answer checks.

Full qualification at b963eb5 passed in 233.334s supervised: 1,496 tests and 47
subtests, six private-fixture skips, identical same-host parity, DGP10 checks and
oracle, 39 portable inherited controls and 51 explicitly blocked records,
specialists, and clean installed-wheel/native relocation. No unresolved child
processes were recorded. The scored source 870cf843b11f3f166366f0c9c2a863660cb374b0
has byte-identical production sources and pyproject.toml to this qualified source.

The first dense harness test at 289efd8 had 44 passes and one failure: a truncated
scope exhausted a generator and raised RuntimeError instead of the reader's
ValueError refusal. A one-line harness-only correction made all 45 dense and
arithmetic-harness controls pass at 870cf84 (0.618s supervised). Both first logs
remain retained; no scored benchmark cell existed before this correction.

The 24-cell fixed-work comparison at 870cf84 is valid and bit-identical to held
d1d6520, with identical checked execution counters and 5.046293s charged. This
establishes identity on the fixed fixtures, not runtime monotonicity or a general
proof of every numerical path.

The complete first external campaign at870cf84 is valid:968/968 cells, zero
validation issues,4003.045447s including setup, preservation OBSERVED_LOSSES.
Full-marginal completions were main92/122,held93/122,candidate93/122; query
completions were86/120,87/120,84/120. Coordinate gains and losses are both retained
in ANALYSIS.json/PAIRS.json. All four candidate completion-loss pairs were queried
cases: CSP12/single2 twice, ObjectDetection56/all8 repeat1, and Pedigree13/single2
repeat1. Exact requested-coordinate audit showed that all eight below-accepted-
count flags were cropping of unrequested decoded rows, not erased requested
answers. No changed native numerical work or ownership leak was found in the
admitted-identity execution-cutoff cases. The conditional quarter-share policy
was confirmed intentional and remains unchanged.

FOLLOWUP_PROTOCOL.md was committed before inversion-retirement edits; its native
first-forecast amendment was committed before that additional edit. Both first
measurements and subsequent exposed-case review remain identified as adaptive
development. A complete first-run recovery checkpoint was saved before numerical
follow-up, including all original cells and the unqualified follow-up code.

At follow-up source75e57d0 the first targeted controls produced114 passes and four
failures, all native admission fixtures. Their64MiB cap equalled the physical
forecast's fixed64MiB base and left no headroom for even the tiny model; production
correctly refused. Test-only commitbbf6221 sets128MiB and adds an explicit check
that the unchanged real forecast is admitted before deliberate refusal mutations.
All118 controls then passed (1.020s supervised). Original failures remain under
development/followup-controls-a; the passing rerun is followup-controls-b.
Production is byte-identical between75e57d0 andbbf6221. Full numerical qualification
and new frozen scored runs are required separately.

The first full follow-up qualification at bbf6221 remains recorded as FAIL:
1,600 tests and 47 subtests passed, six private-fixture instances were skipped,
and one existing query-recovery test failed. Its published-row truth, accuracy,
positive-mass and fixed-risk assertions passed; its final assertion incorrectly
required a numeric all-coordinate current-prefix diagnostic after the legacy
final check had omitted every already-published coordinate. The prospectively
declared retirement contract requires `None`, zero current coordinates and an
unavailability reason in that case. The test now covers both legacy final-check
and anytime-return reuse paths while retaining all numerical publication checks.
Production code is unchanged by this correction.

Every other qualification step passed: native setup, identical same-host parity,
12 DGP10 checks, the nine-model DGP10 oracle (seven nonvacuous), 39 portable
inherited controls with 51 declared blocked records, specialist conformance,
wheel build and clean wheel/native relocation. The original qualification logs
and FAIL verdict remain under `qualification-final/qualification`; the corrected
test and complete qualification require a separate rerun.
