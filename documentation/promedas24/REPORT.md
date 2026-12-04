# Promedas round 24: complete-plan competition

**Point 1 is closed for the migrated Promedas boundary. Point 2 is advanced but
not closed under its frozen performance rule. Main remains on HOLD.** The code
is functionally qualified and every final-panel answer is preserved. Remaining
runtime and same-work throughput observations have not all acquired a causal
explanation. Successful follow-up runs do not waive them.

Parent review: `45dd69cd41a67345e1f4f66208da7379f8cedc42`.
Tested implementation and tests: `7beab4f5e7582974e96e7cc35e2f43c4444714a8`.
Actual main: `8effacbba4db06de5fc7314fec25067b2b32d274`, with the previously
qualified observational CPU-receipt patch. Its patch SHA-256 is
`9f7296fb5679be49a6d5f485ef6173ac17ba26cc0f242bd7a081069615ab47ef`.
Final delivery adds reports and evidence identities to the tested source.

## What changed

The common planner constructs the signed-evidence query schedule before choosing
an executor. It can now compare that complete route with a constructed native
contraction order and requested reverse closure. Both costs name parsing,
construction/execution/recovery, startup, checking/publication, cleanup and
memory. Measured nonnegative coefficients come from 172 already exposed
forced-route receipts, frozen before the new comparisons; no model name or
saved answer enters dispatch. Costs remain forecasts, never certificates.

The selected signed worker independently checks the original parameters and
consumes the transported query instructions. It no longer enters the broad
integrated block engine to rediscover a route. The selected native worker
consumes its order and reverse closure with support scouting and source-DAG
fallback disabled. The parent still independently validates publication.
A checked worker checkpoint is reused immediately, removing one duplicate
normalization pass. Global normalization and positive evidence mass remain
mandatory for every question, including an empty requested set.

The first comparison exposed an ownership error in optional exploration:
startup, source parsing and publication were counted as money that another
route could save. The repair caps graph search at one quarter of the retained
signed route's *avoidable* forecast, also reserving its full execution/return
window and enforcing the older search cap. An unaffordable signed route cannot
suppress alternative planning. Exact-only requests spend no search on an
ineligible enclosure route. The existing pairwise forest path remains direct.
The numerical algorithms and confidence rules are unchanged.

## Qualification

Final full suite: **4,097 tests plus 47 subtests pass**. All **90 historical
controls pass**, with component source identities recorded in QUALIFICATION.json.
Parity is IDENTICAL; DGP10 and oracle checks, 62 specialist tests, wheel build,
and clean relocated-wheel probes pass. The wheel/parity source tree is exactly
the final production tree; the later change is to D1 and its test controls.
libDAI's binary qualification passes all 11 controls.

First failures are retained. Three old deadline tests injected latency into the
removed duplicate validator; they now inject at the actual checkpoint validator
and still require late-output suppression. Timing-schema and installed-policy
expectations were updated, including a negative old-policy control. D1's old
two-second run sometimes returned before sampling and its control discarded the
status, then raised KeyError on `draws`. The exact original refusal cannot be
recovered; five diagnostic repetitions completed. D1 now requires *complete*
PAC publication before equal-draw replay, using the same 30-second safety ceiling
as the replay. Refusal, zero draws and incomplete publication cannot pass;
corrupted draw counts, accumulated weight and risk accounting all fail the
actual control. This is a correctness-control repair, not a claim that dense
sampling meets two seconds. The separate real-deadline controls remain in place.

## Final frozen comparison

Unchanged exposed panel: 28 original archived Promedas inputs, 96 queries and
contracts, 8-second outer allowance, 3 GiB, one numerical thread. Main, published
review and candidate run serially with reversed alternating order on repetition
two. Forced routes run once per task; libDAI runs the 84 normal query tasks.
All 936 cells, source/native/input identities and 5,760 raw artifact hashes were
checked. No answer-interval inconsistency was found.

| Arm | Completed | Published coordinates | Total end-to-end seconds |
|---|---:|---:|---:|
| Main | 174/192 | 59,722 | 192.95 |
| Published review | 192/192 | 61,388 | 113.27 |
| Candidate | 192/192 | 61,388 | 81.09 |
| Forced signed route | 96/96 | 30,694 | 46.30 |
| Forced structural route | 76/96 | 24,684 | 78.49 |

Candidate has **no completion, coordinate-set or guarantee losses** against
either baseline. It returns 184 DETERMINISTIC and 8 EXACT results; these are not
PAC demonstrations. Relative to shared complete tasks, candidate median time is
**0.902 times main** and **0.801 times review**. Total time includes unsuccessful
baseline runs, so it is not a substitute for that paired comparison.

There are still **8 threshold slow pairs versus main and 4 versus review**
(threshold: greater than 1.25 times AND more than 0.1 seconds slower).
The first frozen implementation had 11 and 9 respectively. The complete first
936-cell run is retained, including the exploration-budget failure.

The chooser/best-completing-forced-route ratio improves from **1.167 median,
1.878 maximum** in the first run to **1.042 median, 1.811 maximum** in the final
run. Forced threshold crossings fall from 21 to 9. A failed forced route is
never counted as a cheap answer. Of 192 automatic decisions, 64 compare two
constructed plans and 128 admit the sole priced plan; 151 consume signed
instructions and 41 consume native orders. A sole plan is explicitly labelled
as such, not called a cost comparison. Every executed migrated instruction and
recovery work count was audited against its retained plan.

