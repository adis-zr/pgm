# FM42 | Automatic streaming cost more on both queries

9 December 2026 · Exposed confirmation on B22-P3-K8 · Executor delivery for Field Marshal review

**ALL confirmed the pricing reversal on both clocks.** All three ordinary calls priced streaming below contraction, chose streaming and lost to contraction by more than 25% and 50 ms. The median paired loss was 1.682 s inside the API and 1.695 s through ownership and checking.

**FOCUSED missed the pricing rule despite larger timing losses.** All three automatic calls streamed. In repetition 2 the optional comparison exceeded its 5 ms window and the controller retained the existing stream plan. There were no ordinary quotes for that call. The request completed correctly in 4.980 s API against 2.201 s for contraction. Its timing pair is valid. Only two repetitions establish that a lower streaming quote caused the choice.

| Query | Clock | Strict passes | Median A − C | Median A/C − 1 | Clock verdict |
|---|---|---:|---:|---:|---|
| ALL | API | 3/3 | 1.682 s | 44.7% | REPLICATED_CONSEQUENTIAL |
| ALL | Owned | 3/3 | 1.695 s | 38.5% | REPLICATED_CONSEQUENTIAL |
| FOCUSED | API | 2/3 | 2.739 s | 122.0% | NOT_REPLICATED |
| FOCUSED | Owned | 2/3 | 2.804 s | 97.8% | NOT_REPLICATED |

ALL is **CONFIRMED_ON_BOTH_CLOCKS**. FOCUSED is **NOT_REPLICATED**. Both scopes have three comparable triplets. Contraction was the fastest eligible companion for every timing comparison. No completion rescue, missing triplet, clock-specific finding or validation defect occurred.

## All six contemporary comparisons

A is ordinary automatic. S forces only the ranking of admitted streaming. C forces only the ranking of admitted identity contraction under the support dispatch. All three use the same installed public entry point. Times are seconds. Quotes are the ordinary controller's predicted total API seconds. Each row uses the stated repetition. Both relative comparisons use C as denominator.

| Query | Rep | Order | Quote S / C | API A / S / C | API loss | Owned A / S / C | Owned loss |
|---|---:|---|---|---|---|---|---|
| ALL | 1 | CSA | 2.751 / 5.579 | 5.452 / 5.221 / 3.654 | 1.798 · 49.2% | 6.119 / 5.870 / 4.357 | 1.762 · 40.4% |
| ALL | 2 | SAC | 2.744 / 5.572 | 5.396 / 5.464 / 3.958 | 1.438 · 36.3% | 6.083 / 6.139 / 4.603 | 1.479 · 32.1% |
| ALL | 3 | ACS | 2.745 / 5.572 | 5.449 / 5.252 / 3.767 | 1.682 · 44.7% | 6.099 / 5.950 / 4.404 | 1.695 · 38.5% |
| FOCUSED | 1 | CSA | 2.271 / 4.481 | 4.794 / 4.819 / 2.160 | 2.634 · 122.0% | 5.376 / 5.413 / 2.774 | 2.602 · 93.8% |
| FOCUSED | 2 | SAC | Neither issued | 4.980 / 4.696 / 2.201 | 2.778 · 126.2% | 5.632 / 5.311 / 2.828 | 2.804 · 99.1% |
| FOCUSED | 3 | ACS | 2.324 / 4.535 | 5.012 / 4.822 / 2.272 | 2.739 · 120.5% | 5.691 / 5.568 / 2.877 | 2.814 · 97.8% |

The timing inequalities pass on both clocks for each row, including FOCUSED repetition 2. Medians use the three unrounded paired differences and ratios separately. The accompanying chart shows every arm. Its two FOCUSED panels show 2 of 3 because the ordinary pricing condition failed in the middle row.

### What happened in slot 8

The method-choice record reads RETAINED with reason “TimeoutError optional cost deadline”. Elapsed construction was 10.160 ms against a 5.000 ms limit. In src/pgm/policies/automatic.py the optional clock starts before the lazy import. In src/pgm/planning/pairwise.py the first deadline check precedes assignment of estimated_bytes. That field is absent, consistent with expiry at the first check. The receipts cannot separate import time from scheduling delay. The selector returned the pre-existing route list. Its first instruction had 149,039,903 projected stream scheduling units and a work-only estimate of 7.452 s. That estimate excludes overhead. It cannot serve as an ordinary complete-cost quote. Neither forced process supplies the missing comparison.

The retained plan contained projected streaming, block and quotient in order. The worker consumed streaming directly. Contraction was independently admitted and completed in C. Whether the ordinary two-route test would have admitted and priced both in slot 8 remains unobserved. This was an internal optional deadline, with no timeout of the public request or its owner.

## Where the time went

Median paired differences below use seconds. A − S compares two executions of the same method, so it includes process and timing variation. It cannot isolate hook overhead. S − C compares the two guarded methods. Planning includes optional comparison work. The kernel sits inside API time, which sits inside owned time.

