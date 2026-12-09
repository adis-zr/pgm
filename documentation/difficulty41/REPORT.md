# FM41 | Where the unchanged engine first lost a route

9 December 2026 · Executor report for Field Marshal review · Local research only

**All 24 ordinary requests completed and all 1,104 coordinates passed exact validation. The first route lost as size grew was streaming.** At 48 variables the work estimate excluded streaming from the initial bipartite choices. Contraction answered both scopes at both densities. The matched odd-cycle cases also finished. The slowest primary took 16.655 seconds in the API and 16.813 seconds including process startup, checking and cleanup.

**The price reversal grew to seconds.** At 44 variables with 75% cross edges, the planner forecast 2.278 seconds for streaming and 4.488 for contraction on the focused query. Automatic streaming actually took 6.019 seconds. The admitted contraction companion took 2.576. Both were right. The frozen confirmation rule picked the 48-variable focused requests, where streaming was unavailable. Those repetitions establish continued completion and leave the two-route timing reversal unreplicated.

## Verdicts

| Question | Finding |
|---|---|
| Validity | **PASS on fresh exact checks. Historical whole-interval validation remains INCOMPLETE.** All 35,408 published points met the point and radius tests. No contradiction. The same 15,980 Promedas coordinates remain unknown under the stronger enclosure test. |
| Preservation | **PASS.** Eight ordinary controls retained 32,928 coordinates, guarantee labels, numerical answers, precision, method paths and measured work. |
| Fresh coverage | **COMPLETE.** 16/16 bipartite requests and 736/736 coordinates, plus 8/8 odd-cycle requests and 368/368 coordinates. Every primary used one attempt. No partial or unvalidated result. |
| Completion frontier | **FRONTIER_NOT_REACHED** in all six series and scope combinations. The largest validated size was 48 in each. No engine noncompletion to replicate. |
| Choice quality | **MIXED.** Four single comparisons exceeded both thresholds on both clocks. No completion rescue. No selected request met the three-observation rule on either clock. |
| Harness and delivery | **PASS.** Seven setup checks, 94 evaluation slots, 101 closures and zero unrun evaluations. 606 seconds debited. Source and historical tests are identical to the pinned engine. |

## 1. The measured ladder

The only fresh denominator is the 24 automatic calls below. Each size has two connected bipartite models and one matched high-density model with a single extra edge between left vertices sharing a neighbor. That edge creates a triangle. We retained the FM40 SHA-256 namespace, seed 4001, κ = 8, positive integral factors and empty evidence. ALL asks for both states of all n variables. FOCUSED asks for both states of four fixed original variables. Each process called the externally installed public API in automatic deterministic mode with ε = 1/200, δ = 0, 3 GiB, 20 seconds API and 22 seconds owned.

**Each cell gives API / owned seconds.** All entries are independently validated successes. The coordinates column is the combined ALL + FOCUSED count for each graph, repeated across three graphs at that size.

| Variables | Coordinates per graph | 25% ALL | 25% focused | 75% ALL | 75% focused | Triangle ALL | Triangle focused |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 36 | 72 + 8 | 0.521 / 0.687 | 0.439 / 0.586 | 0.792 / 0.945 | 0.722 / 0.891 | 0.690 / 0.843 | 0.618 / 0.761 |
| 40 | 80 + 8 | 0.422 / 0.582 | 0.445 / 0.590 | 2.094 / 2.254 | 1.903 / 2.045 | 1.714 / 1.861 | 1.054 / 1.201 |
| 44 | 88 + 8 | 0.471 / 0.615 | 0.444 / 0.584 | 6.916 / 7.084 | 6.019 / 6.181 | 4.474 / 4.620 | 2.647 / 2.793 |
| 48 | 96 + 8 | 0.891 / 1.048 | 0.713 / 0.858 | 16.461 / 16.679 | 8.124 / 8.278 | 16.655 / 16.813 | 9.117 / 9.275 |

The four sizes contributed 240, 264, 288 and 312 validated coordinates. Automatic chose contraction on all eight lower-density cases and all eight odd controls. It chose streaming on the six higher-density bipartite requests through 44 variables, then contraction on the two at 48. ALL validated 12/12 requests and 1,008/1,008 coordinates. FOCUSED validated 12/12 and 96/96. Small cases show timing variation, including a faster 40-variable than 36-variable low-density ALL call. We retain the measured order of results.

![Measured coverage and time for each ordinary primary](figures/coverage.png)

## 2. Which restriction appeared first?

