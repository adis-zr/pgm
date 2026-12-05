# Promedas Round30: first constructive quadratic-work route

We now have a working, certified research method with a quadratic arithmetic
schedule for a defined Promedas regime. It completes every size in the frozen
growing control sequence. It certifies **10 of the 28 real models**. The
remaining cases expose two distinct mathematical limitations, rather than
unexplained timing losses.

**The family-wide smoothsort milestone remains open.** This candidate is not
installed in the public switchboard. The accepted inference runtime and its
easy-case behavior remain unchanged. This round supplies a method, a scoped
proof, actual work curves, independent checks, and a diagnosed coverage gap.

## What changed

The new research path checks the original conditional tables for independent
binary causes feeding noisy-OR chains and positive findings. It conditions
observed roots explicitly. It then compiles a source-bound question plan and
executes that plan, sharing likelihood updates and accumulator-prefix recovery.
There are no Promedus filenames, case lists, fitted timing constants or
benchmark-specific branches in recognition, planning or execution.

The method sums explanations with zero, one or two active unobserved random
causes. It separately bounds the probability mass of every omitted explanation.
The certificate retains the evidence denominator: a small prior probability
does not imply a small posterior probability after conditioning on the findings.
Every published point has a deterministic absolute-error certificate at
epsilon 0.005. No samples or confidence budget are used.

Queries include original disease roots and internal accumulator variables.
Smaller questions omit unnecessary prefix recovery while preserving all global
evidence and positive-mass obligations. Workers validate the source and plan
fingerprints. Numeric, memory and deadline failures refuse publication.

Searching likely diagnoses and bounding unexplored mass is established work;
this report makes no novelty claim for that principle. The constructive result
here is its sparse shared execution schedule, original-coordinate recovery and
qualified implementation. The theory note links the relevant prior discussion.

## Precisely what is quadratic

Let `s` be source table entries plus scope references plus requested coordinates
plus one. Accuracy is fixed at 0.005. The schedule has the bound

```
O(S + R² + M² + R E + M E + R Lq + q) = O(s²)
```

Here R is the number of random roots, M the positive findings, E the distinct
root/finding incidences, Lq the required shared prefix length, and q the output
coordinates. Each cause participates in only R retained explanations; its
incident factors and requested prefixes are updated on those explanations.

The predeclared conservative directed-endpoint envelope is
`4096 + 256s + 256s²`. All 80 counted tasks obey both this envelope and the
sharper incidence-visit bounds. The implementation uses explicit MPFR directed
rounding at `256 + 2 bit_length(S + 2n + 1)` bits and checks scalar widths and
numeric range. Small-model tests compare against full original-variable
enumeration, including hard zeros and impossible evidence.

This is a quadratic **abstract arithmetic schedule** with a bounded-width
word-RAM interpretation. Strict quadratic bit complexity and a quadratic
end-to-end public-engine bound have not been proved. Increasingly long accuracy
encodings would also need to enter the cost model. On the dense controls,
source size itself grows quadratically in the number of causes; the arithmetic
there grows approximately cubically in the cause count. The horizontal axis
therefore always states model-plus-query size.

The plots keep two different dotted lines distinct: the proved numerical
envelope, and a normalized quadratic growth guide anchored at the first size.
A finite curve below the latter is evidence, not an asymptotic proof. Neither
line turns a refusal into a completed inference.

## Growing controls and external comparison

The frozen sequence has R=M=8,16,24,32,48,64. Every cause connects to every
finding. One broadly effective cause and a bounded total ordinary-cause prior
mass give a nonempty growing regime in which the retained mass stays bounded
away from zero and the omitted-mass bound suffices. This is an explicitly
constructed mechanism control, not a fresh real-data benchmark.

All six base sizes complete certified full-query answers:

| Causes / findings | Encoded size s | Directed endpoint operations | Whole Python VM instructions | Precision |
|---:|---:|---:|---:|---:|
|8|817|19,350|2,270,427|276 bits|
|16|3,297|135,966|8,961,497|280 bits|
|24|7,441|438,950|24,807,861|282 bits|
|32|13,249|1,017,390|53,662,481|284 bits|
|48|29,857|3,356,990|165,778,147|286 bits|
|64|53,121|7,867,470|376,184,887|288 bits|