| Query | Pair | Planning | Kernel | API | Owned |
|---|---|---:|---:|---:|---:|
| ALL | A − S | +0.00023 | +0.192 | +0.196 | +0.150 |
| ALL | S − C | −0.00046 | +1.486 | +1.506 | +1.536 |
| FOCUSED | A − S | +0.00127 | +0.081 | +0.189 | +0.123 |
| FOCUSED | S − C | +0.00075 | +2.555 | +2.550 | +2.639 |

For ALL the quoted stream and contraction kernels were 2.430 and 5.274 s. The forced kernels had medians of 4.847 and 3.361 s. For priced FOCUSED calls the respective forecasts were 1.962 and 4.188 s, while forced kernel medians across the three repetitions were 4.398 and 1.821 s. The ordering already reversed inside the kernels. Fixed overhead, source parsing, preparation, enclosure, transport, global and recovery prices reconcile to the frozen calibration on all 17 priced calls. No rates were fitted.

| Measured work per execution | ALL | FOCUSED |
|---|---:|---:|
| Stream assignments | 4,194,304 | 4,194,304 |
| Stream global adds and multiplies | 899,602,005 | 899,602,005 |
| Stream recovery adds and multiplies | 415,236,096 | 117,440,512 |
| Contraction forward rows | 15,597,566 | 15,597,566 |
| Contraction reverse rows, context only | 0 | 4,192,254 |
| Contraction reverse rows, numerator | 15,597,566 | 4,982,784 |
| Contraction global adds and multiplies | 236,388,350 | 236,388,350 |
| Contraction recovery adds and multiplies | 743,309,299 | 255,856,631 |

Focusing preserves global normalization across all 407 factors and reduces recovery. Streaming quotes use a legacy upper estimate of 1,132,463,250 global operations. Skipped invariant updates save 232,861,245 multiplies. The measured streaming kernel still exceeds the forecast. Contraction prices use bag rows, whose arithmetic depends on bucket inputs and demanded children. Rows and operations are distinct units. Global and recovery counts are known separately. The worker returns an aggregate kernel clock, so no separate global and recovery durations are inferred.

## Validity and effort

- All 18 calls completed on their first route within 20 s API and 22 s owned under 3,072 MiB, deterministic ε = 1/200, δ = 0 and seed 4001. No fallback, unavailable, late, unvalidated, refused or unrun rows. All six C workers used the intended native identity. All 18 plan fingerprints, consumed instructions, workers, publication sources, work counters and phase partitions reconcile.
- Exact rational verification against the bound 787-bit positive partition mass and 44 numerator pairs passed for all 864 deterministic publications, including 288 ordinary observations. Each numerator pair sums to Z. The largest point error was below 2.407 × 10⁻¹⁰ and largest radius below 9.898 × 10⁻¹⁰. Every interval contained truth. An independent offline calculation from raw receipts agrees. Repeated observations cover 88 distinct scalar coordinates on one exposed 44-variable model with 363 cross edges.
- The two sleep-only checks took 1.325205 s. The 18 evaluation jobs took 91.094473 s owned, including 79.369090 s API. Total owned was 92.419678 s. All 20 jobs closed with 80 ledger events, 240 job files and 122 of 432 seconds debited. Longest API and owned calls were 5.464221 and 6.139164 s. The only owner kills were the two planned checks. Peak sampled RSS including the observer was 181.94 MiB. Sampling every 6 ms plus scan cost and every 25 ms during checking can miss brief peaks or double-count shared pages.
- Offline installation took 2.865005 s. The host reports AMD EPYC 9V74, Linux 6.18.64 x86-64 and glibc 2.41. The archived platform, interpreter bytes, Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, psutil 7.2.2, gmpy2 2.3.2, 195 package files, dependency map and ten native-cache files match. The earlier CPU and physical host identity were unavailable. The isolated site differs only in path-dependent direct_url.json and RECORD. Cache and installation paths moved. The child environment was minimized with the same single-thread settings. Rehashing all 2,080 site files before and after each successful call adds observer time to owned measurements. Compare within triplets only.
- There were no protocol amendments or extra jobs. Adding one terminal LF to the paste recovered the issued contract digest. The full FM41 manifest and 1,310 archive members verified. Freeze A was 2ca19b872df4ddefb2f00378c4f5d7e14362ba2b and Freeze B was f27cdd6b6e6a1f6d3b5148c9b2ab0c267618f411. The recorded final CLOSE was 450.098 s after the conservative start. EFFORT.json separately records the reporting cutoff and budget.

## Recommendation

Commission one bounded pricing intervention with prospectively frozen, fresh held-out qualification. Score priced comparisons separately from retained plans when optional construction expires. Keep the existing admission, guarantees and end-to-end accounting. ALL provides the replicated pricing evidence. FOCUSED shows another way the controller can choose the slower method.

FM41 denominators and acceptance remain unchanged. Historical Promedas whole-reference containment remains unknown for 15,980 coordinates and the older two B32 obligations remain open. No anchors or full suite were rerun. Production and tests match the published base. The result makes no population or generic dense-graph claim. No price repair, push, merge or successor run occurred.