The odd controls are outside the bipartite selector from the first rung because a triangle cannot be two-colored. That eligibility restriction was intentional. The new size-dependent restriction appeared between the tested 44- and 48-variable bipartite rungs. Both densities still had two admitted companions at 44. At 48, all four primary stream slots and all four repeat stream slots were UNAVAILABLE before any attempt. There was no measured streaming timeout, physical memory exhaustion or inaccurate publication.

The source calculates full stream scheduling work as 2m × 2^m for m vertices per side. Focusing discounts only recovery. At m = 24 the full and focused estimates were **805,306,368 and 649,052,924 units**. Even crediting all 20 seconds at 20 million units per second would allow only 400 million. Reserves reduce this further. The two-price selector requires a stream-first incumbent. With that route absent, the installed policy admitted identity contraction directly. Guard rejections are recorded separately from inference times.

| Variables | Cross edges, low / high | Candidate width, low / high / odd | Largest high-density bag | Low / high / odd forward rows |
|---:|---:|---:|---:|---:|
| 36 | 81 / 243 | 12 / 17 / 17 | 262,144 | 24,070 / 1,192,958 / 1,192,958 |
| 40 | 100 / 300 | 13 / 19 / 19 | 1,048,576 | 49,374 / 5,410,814 / 5,640,190 |
| 44 | 121 / 363 | 15 / 21 / 21 | 4,194,304 | 227,774 / 15,597,566 / 16,580,606 |
| 48 | 144 / 432 | 19 / 23 / 23 | 16,777,216 | 3,094,390 / 62,033,918 / 66,228,222 |

Widths describe the returned elimination orders. Automatic streaming rows use their candidate contraction orders here. The corresponding contraction companions executed those schedules. All 16 primary bipartite orders matched their contraction companions. The odd models have one additional edge. The original source entry count is 2n + 4E. Every table and every variable remains relevant to the normalization obligation. No optimal treewidth claim follows. On the 36- and 40-variable low-density primaries, the optional min-fill search hit its own deadline and the incumbent min-product order completed. All other primary contraction forecasts used weighted min-fill.

![Stream scheduling estimates, elimination work and measured memory](figures/admission.png)

**The tightest observed resource was computation time.** On 48-variable dense ALL the contraction kernel occupied 15.889 of 16.461 API seconds. On triangle ALL it occupied 16.149 of 16.655 seconds, leaving 3.345 seconds of API headroom. The latter spent 0.284 seconds in the startup, supervision and cleanup residual, 0.049 inspecting inputs, 0.002 planning and 0.003 publishing in the controller. Across fresh primaries the maximum sampled child tree was 364.6 MiB and the maximum including the observer was 423.25 MiB. Dense and triangle contraction forecasts at 48 were 839.9 and 859.9 MiB. The estimate, native logical bytes and sampled resident memory cover different objects. None encountered the cap. No range, interval-width, publication, independent-truth or infrastructure failure occurred.

**What focusing saved.** At 48 dense bipartite variables the worker visited the same 62,033,918 forward rows for both questions and executed 971,915,262 global additions and multiplications each time. Reverse rows fell to 34,603,006 from 62,033,918. Recovery fell to 878,714,871 operations from 2,963,046,387. The focused kernel took 7.627 seconds. For the matched triangle, the same 66,228,222 forward rows were required, while reverse rows fell to 39,321,598. The kernel fell to 8.616 seconds. The full forecast workspace stayed in force under each mask. See MECHANISM.md for the source derivation, and ATTEMPTS for measured counters and actual instruction fingerprints.

## 3. The cost of the wrong choice

There were 12 primary bipartite requests with two valid intended-route companions. **Contraction beat forced streaming on all 12 on both clocks.** Automatic selected it on the six low-density requests and selected streaming on the six high-density requests. The remaining four bipartite primaries had only contraction available. Thus 6/12 actual two-route selections matched the faster observed method. No fallback was needed anywhere.

Each gap below is ordinary automatic minus the fastest valid companion on that clock. Positive values mean time lost. The first row is the old FM40 sentinel, measured again here. All rows in this table selected streaming. Stars mark both strict thresholds exceeded on each clock, more than 25% and more than 50 ms. Each row is one paired observation.

