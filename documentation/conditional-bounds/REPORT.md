# Conditional bounds: one useful question without a global normalizer

The implemented fallback passes the frozen preservation and mechanism gates. It
completes three previously failing query contracts on one exposed protein model,
and returns additional certified partial marginals on three proteins. It does
not add a full-model completion, establish broad speed dominance over libDAI, or
solve the strongly frustrated dense frontier.

## Identity and scope

Published prerequisite: `9564bfd7f5e998226be9fb3c35f1aff38feb9399`.
Qualified and scored implementation: `f22e438c92cf602e21d32da8ae54654128ced3de`.
Package 0.3.1; sole public policy automatic, provenance `structural-portfolio-7`.
Delivery commits after the scored implementation contain documentation only.
No remote ref was changed by this round.

The prior 61 external models and 60 query contracts were reused unchanged. All
are exposed. Two repetitions, fixed pre-run protocol, clean detached sources,
source/native identity before and after every cell, and end-to-end supervised
cost. The full suite has 488 cells; the query/ablation panel has 360. No primary
source or harness amendment, superseded scored cell, or post-outcome retuning.

## Measured results

| Measurement | Published automatic | New automatic | Relevant comparison |
|---|---:|---:|---|
| Full-suite completions, both repeats | 54/61 | 54/61 | libDAI JT 34/61; BP 61/61 point outputs |
| Query contracts completed, both repeats | 43/60 | 46/60 | Hull-only ablation 43/60 |
| New complete queries | — | 3 contracts on 1 model | All 36 original states of variable 22 on 1jer |
| Full-suite partial gains, repeated intersection | — | 877 coordinates; 27 whole variables | Three proteins, none fully solved |
| Baseline coordinate/whole-variable losses | — | 0 | None even in a single repeat |
| Confirmed added latency flags against baseline | — | 0 | Full median ratio 1.004; query 1.015 |

The three new contracts are `1jer--single8`, `single8_loose`, and
`single8_deterministic`. They finish in 3.35–3.57 seconds end to end under the
8-second outer contract, with 36/36 states and deterministic certificates. The
usual tolerance is 0.005; loose is 0.05. The deterministic contract sets PAC risk
to zero. These are three questions/contracts on the same exposed variable, not
three new models or fresh generalization successes.

Hull-only publishes 30/36 states in each strict and deterministic repeat and
31/36 in each loose repeat. The production method performs a genuine neighbor
refinement and certifies the remaining states. Its exact internal maximum width
on the strict singleton is about 0.0037892 before outward publication rounding.
The ablation therefore supports the refinement mechanism. The all-variable and
five-variable 8-second protein requests stop during initial bounds and perform
zero neighbor updates; their partial gains are not attributed to propagation.
Against HULL, the production all8 request loses 27 coordinates and one whole
variable in repeat 2 only, owing to the bounded timing window; there is no
both-repeat HULL loss. Preserve that fact rather than claiming universal dominance.

| Full-suite protein | New certified coordinates in both repeats | New whole-variable distributions in both repeats |
|---|---:|---:|
| 1aie | 164/765 | 3 |
| 1jer | 348/1,421 | 14 |
| 1npl | 365/1,526 | 10 |

These counts use coordinate/variable intersections across repeats, not the better
run. For example, 1jer publishes 378 then 348 coordinates. Baseline publishes
zero on these requests. Partial certification does not imply a complete marginal
for every variable or a complete model answer.

Both cohorts have PASS validity, completeness and all six release gates. Query
mechanism and propagation attribution are SUPPORTED. The separate material
latency-improvement diagnostic is FAIL: this change earns answers, not a measured
speed improvement on previous complete requests. Source, guarantee, inventory,
geometry, risk and cleanup checks remain enforced. Across the two cohorts there
are 333,872 published coordinate instances, zero deterministic/PAC conflicts,
and zero JT values outside the checked intervals in 95,424 coordinate comparisons.
Geometry and comparator agreement are empirical checks, not substitutes for the
proof and exact tiny-reference controls. JT fails on the three newly bounded
proteins, so its agreement checks do not independently validate those new rows.

