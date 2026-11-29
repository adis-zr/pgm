# Query-adaptive round 7: a real query gain, with an integration hold

The new method makes the existing certified bipartite stream compute only the
marginals the request needs, while retaining global normalization and all
positivity obligations. Its work forecast prices that smaller computation using
the existing rate. The result is four confirmed query-contract gains on one
exposed external model, DBN_16. This is useful, bounded progress toward the
query-adaptive switchboard; it is not a dense-cyclic breakthrough.

**Do not promote this delivery.** The frozen full-suite gate remains HOLD:
full completions are preserved, but partial certified outputs regress. The
query and held-out cohorts pass their own gates. Qualification and mathematical
validity do not erase the performance/preservation hold.

## Identities and scope

| Item | Identity |
|---|---|
| Published prerequisite | `b26959890dcf75c1fa72f822d31482655d4dad39` |
| Qualified production implementation | `c85b1dd4a85234b27d5136956b4a7dd6779e45af` |
| Frozen scored source and harness | `65da3e1779d52890d552f5e55b94da3f8048e8d6` |
| Delivery tip | Bound by outer `IDENTITY.json`; subsequent changes are documentation only |
| Package / automatic provenance | `0.3.2` / `structural-portfolio-8` |
| Review branch | `feat/query-projected-stream` |

No remote ref was changed. Main remains the published prerequisite in this
checkout. The source and package configuration are identical between the
qualified production commit and the scored commit. The new experiment harness
and its controls were committed before any scored cell. All three cohorts were
frozen before execution, with source/input/native identities checked by the
existing supervised runner. No scored cell was rerun and no frozen rule was
amended after outcomes were observed.

This implementation changes three of 113 preexisting algorithm/specialist
files: structural `core.py`, `stream_float.py`, and `stream_kernel.cpp`. The
other 110 retain their baseline blobs. Supporting changes are in the structural
adapter, feature inspection, a new `planning/stream_cost.py`, the automatic
policy, package provenance, and tests. `CHANGE_MANIFEST.json` enumerates the
intentional changes.

## The mathematical construction

For a binary bipartite component with conditioned side A and independent side
B, write

\[
W(a)=u(a)\prod_{j\in B}\bigl(q_j(0;a)+q_j(1;a)\bigr),
\qquad Z=\sum_{a\in\{0,1\}^{|A|}}W(a).
\]

Each requested marginal needs its numerator and the full denominator Z.
Unrequested numerator accumulations are not ancestors of either quantity and
can be omitted. The algorithm preserves the Gray-code enumeration, product
trees, source checks, denominator accumulation, and the multiplication order
of every suffix needed by a requested independent variable. Other suffix and
numerator operations are removed.

For a fixed component plan, normalization, orientation, evaluation order, and
floating-point environment, every retained operation receives the same operands
and rounding labels. Induction over the arithmetic graph proves identical
denominators, requested numerators, and labels; the unchanged publication step
therefore produces identical requested intervals and points when both
executions complete. This is a certificate-preserving computation projection,
not a theorem about wall-clock completion or the whole portfolio's optimality.

Let M=2^m, where m=|A|, n=|B|, and T be the shared product-tree arithmetic.
For a completed enumeration, the native add/multiply call counts are

\[
C_{\rm all}=T+M(6n+1)+mM/2,
\qquad
C_Q=T+M(2n+1+3b+s)+aM/2,
\]

where a and b count requested variables on the two sides and s counts the
required suffix multiplications. The complete local query retains the legacy
ABI and its exact count. The public planner scales its existing component
units by C_Q/C_all, rounding upward, with the old rate unchanged. This is an
inspectable heuristic forecast, not a time bound. Full workspace admission is
retained, with the mask/counter overhead included.

The implementation maps queries through exact aliases and fixed states before
component recovery. Missing numerator computations remain absent, not fake
zeros. All components still establish positive mass: a zero-mass unqueried
component invalidates the entire distribution. Exact-only and zero-risk
contracts keep their existing guarantee restrictions. The public API has no
new policy or tuning knob.

The proof, precise tree/suffix counts, zero-factor cases, mapping rules and
prior-work limits are in [THEORY.md](THEORY.md). Query-directed inference is
established prior work. This round's contribution is its certified integration
into this engine and matching automatic admission. It does not remove the
exponential normalization cost or establish a new dense-graph method.

## Frozen experiment

All times are same-host end-to-end wall times, including the existing common
contract, input processing, process supervision and output. Scored runs were
serial; timed qualification was finished before scoring. Two repeats use
reversed arm order. The total experiment has 1,168 cells.

| Cohort | Scope | Cells | Baseline complete both | Candidate complete both | libDAI JT | libDAI BP points |
|---|---|---:|---:|---:|---:|---:|
| Full external suite | 61 exposed models, all marginals, 20 s outer contract | 488 | 52/61 | 52/61 | 31/61 | 61/61 |
| Query contracts | 60 exposed contracts; inherited questions, tolerances and 2/8 s limits | 600 | 41/60 | 45/60 | 29/60 | 60/60 |
| Held-out models | 10 external models from five known families; one hash-selected variable, 8 s | 80 | 7/10 | 7/10 | 1/10 | 10/10 |