| High-density request | Forecast S / C, API s | Observed A / C, API s | API gap | Owned gap |
|---|---:|---:|---:|---:|
| 32 focused, anchor | 0.308 / 0.386 | 0.548 / 0.473 | +0.076 s · 16.1% | +0.083 s · 13.2% |
| 36 ALL | 0.419 / 0.684 | 0.792 / 0.700 | +0.091 s · 13.0% | +0.080 s · 9.2% |
| 36 focused ★ | 0.395 / 0.573 | 0.722 / 0.556 | +0.166 s · 29.9% | +0.185 s · 26.2% |
| 40 ALL | 0.863 / 2.124 | 2.094 / 1.754 | +0.340 s · 19.4% | +0.352 s · 18.5% |
| 40 focused ★ | 0.749 / 1.567 | 1.903 / 1.073 | +0.830 s · 77.3% | +0.825 s · 67.7% |
| 44 ALL ★ | 2.748 / 5.576 | 6.916 / 4.285 | +2.632 s · 61.4% | +2.631 s · 59.1% |
| 44 focused ★ | 2.278 / 4.488 | 6.019 / 2.576 | +3.443 s · 133.7% | +3.466 s · 127.7% |

The old low-density sentinel selected contraction. Its paired gaps were +6.3 ms API and +13.3 ms owned. Through 44 variables the low-density primary API gaps ranged from −50.4 to +45.4 ms and owned gaps from −146.6 to +59.2 ms. No low-density comparison crossed both thresholds. Paired times come from this run only. Prior FM40 host times supply context.

![Signed paired losses by request and clock](figures/pricing.png)

### Why the ordering reversed at 44 variables

On the focused dense graph the selector put **1.962 seconds** on the stream kernel and **4.188 seconds** on the contraction kernel. The automatic stream kernel consumed **5.458 seconds**, the forced stream kernel 5.772 and the contraction kernel **2.083**. The reversal is already present inside the measured kernels.

The stream traversed 4,194,304 conditioned assignments. Its source upper estimate counted 1,132,463,250 global operations. Invariant leaves removed 232,861,245 multiplies, leaving 899,602,005 global and 117,440,512 recovery operations. Contraction used 15,597,566 forward and 9,175,038 reverse rows, with 236,388,350 global and 255,856,631 recovery operations. The fixed model prices stream arithmetic and contraction rows at separate rates. Rows carry different numbers of inputs and demanded children. Fewer stream operations than the quoted upper bound still took longer than forecast. Discounting that quote for omitted products alone would make the mistaken preference stronger. These counters localize the mismatch without identifying a universal coefficient or fitting a replacement.

### What the repeats established

All eight ordinary primaries in each series completed, so the fixed rule selected m = 24 FOCUSED in all three. Each received two more observations in the prescribed rotation. The eight stream unavailabilities stayed in the denominator of scheduled diagnostics. No stream latency entered a minimum at this size.

| Series | Ordinary API s, repetitions 1 / 2 / 3 | Ordinary owned s, repetitions 1 / 2 / 3 | Validated | Median paired gap, API / owned |
|---|---|---|---:|---:|
| 25% | 0.713 / 0.752 / 0.758 | 0.858 / 0.930 / 0.908 | 3/3 | −0.110 / −0.098 s |
| 75% | 8.124 / 8.687 / 7.990 | 8.278 / 8.895 / 8.153 | 3/3 | −0.096 / −0.100 s |
| Triangle | 9.117 / 8.965 / 8.377 | 9.275 / 9.146 / 8.530 | 3/3 | No companions |

At 48 both valid bipartite observations within a pair used contraction. Their differences include ordinary timing variation and diagnostic overhead. There was no alternate route to rescue a failure. Neither clock flagged any of the six selected bipartite pairs. The repetitions cannot resolve whether the 44-variable reversal is stable. The all-success selection and terminal hashes are in selection.json.

## 4. Independent validity and preservation

The independent parser accepts up to 48 variables. For each left assignment it multiplies its unaries and any extra left edge. Conditional on that assignment, right variables separate. The product of their two-state sums gives the remaining weight. The standalone GMP solver groups equal local right weights, divides each bin's accumulated mass exactly by the common two-state sum, and uses both state weights to recover the two original numerators. Z was positive and every numerator pair summed to Z. See TRUTH.md for the indexing, proof and complexity. No solver result entered an engine process.

All 12 references completed in 56.241 total owned seconds. The largest exact Z needed 918 bits. Every returned fresh-family interval contained exact truth, including diagnostics and repetitions. Across 62 completed fresh-family calls that is 2,448 publications. The 24 primaries had maximum absolute point error below 1.904 × 10⁻⁹ and maximum radius below 4.192 × 10⁻⁹. No resource-limited reference, partial publication, invalid mapping or numerical contradiction was observed.