Input size grows **65.02x**, endpoint operations **406.59x**, and Python VM work
**165.69x**. The quadratic growth guide grows **4,227.55x**. The schedule proof,
rather than a fitted exponent through these six points, supports the asymptotic
claim within its stated computational model and completion regime.

For the same six growing full-query controls:

| Method | Answers completed | Numerical status |
|---|---:|---|
|New research candidate|6/6|All deterministically certified|
|Accepted main, automatic|2/6|Both deterministically certified|
|libDAI JTREE|2/6|Both within tolerance against independent references|
|libDAI BP|6/6|All within tolerance here; no interval or PAC certificate|

The hidden-difficulty controls preserve graph and question while multiplying
ordinary-cause priors by 4 or 16 at sizes 8,32,64. Including those controls gives
12 models, each with singleton and full-query questions. The candidate certifies
9/12 full questions: all base and 4x cases, no 16x case. Its certificate detects
the loss of concentration, but its representation does not yet adapt to repair
it. Accepted main completes 4/12. JTREE completes 4/12, all within tolerance.
BP returns all 12, with 10 within tolerance and two outside: the size-8 4x and
16x cases have maximum errors approximately 0.0184 and 0.0955.

The external campaign has 48 plain/counted pairs. JTREE returns 8/24 questions,
has 16 complete ledgers and eight censored counters. Two plain/count pairs
differ in refusal timing/status; neither becomes a completion. BP returns
24/24, with 20 within tolerance and four outside; all 24 ledgers and paired
outputs agree. Every source, query, binary, raw answer, ownership receipt and
counter summary was replayed after the campaign.

Accepted main was run plain and counted on all 12 full questions, using its
actual accepted source and pinned compiler environment. Both arms complete the
same four questions and pass independent numerical checks. Six counted attempts
have complete ledgers; the other six retain censored work. Their different
refusal statuses under observation are recorded, not reclassified as inference
regressions. Candidate supervision allowed 120 seconds, while the existing
comparators retained their 60-second internal / 62-second outer allowance;
every candidate growth/hidden-difficulty run actually finishes within 31
seconds counted, and within 4.1 seconds plain. No success relies on its extra
supervision headroom.

The work units remain separate. Python VM totals exclude native interiors;
the graph therefore shows main's native adds/multiplies separately. Candidate
MPFR endpoint calls retain their precision. libDAI uses the unchanged qualified
LLVM IR observer, with binary64 inference. Opaque library calls are recorded
as boundaries. No conversion factor or cross-engine speedup is inferred from
dividing these different instruction units.

## Real Promedas: what the failures mean

All 28 original models remain in the panel, each at singleton and full scope.
The candidate certifies 10/28 at either endpoint. The accepted automatic engine
already certifies 28/28; this new method is not a replacement for it.

An independent exact evidence-mass calculation separates the remaining 18:

| Finding | Models | Meaning |
|---|---:|---|
|Certified with the implemented remainder bound|10|This retained representation and certificate suffice|
|Remainder bound too loose|3|The true omitted mass is below 1%, but its upper bound is too large|
|Retained region too small for this uniform enclosure|15|Even the true omitted mass exceeds 1%|

The three loose-bound cases are Promedus_14, _24 and _26. Their actual omitted
posterior fractions are approximately 0.325%, 0.482% and 0.722%. The implemented
mass caps are about 220x, 7.7x and 32x the actual omitted mass. A better bound
could close these without changing the retained explanations.

For the other fifteen, tightening that same bound alone is insufficient. The
two-cause region misses 1.63% to 94.26% of posterior mass; Promedus_30 is the
94.26% case. They require a richer representation or query-specific treatment
of omitted explanations. The 1% threshold is sufficient for this uniform
enclosure at epsilon 0.005. It is not an impossibility theorem for other
representations, nor a claim that every individual marginal is inaccurate.