The query cohort also includes the private UNPROJECTED ablation: 42/60
complete in both repeats. Candidate Grids_11--single2 completes in one repeat
only; that result is not included in 45/60. No other candidate cohort has a
one-repeat-only completion.

All 61 inherited models and 60 query contracts were already exposed. Held-out
selection used input metadata and fixed hashes without solver outcomes; model
identities were withheld from implementation until the production commit was
frozen. The ten identities were absent from available prior scored/development
records, but their families were known. This is not an unseen-family claim or
a claim that nobody previously accessed those public bytes.

The same baseline commit completes 52/61 and 41/60 here, versus the earlier
round's 54/61 and 46/60 on its host/run. In the full suite the historical-only
completions are BN_13 and ObjectDetection_24. We use this round's matched
baseline for causal comparisons; we do not present new-host timings as a
reproduction of the old completion sets.

| Gate | Full suite | Query cohort | Held-out cohort |
|---|---|---|---|
| Validity and completeness | PASS | PASS | PASS |
| Baseline completion preservation | PASS | PASS | PASS |
| Baseline coordinate and whole-variable preservation | **FAIL** | PASS | PASS |
| Confirmed same-policy overhead | PASS | PASS | PASS |
| Query mechanism | Not exercised | SUPPORTED | Not exercised |
| Cohort release | **HOLD** | ELIGIBLE | ELIGIBLE |

Across all PGM arms there are 334,678 published coordinate instances, no
geometry faults, no deterministic/PAC conflicts flagged by the analyzer, and
no JT disagreement in 108,092 applicable coordinate comparisons. External
models without a completed reference are not independently enumerated truth.
The finite-precision and probabilistic guarantees still come from the
corresponding solver certificates and their validated publication contracts.

## What improved, and why

Four DBN_16 contracts complete in both repeats where the baseline and
UNPROJECTED do not: `single8`, `small8`, `single8_loose`, and
`single8_deterministic`. They are four contracts on one exposed model and two
requested coordinate sets. They are not four new models or a new full-marginal
completion.

| DBN_16 contract | Candidate r1 | Candidate r2 | Guarantee |
|---|---:|---:|---|
| single8 | 5.195 s | 5.652 s | DETERMINISTIC |
| small8 | 5.046 s | 5.222 s | DETERMINISTIC |
| single8_loose | 5.331 s | 5.551 s | DETERMINISTIC |
| single8_deterministic | 5.292 s | 5.277 s | DETERMINISTIC |

The 8-second all-marginal request and 2-second single-variable request remain
unfinished. These cells make adaptation concrete without implying a smooth
runtime curve or monotonic completion across independently timed requests.

For the two predefined single-variable mechanism targets, actual add/multiply
calls fall from 1,547,699,346 to 1,134,560,402: a 26.69% reduction. Both runs
retain 4,194,304 configurations, identical source checks and tree updates,
the same positive scaled-component normalizer and exponent, and identical
requested enclosures, points and numerator error labels. Scheduling units fall
from 184,549,376 to 135,286,233 without a new rate fit.

This is a joint admission-and-kernel result. UNPROJECTED disables both
query-sensitive pricing and numerator projection, so it does not isolate
which change is necessary for an 8-second completion. In particular, it does
not prove that a forcibly selected legacy full stream could not finish in
8 seconds. The all-marginal stream is a numerical/work reference under its
20-second contract, not an equal-contract forced-route timing experiment.

The held-out panel has no projected-stream execution and no new completion.
Its preservation result provides portfolio evidence, not a demonstrated
generalization of this new mechanism to new model identities.

## Why integration is still held

The all-marginal analyzer correctly finds 55 lost coordinate-instances and
14 lost complete-variable-instances across six task/repeat pairs:

| Task/repeat | Baseline → candidate coordinates | Lost coordinates | Lost complete variables |
|---|---:|---:|---:|
| 1jer r2 | 298 → 282 | 16 | 0 |
| 1qt9 r1 | 31 → 15 | 16 | 0 |
| BN_13 r1 | 172 → 164 | 8 | 4 |
| BN_13 r2 | 182 → 172 | 10 | 5 |
| ObjectDetection_24 r1 | 1246 → 1243 | 3 | 3 |
| ObjectDetection_24 r2 | 1246 → 1244 | 2 | 2 |

ObjectDetection_24 loses coordinates 14:2 and 46:1, and therefore complete
distributions for variables 14 and 46, in both repeats. Projection is not
executed on these cells. Their block engine, adapter, runtime and publication
code retain baseline hashes. That narrows the cause; it does not clear the
measured regression.

The evidence identifies deadline-sensitive prefixes. 1jer's initial conditional
envelope completes one fewer variable. The existing 0.5-second support closure
on 1qt9 applies on opposite arms in the two repeats; its 16-state difference
reverses. BN_13 and ObjectDetection_24 execute fewer PAC draws. ObjectDetection
receives slightly more block allowance in the candidate yet has lower measured
draw throughput in both repeats. Random host noise has not been established
as the cause.