Across all 82 evaluation API slots, 74 completed with answers, 8 were unavailable diagnostics, and 35,408 points were checked. Of these, 2,616 had exact reference values, all contained. On the 32,792 Promedas coordinates the maximum of the distances to the two independent endpoints was at most 0.003154683. Every output interval overlapped the reference enclosure. Whole-enclosure containment was established for 16,812. The remaining **15,980 are unknown under that stronger test**. This is the accepted historical qualification. The two older B32 independent-reference gaps remain separate and open.

| Ordinary anchor | Coordinates | Unchanged method and precision | Unchanged measured work |
|---|---:|---|---:|
| A032 focused | 8 | Rare, MPFR 284 bits | 612,474 endpoint operations |
| A128 ALL | 32,768 | Rare, MPFR 292 bits | 61,872,270 endpoint operations |
| B064 focused | 8 | Rare then three, MPFR 288 bits | 40,445,942 endpoint operations |
| C096 focused | 8 | Rare then three, MPFR 288 bits | 132,843,296 endpoint operations |
| 8×8 CUT ALL | 112 | Contraction, binary64 | 1,020 forward + 1,020 reverse rows |
| 8×8 CUT focused | 8 | Contraction, binary64 | 1,020 forward + 582 reverse rows |
| B16 25% focused | 8 | Contraction, binary64 | 2,774 forward + 1,870 reverse rows |
| B16 75% focused | 8 | Streaming, binary64 | 65,536 configurations |

PRESERVATION compares each ordinary call with the accepted FM40 ordinary record and retains the earlier FM39 comparisons for the first six. The exact query descriptor, coordinate set, answer rows, guarantees, method sequence, precision and selected work matched. A different route would have required validation and disclosure. None occurred.

## 5. Ownership and review

The accepted bundle required 12cbf767d791dc3210237a2911dac32733bf4606. Live main at startup already matched the authorized b18d74d7f3ceea9bf87557e87b4a7a9196b2cf17. All 1,209 accepted archive members matched the supplied manifest. The external installation took 3.415 seconds and reused the verified wheel and ten native-cache files, with zero engine compilation. The 195 packaged source files, strict native binaries, Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, psutil 7.2.2 and gmpy2 2.3.2 are bound in setup. The separate GMP 6.3.0 reference build and logs are included.

Freeze A at f1981abdfc67084dce9acdd8f1aa51ba2f1780f9 preceded numerical work. The seven checks covered malformed inputs and publications, byte identity, 48-variable parsing, asymmetric and triangle full enumerations, exact agreement with all 64 archived B16 coordinates, adoption and termination, an enforced deadline, an unhooked public process, both guarded routes, actual plan consumption and the odd selector boundary. All passed. Freeze B at dafd4094b96002c75180121795e41116b32780bd bound the checked harness without amendments. Only reporting and audit files followed.

The owner closed 101/101 jobs. All 404 ledger events reconcile. The eight unavailable diagnostics consumed slots. The unused eighth setup allowance was never launched. Nominal reservations for the launched jobs totaled 6,682 seconds. Measured owned time was 459.909 seconds and the conservative debit was 606/7,200. The last closure was within the four-hour elapsed limit. EFFORT.json records substantive elapsed time. The two deliberate setup kills were the only owner kills. No unrun evaluations, hidden numerical probes or retries. Post-run checks cover 928 job files, all terminal digests, the setup and external input manifests, consumed instruction records, phase partitions and price equations. Sampled RSS may double-count shared pages and miss brief peaks.

The complete evidence includes the four commit and tree identities, path audit, restore receipts, frozen input hashes, raw plans, references, results and exact coordinate rows. See DATA.md and REPRODUCE.md. This finite synthetic screen carries no population, generic dense scaling or optimality claim. The unchanged historical regression suite was outside the task.

**Stop.** The final prescribed slot, 101, R3-O24-P3-K8-FOCUSED-auto, closed normally after the complete four-rung screen and all 14 confirmation slots. No further search, production change, price fit, push, merge or successor work occurred.

**One recommendation for broader family coverage and harder dense cases.** Commission a separate, unchanged-engine confirmation at the last two-route rung. Precommit three fresh rotated A/S/C triplets for each of the two existing 44-variable high-density scopes, 18 calls total, using the bound exact reference and unchanged limits. Apply the same paired thresholds separately by clock. This tests whether the multi-second loss persists where a choice actually exists. Leave pricing unchanged pending that evidence. Acceptance and any next task belong to the Field Marshal.