The completed original cases are _12, _15, _18, _22 and _31 through _36.
Even among these, nine have higher Python VM work than frozen main, by
2.68x–3.63x; _18 uses 0.87x. The methods use different arithmetic internally,
so these are VM comparisons, not wall-time or physical-instruction ratios.
They are sufficient reason not to install the research method indiscriminately.
The original-endpoint plot keeps those costs beside the unchanged main and
libDAI baselines, including inaccurate external answers and refusals.

## Qualification and repairs

Full qualification at `20802b55b891fc52c97cb9489db785d46d48c25d` passes:
**4,279 tests plus 47 subtests**, all **90 historical controls**, 62 specialist
conformance tests, identical public parity, DGP10 checks and oracle, wheel
build and clean installed-wheel relocation. This includes 103 new inference
controls and nine controls for the historical checkpoint-test repair. There
are no blocked controls or waived failures. Later changes add only report,
plot and archive-audit code, which is exercised on the frozen raw records.

The new inference controls exercise exact enumeration, independent references,
hard zeros, observed/deterministic roots, repeated roots, internal questions,
empty questions, positive mass, altered plans, memory admission, deadline
interruption, numeric range refusal and independence from ambient MPFR
precision. All **80 candidate pairs / 160 executions** have matching plain and
counted answers, complete VM ledgers, closed ownership, valid source/contract
identities, and independent point-error checks within tolerance. Forty-two
attempts refuse certification; these are expected mathematical outcomes, not
test failures or cheap successes.

During implementation the tests caught an MPFR conversion that stayed rational,
ambient rounding in output compaction, and an exception path that charged an
uncalled second endpoint. Those were repaired before the final numerical freeze
`001068d`. The qualified code counts each actual endpoint call immediately
before entry and retains spent work on numeric refusal.

The first environment-correct full qualification found one historical control
failure, D87. Its runner retained a valid completed checkpoint when the clock
expired inside the next one, but the test required the word "allowance" in the
stop message. The test now checks both legal deadline positions and verifies
the certificate's count against the last completed checkpoint and the
interrupted progress. Nine targeted controls reject inconsistent or unchecked
progress. The production runner was not changed; the complete qualification
was rerun after the repair. The earlier failure receipt remains in the archive.

Earlier baseline/setup attempts without the pinned compiler path failed native
setup. Those are excluded environment pilots, not algorithmic comparisons.
The environment-correct reruns above are the qualifying evidence. The initial
floating probe suggesting nine real completions was also only a diagnostic;
explicit observed-root conditioning in the implementation gives ten. The first
candidate measurement pass preceded endpoint-accounting hardening and is
superseded by the final frozen counts in this report.

## What remains, and the next architectural step

1. **Broader certified coverage under a bounded schedule.** Replace the
   two-cause cutoff's missing mass with a compact representation of many-cause
   explanations, or a query-specific remainder certificate. Use the 3/15 split
   as falsification targets. Blindly increasing the cutoff loses the current
   general quadratic proof; any extension must carry its own work bound.
2. **A complete-path bound and useful admission rule.** The shared planner must
   price recognition, construction, recovery, checking and publication before
   selecting this route, and preserve accepted easy cases. A research numerical
   bound does not supply that public-engine contract.
3. **Evidence beyond constructed controls.** Keep the frozen curves, improve
   the real failures through the same general rule, and then test untouched
   Promedas-family inputs. These original models have all been exposed.

The immediate next experiment should test a richer bounded representation
against the exact omitted-mass diagnostics, before integrating another default
switchboard choice. That targets the shared cause of fifteen failures and
avoids model-specific patches. The runtime tree remains exactly
`1c4ee1b3773b9d34d0613b48a45c186eecf117a0`, identical to accepted main
`46379545caa7bcb6cd6fbff7fbb8b220008ea538`.

See `THEORY.md` for the certificate and schedule proof, `REPRODUCTION.md` for
commands and archive replay, and `results/` for compact qualified receipts.