The query cohort preserves every same-repeat baseline answer. It nevertheless
has a diagnostic loss against UNPROJECTED on Grids_11--single2 r1: one binary
variable, two coordinates. Candidate completes only r2; ablation completes
both. All these cells use the same native-exact dispatch, without projected
stream execution. The frozen query preservation rule is baseline-relative,
which explains its ELIGIBLE verdict; we do not hide the ablation loss or change
that rule after the result.

The evidence packet includes `analysis/REGRESSION_AUDIT.*`,
`analysis/QUERY_RESULT_AUDIT.*`, and `analysis/MECHANISM_AUDIT.*` with exact
answer-set differences, raw hashes, source identities and measured work.
No diagnostic rerun was used to replace any scored loss.

## libDAI interpretation

On the 31 mutually completed full-suite tasks, candidate/JT median wall ratio
is 2.200: the candidate is slower at that median. The corresponding query ratio
is 1.473 on 28 mutual completions. On the held-out panel there is only one
mutual JT completion, at ratio 17.030; it cannot support a broad speed claim.

The full-suite fixed variable-count groups are descriptive:

| Variables | Mutual tasks | Candidate/JT median wall ratio |
|---|---:|---:|
| 1–100 | 16 | 2.334 |
| 101–1000 | 13 | 4.234 |
| 1001+ | 2 | 0.144 |

Those two larger successes do not establish a scaling law. Broad speed
dominance over libDAI is not achieved. The portfolio does complete more tasks
under the tested guarantee/resource contracts than JT, while BP returns point
outputs on every task. BP convergence is not an epsilon/PAC certificate.

The libDAI driver computes all MAR coordinates before requested-output cropping;
the whole cost is charged. This is an honest test of that driver, not a lower
bound on a query-specialized libDAI implementation. Immediate JT memory
abortions remain comparator noncompletions, not exclusions or PGM validity
faults. The same binary was freshly qualified on 11 controls; its SHA256 is
`beb2850290bdbdf353e08e8e8e9695fc8b39f5c3baa693032303e88ac9474a8a`.

## Qualification and disclosures

Qualification used Linux x86_64, Python 3.12.14, NumPy 2.5.5, SciPy 1.18.1,
gmpy2 2.3.2, psutil 7.2.2 and an explicitly recorded Clang 19.1.1 toolchain.
Host hardware visibility is restricted; `HOST.json` preserves that limitation.
Fresh, separate native caches were used after toolchain setup.

- Production checkout: 726 tests passed, seven skipped, 47 subtests passed;
  same-host parity IDENTICAL; DGP10 12/12 and oracle PASS.
- Six skips are actual private specialist dependencies. The seventh H4 native
  preflight was executed successfully in the supplemental check.
- Inherited controls: 39 portable, 51 blocked by named missing private records.
  No substitute fixtures or inferred passes were used.
- The frozen harness separately passed 33 tests. Focused projection, mapping,
  forecast, native counter and reference controls passed; the legacy native
  ABI matched in 38 tiny differential cases.
- The enforcing wheel relocation gate passed after environment repair. A new
  projected query ran from the installed wheel under `python -I`, outside the
  source checkouts, and enclosed independently enumerated truth.

The first full qualification is retained as FAIL: the restored environment
lacked setuptools, so wheel build/relocation could not finish. After installing
build dependencies, only those failed steps were rerun; the composite
qualification passes with the original failure preserved. Earlier development
failures include missing executable permission on the restored comparator,
compiler setup and a wrongly cached C++ link build, a nonexistent test filename,
and an attempt to reuse a wheel-gate temporary environment that had been
removed. Logs and labelled repairs are shipped. No scored launch failed and
no numerical source change followed the production freeze.

Scored supervisor charges are 1,782.468 s full-suite, 1,183.856 s query and
211.160 s held-out: 3,177.485 s over 1,168 cells. The declared overall ceiling
is 12,000 s. `CHARGES_PREPACK.json` records enclosing command wall times,
independent development receipts and the small explicitly unmetered static
checks; nested cell charges are not added twice. The final delivery receipt
adds packaging/restore records. No claim of fully metered implementation labor
is made.

## Delivery and next decision

The packet contains the incremental Git bundle (requiring the published
prerequisite), all raw cells/receipts and executed native artifacts, qualification
logs including failures, the wheel, frozen analyzers, proof note, input bindings,
per-member hashes, a verifier, an offline contract viewer and Claude Mac
qualification instructions. Each cohort replays all four frozen reports:
`ANALYSIS.json`, `PAIRS.csv`, `REPORT.md`, and `CONTRACTS.csv`.

Keep this as a review branch. The next bounded diagnostic should compare
counterbalanced same-source A/A and baseline/candidate sampling throughput on
the partial-loss cases, followed by fixed-draw numerical/certificate comparison
when construction signatures match. This separates timing variation from a
real execution regression. It does not rewrite this round's HOLD. A further
inference-theory advance would need to reduce shared normalization or bound
query-relevant uncertainty more tightly; merely omitting more output cannot
remove that remaining wall.