## What the algorithm changes

After a block solver refuses numerical range with no published rows, a non-exact
automatic request may spend at most min(2 seconds, one quarter of its remaining
compute window) on exact local conditional bounds. The extra workspace estimate
is capped at 64 MiB and available process headroom. The policy uses no model name,
hash, trained selector, fitted rate or user tuning parameter.

Evidence is restricted exactly. Exact unary zeros can be removed, but tiny
positive values stay positive. Nonempty retained domains and strictly positive
retained pair factors prove positive global mass. Exact odds bounds enclose each
local conditional, hence its marginal. A neighbor's already-valid marginal box
then tightens the target through an exact box-simplex linear program. Validity
is preserved by expectation and intersection even on cycles; independence,
rapid mixing and computation of Z are not assumed. Only requested coordinates
are published, and exact-only requests bypass the optional approximation.

This is an implementation of a specialized bound-propagation construction, not a
claim to have invented bound propagation. The proof, primary literature reference,
complexity and refusal domain are in THEORY.md. Existing 112 algorithm/specialist
files, native kernels and accepted private-reference behavior are unchanged.
The additions are a new constructor, block fallback adapter, controls and fixed
experiment. Conservative accounting is explicitly an owned-workspace estimate,
not a theorem about Python process RSS.

## libDAI and unresolved work

The full all-marginal suite still runs JT and BP with the same qualified binary.
New automatic / JT median wall ratio is 2.132 on 34 mutual completions, with 20
confirmed comparator cost flags. For the 33 shared exact-algorithm tasks the
per-repeat medians are 1.941 and 2.526; nine/ten tiny tasks exceed 10x. BP provides
point estimates without this library's error contract; its 61/61 outputs are not
61 certified successes. Failed and censored comparator cells remain in coverage
denominators. Allocation-abort NONZERO_EXIT cells are recorded failures, not
successful comparators with invented outputs. No fresh speed-dominance claim.

The result is a concrete instance of query adaptation: a useful local question
can be certified while the all-variable request remains partial. It does not
prove a continuous smoothness law or pathwise monotonicity across independent
runs. Strong dense models can have uninformative conditional bounds.

A separate, concrete next candidate is DBN_16: querying fewer variables changes
which exact structural implementation is admitted, and a query-aware estimate
of numerator recovery work may recover its stream route. That mechanism was
identified but not implemented or tuned here. Poor global importance caps and
strong coupling still require further theory.

## Qualification and cost

At the scored clean tree: 668 pytest passes, 47 subtests, seven explicit skips;
DGP10 12/12 and native oracle PASS; same-host 16-case parity and native response
prefixes IDENTICAL; strict wheel and clean relocation PASS. Six skips and 51/90
inherited-control blocks require private records absent on this host. The other
pytest skip is an H4 preflight; H4 native execution is exercised in the wheel gate.
These missing-fixture gates must run on the user's Mac with the records present.
All pre-freeze repairs and independent reviews are recorded.

Primary charge: 2,167.241 seconds for 848 cells. Development, qualification and
setup supervised outer charge: 154.270 seconds. Analysis/packaging/restore is
separately reconciled in the delivered final ledger against the declared 7,200 s
ceiling. Setup's nested receipts are not double-counted. Small preliminary author
controls, exact/floating diagnostics and implementation labor are disclosed
separately in dev/UNSUPERVISED_DEVELOPMENT.json; no claim that those were scored.
One post-run read-only summary snippet asked for a nonexistent JSON key and exited;
it changed no file, cell, analyzer or verdict. Plot labels were clarified after
analysis to distinguish initial bounds from actually executed refinement; the
first rendering is retained and final figure/data are separately hash-bound.

The packet contains the raw cell outputs, commands, receipts, executed native
artifacts, immutable freezes, qualification logs, theory, independent reviews,
figure/data, incremental Git bundle and replay instructions. The final delivery
identity and restore receipts bind the exact shipped bytes. Mac qualification is
required before publication; no Mac performance claim is made here.