Median optional search is **6.06 ms**, maximum **116.30 ms**. The largest
cooperative cutoff overrun is **19.79 ms**, so this is not a hard zero-overrun
bound. Median full-cost forecast error (actual minus forecast) is -26.70 ms;
the largest underprediction is 683.42 ms and overprediction 100.14 ms. These
errors are published rather than treating forecasts as resource guarantees.
PLANNING_BOUND.md states exactly the conditional, forecast-relative bound.

## Query adaptivity and libDAI

Single-coordinate questions are faster than all-coordinate questions in 53/56
paired candidate cases; eight-variable questions in 56/56. Median small/all
time is **0.728** and **0.736**, saving about **102 ms** end to end in each group.
For 42 pairs in each group, both executions use signed plans: the same global
normalization work is retained and the executed query recovery work decreases.
The forced signed arm independently demonstrates work removal on all 28 models.
One single/all timing comparison crosses the slowdown threshold; the raw
analysis retains it. This panel is exposed, not a new generalization test.

libDAI junction tree completes **72/84** tasks, with all checked outputs within
epsilon; the worst error upper bound against PGM's certified enclosures is
2.511e-10. On those successes, PGM's median cost is **7.26 times libDAI JT**.
BP finishes **84/84**, but **62/84** have at least one demonstrable error greater
than 0.005; worst error lower bound is **0.38235**. PGM's normal-query arm
completes all 84 tasks with checked guarantees. These comparisons do not assign
a certificate to libDAI's floating-point output or claim that PGM is faster.

## What still prevents closing point 2

All original exceptions are listed with phase receipts in LATENCY_FINDINGS.json
and the full SLOW_PAIR_ANALYSIS.json in the evidence archive. They fall into
three classes, rather than 21 model-specific repairs:

1. **Priced additional planning.** Graph search explains much of the forced-route
   overhead. For Promedus_14/all it spends 88.0 ms, while the selected and forced
   signed numerical adapters both take about 278.8 ms. For Promedus_18/all,
   search spends 71.1 ms and adapters take 228.2/221.5 ms. The new rule bounds
   this expenditure relative to avoidable forecast work. Source checking and
   remaining lifecycle differences are reported too.
2. **Runtime initialization and completion.** Examples include worker entry CPU
   255.1 ms on Promedus_34/single, despite only 37.0 ms of worker computation;
   controller entry CPU 222.6 ms on Promedus_13/all; and a **154.1 ms gap after
   worker publication** on Promedus_26/single. Startup-only probes reproduce
   long imports on main and review without any graph: identical module counts,
   time concentrated in ordinary import/bytecode/class construction. This
   identifies the subsystem, not the ultimate host cause. The post-publication
   observation is not yet explained.
3. **Variable time for identical work.** Promedus_18/single uses the same signed
   fingerprint and work counts as its forced arm, yet normalization takes
   112.9 versus 53.1 ms and recognition 20.1 versus 4.4 ms. Promedus_19/eight's
   identical planned adapter takes 177.4 versus 115.3 ms. The repeats do not
   establish an algorithmic difference or explain the original throughput gap.

The predeclared follow-up runs all 21 flagged comparisons six times in
alternating order: **252/252 complete**, with only **1/126** pairs crossing the
threshold again. For example, Promedus_26/all still pays a median 69 ms versus
main, with a maximum 83 ms in those repetitions; this extra cost is not hidden.
Disappearing threshold crossings alone do not close the originals.

A further fixed 100 candidate/100 review probe adds shutdown and child-resource
receipts. Publication-to-owned-close has medians 17.2/17.6 ms and maxima
28.2/27.4 ms, and does not reproduce the original 154.1 ms gap. Twelve Python
profiles likewise show ordinary final writes and shutdown. Profiler overhead
changed the selected route in two candidate probes; those are labelled, not
used as performance evidence. Syscall tracing was attempted but ptrace is not
permitted in this host; that failure is archived. No approval bypass was used.

**Therefore point 2 remains OPEN under the frozen rule.** The implementation
and measured median efficiency have advanced substantially, but an unexplained
lifecycle or same-work throughput event cannot be converted into a performance
preservation claim by averaging or rerunning it away. No new source change is
justified by a model name or by an unconfirmed host hypothesis.

## Scope and next decision

This is a review checkpoint, not a main merge. Complete-plan competition is now
a real common-planner decision on this family, and its workers consume what was
planned. Broad cheapest-method optimality, hidden difficulty/PAC adaptation,
a general true-cost regret theorem, dense graphs, learning and unseen-model
scaling are outside this round's established claims.

The remaining task is bounded attribution of process lifecycle and same-work
CPU costs, using the retained exceptions and an observation setup that can see
worker shutdown/exit and host scheduling without changing the selected plan.
If that exposes additional library work, repair that subsystem generically and
rerun its controls and the frozen comparison. If it establishes an external
execution-environment effect, document its measured limits explicitly before
revisiting the performance gate. Do not start another inference method or widen
the benchmark family to avoid this finding.
