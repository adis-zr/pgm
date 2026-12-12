# DENSE-SCALING-1 • Work to a checked original marginal

**Reviewed 12 December 2026.** The [Field Marshal decision](REVIEW.md) accepts the bounded result, corrects two unsampled audit rows and evaluates the next mechanism.

12 December 2026 · Executor finding for independent Field Marshal review

**One of four series is demonstrated on this panel.** Both keys at strength 75 certified all four labels of one site at 32, 64 and 128 sites. Each of the other three combinations certified through 64. At 128 the immediate limit was the time needed to reach a sufficiently accurate scheduled look. The broader dense-family milestone stays open.

| Strength and scope | 32 | 64 | 128 | Verified questions | PAC coordinates / requested |
|---|---:|---:|---:|---:|---:|
| 75 SINGLE | 2/2 | 2/2 | 2/2 | 6/6 | 24 / 24 |
| 75 ALL | 2/2 | 2/2 | 0/2 | 4/6 | 768 / 1,792 |
| 80 SINGLE | 2/2 | 2/2 | 0/2 | 4/6 | 16 / 24 |
| 80 ALL | 2/2 | 2/2 | 0/2 | 4/6 | 768 / 1,792 |
| Current public engine | 8/8 | 8/8 | 2/8 | 18/24 | 1,576 / 3,632 |
| Preceding public engine | 0/8 | 0/8 | 0/8 | 0/24 | 0 / 3,632 |

The current engine gained 18 questions and 1,576 original coordinates, lost none and had no common published coordinates on which a change of grade could be observed. All 18 automatic wins came from verified field publications. Neither arm published an exact, deterministic, partial, fallback or unverified answer. No matched successful between-engine speed ratio exists. Earlier exposed evidence, including the integration's 16 requests, earns no credit here. The historical 1jer failure and 50 weaker 1aie guarantees keep their original scores. No preservation campaign was run.

## Design and interpretation

The [preregistration](PROTOCOL.md) fixes two keys, two strengths, implied full queries or one original site and three sizes. The [schedule and score](../../research/dense_scaling_1/design.py) pair automatic cold calls on identical bytes, reversing the leading arm by index parity. SINGLE uses sites 28, 57 and 114 respectively. ALL passes `queries=None`. Accuracy is 1/200 per coordinate, simultaneously within one request, with prospective error budget 1/1,000,000. Both the owned and cold limits are 19.5 s. The kill threshold is 20 s, the memory limit 3 GiB, and the separate offline audit limit 180 s and 3 GiB per answer. A launch consumes its slot. All 48 slots were consumed once.

Current is `e9824cb98207698694afc7f18f6d258f325c35d7`, parent `2ab41dbffd545fa1c8710d39ac1a45a0a31f8e26`. The comparison uses the ordinary public engine at `65fb22985d6adbca9393b437beb84330742b20db`. Both before and after main checks returned the current pin. Worktrees, installed package files, numeric libraries and prepared native cache matched at close. Only the two DENSE-SCALING-1 directories changed on a local research branch. The [checkpoint](../certified_fields/checkpoint/ACCEPTANCE.md) and [integration](../certified_fields/INTEGRATION.md) govern interpretation.

The freeze commit was `bee28dc8e226cccbd1d9ac6dfff0429e48539960`. The freeze was sealed at 18:56:20 UTC, the one salt draw at 18:56:56 and the complete manifest at 18:57:00, all on December 12. Salt `b34935a20826827b51fc2f09e70567f5` binds keys `PGM-DENSE-SCALING-1/<salt>/A/` and `PGM-DENSE-SCALING-1/<salt>/B/`. All 12 model hashes were distinct and disjoint from the ten historical inputs. Neither the keys nor seed 1 replay OS randomness. Strengths share disorder at a size. Reusing a key across sizes does not make the graphs nested. These are dependent contrasts on two series, with one entropy path per call.

## Measured growth and typed work

Each cell below is **billions of sampling products / millions of 64-bit words / sampled peak tree MiB**, per current request. A dagger marks work spent before a sampling deadline. The third quantity covers all attempts. The first two count acknowledged field batches. `calls.csv` gives full counts, fetched bytes, both clocks and matched-arm peaks. `typed_work.csv` and `ledger.json` separate arithmetic, memory, time and uncertainty. Values in the table are rounded independently.

| Key, strength, scope | 32 | 64 | 128 | Product ratio 32→64 | 64→128 |
|---|---:|---:|---:|---:|---:|
| A 75 SINGLE | 1.231 / 8.440 / 70.2 | 4.955 / 17.126 / 79.3 | 21.135 / 36.955 / 109.9 | 4.024 | 4.266 |
| B 75 SINGLE | 1.232 / 8.445 / 70.3 | 4.958 / 17.141 / 79.2 | 21.279 / 37.236 / 110.0 | 4.025 | 4.292 |
| A 75 ALL | 1.751 / 8.440 / 70.4 | 7.069 / 17.126 / 79.5 | 35.547 / 44.033 / 111.0 † | 4.036 | — |
| B 75 ALL | 1.752 / 8.445 / 70.5 | 7.072 / 17.141 / 79.5 | 37.545 / 46.542 / 111.1 † | 4.037 | — |
| A 80 SINGLE | 1.240 / 8.511 / 70.0 | 7.491 / 25.920 / 79.2 | 39.416 / 69.482 / 110.1 † | 6.039 | — |
| B 80 SINGLE | 1.861 / 12.766 / 70.0 | 7.512 / 26.003 / 79.2 | 37.530 / 66.677 / 109.9 † | 4.038 | — |
| A 80 ALL | 2.633 / 12.705 / 70.3 | 10.662 / 25.920 / 79.6 | 30.751 / 41.302 / 111.0 † | 4.050 | — |
| B 80 ALL | 3.513 / 16.961 / 70.3 | 10.683 / 26.003 / 79.5 | 34.331 / 47.147 / 110.9 † | 3.041 | — |

The 75 SINGLE path used 32,768 observations in all six cases. The other series illustrate why a fixed power is misleading. Doubling from 32 to 64 at A80 SINGLE increased per-observation work 3.973× and M by 1.5×. B80 ALL had a 4× per-observation multiplier but M fell from 65,536 to 49,152. Input entries grew 4.032× between those sizes and bytes grew 4.028–4.037×. On the demonstrated series the second doubling increased entries 4.016× and bytes about 4.024×. Cold ratios for the demonstrated series were 2.60 then 3.29 on A and 2.29 then 3.67 on B. They incorporate the change in fit and all overheads. The three sizes cannot identify an asymptotic exponent.

### Conditional identities

[Common cost](COMMON_COST.md) follows the common controller, predecessor and failed alternatives. [Field cost](FIELD_COST.md) derives route and audit counters, finite caps, precision and live arrays. [Spot check](SPOT_CHECK.md) reconciles slots 00/01 and documents supplemental mask and moment counts. Each ledger entry has an evidence status. Missing counters remain unknown. No sum of unlike operations or conversion of logical products to seconds is used.

For n sites, q = 4, k target sites and e = n(n−1)/2 edges, V = 4n + 16e. Conditional on the admitted fixed-stride path with a positive lower margin m, set g = m/n, h = 8n, η = 8m/(1+8m). The frozen start bound B adds 2n to the sum of upward-rounded binary logs of each folded table maximum relative to its zero entry. Burn U = ceil((0.347B + 18)/g). For M completed snapshots in whole batches,

* Updates and consumed words equal U + 8nM. Every n divides 2,048. Normal 8,192-word refills fetch 65,536 times the ceiling of words divided by 8,192, in bytes. The ledger bounds extra reads where the underlying syscall is opaque.
* Every update takes 4n products. The 8n stride contributes 32n² per snapshot. The complete set of n conditional evaluations contributes another 4n² even for SINGLE. The 4k corrections take 16kn. Together the core is **4nU + (36n² + 16kn)M**. The non-product count, per-look charges, transport, setup and publication are separate.
* On this path the snapshot term is proportional to V per observation for either scope. The complete count also depends on the achieved M and the burn. Even with the 262,144 limit no successful count need exist. Across 24 field launches the observed burn equaled the planned burn and all observed batches were whole. The 18 successes used 118,031,617,792 products. The other six spent 215,120,254,976. The latter is a cost of the cap, with no observed cost to success.

### Construction and opening

The paired generator uses β = strength/(100√(n−1)). The contrast is the within-edge maximum absolute mixed log difference after centering, with ±36/2⁴⁰ tick allowance in the independent measurement. The ranges below cover both keys. Exact rational data and per-key minima, means and maxima are in `models.csv`.

| n | V | Model bytes | β at 75 / 80 | Mean edge contrast at 75 / 80 | Eligible edges / e |
|---|---:|---:|---:|---:|---:|
| 32 | 8,064 | 141,770–142,095 | .134704 / .143684 | .3247–.3287 / .3463–.3506 | 488–495 / 496 |
| 64 | 32,512 | 572,329–572,539 | .094491 / .100791 | .2299–.2312 / .2452–.2466 | 2,016 / 2,016 |
| 128 | 130,560 | 2,302,577–2,303,977 | .066552 / .070989 | .1627–.1628 / .1735–.1737 | 8,128 / 8,128 |

All 24 current openings matched [the planner](../../src/pgm/planning/fields.py). The forecast in seconds was 0.65 + V/100000 + e/2500 + (4n)³/40000000 + 256(36n² + 16kn)/500000000. Predicted SINGLE / ALL seconds were 1.001 / 1.009, 2.277 / 2.310 and 8.865 / 8.998. The 90% windows were 17.380–17.385, 17.255–17.309 and 16.863–16.974 s. The maximum combined forecast was 586,072,247 bytes. All passed both forecast checks. The single cubic term and 256-snapshot charge omit any gap-dependent burn. Actual successful core counts were 128.48–257.72 times the opening **product term**. That factor has no interpretation as a wall-time multiplier.

Mesh 8 has 165 vertices and 1,137 neighbor pairs. Each eligible edge is traversed both ways, with 16, 63 or 254 tiles per direction. The MPFR-100 interaction stage takes 7,936 / 32,256 / 130,048 logarithms. At dimensions 128 and 256 the fit made 24 eigensolves and 288 projection steps per call. At 512 it made one solve and no projection steps. Refinement requires dimension ≤320 and −0.07 < 1−top < 0.17. Individual initial top values are absent. Integer Gram products were 2,097,152 / 16,777,216 / 134,217,728. Across all eight calls at each size, summed row construction took 1.416 / 5.202 / 18.574 s, fit 0.313 / 1.277 / 0.430 s and check 0.014 / 0.096 / 0.843 s. Those internal times already sit inside response. Faster fitting at 128 coexists with lower margins. The branch change, strength and model changes were never independently varied.

## What the structure explains

**Rounded range.** The largest max/min ratio among all rounded factors was below 1.413. Every ceiling therefore contributed exactly zero or one bit according to whether the zero entry was maximal. Edge contributions ranged from 93.68% to 94.96% and all-factor contributions from 93.37% to 94.32%. B was 557 or 562 at 32, 2,075 or 2,080 at 64 and 7,973 or 8,008 at 128, invariant across strengths at each fixed size and key. The directed excess over summing log₂ ratios before rounding was approximately 412.02–423.35, 1,723.76–1,740.00 and 7,085.59–7,148.80 bits. The source brackets are recorded separately for each model.

A positive limiting fraction of contributing edges would make B quadratic on this sequence of cliques. Conditional on positive m and completed burn, 4nU then grows on the order of n⁴/m. This conditional observation is compatible with decreasing β. Burn contributed only 0.37–1.26%, 1.26–2.85% and 8.24–8.86% of completed core products. It reached 22.81% of a censored prefix. On the two near-miss ALL requests at strength 75 even the entire burn cost only about 1.74 and 1.89 billion products. Getting from the interruption to the next permitted look would cost about 8.07 and 6.22 billion more respectively. That comparison uses lane counts only.

**Frozen within-size comparison.** For the largest label support debit s, define c = 1/4 + s and P = (1+2c)ℓ/(2εη). Predict the first permitted look M* ≥ P or beyond-clock, then add burn to the core cost at M*. This ignores the second term of the [harmonic inversion](FIELD_COST.md#why-a-look-can-move). The 16 looks run from 256 through 262,144. The cost of moving between them is S times the increment in observations, S = 36n² + 16kn, plus the separately priced look and batch work. `looks.csv` has all 384 rows, including prospective looks beyond the observed prefix.

* All eight fully comparable pairs ranked strength 80 as costlier, with eight concordances, zero reversals and zero exact product ties. Size alone predicted eight ties. At 128 both SINGLE strength-80 prefixes already exceeded the corresponding 75 completions. Those two additional orderings are conditional lower bounds. Both ALL pairs have overlapping one-sided intervals and are inconclusive. Size alone ties the two additional orderable pairs too. Neither a completion nor eventual success is assumed for a censored path.
* At fixed n, key and scope, changing strength left ℓ unchanged. The η ratio multiplied continuous cost by 1.56–2.15 on the eight complete pairs. The support ratio added a factor of 1.040–1.047. At 128 the respective ranges were 2.26–2.77 and 1.050–1.051 using all reported margins. Within each model, ALL shares the margin but pays the largest support over more labels, a larger ℓ and more correction work. At 128 A75, P rose from 29,388 to 36,696 and S rose from 591,872 to 851,968. Strength, support and m moved together. The test adds information over size alone without isolating each effect or outperforming a strength-only ranking.
* M* equaled M in 14/18 verified requests. Slots 00 and 09 moved from a predicted 16,384 to 32,768, slot 15 from 49,152 to 65,536 and slot 20 from 32,768 to 49,152. No completed request stopped earlier than predicted. On A32 SINGLE both strengths actually stopped at 32,768. The stronger one cost only 0.74% more due to burn despite a twofold predicted look difference. None of the 24 projections exceeded the clock. There were no presampling failures in the current arm.
* At the **retained final counts**, the maximized reciprocal radius exceeded the continuous approximation by 0.000239–0.000658. This includes dispersion, arithmetic guards and reciprocal rounding together. Outward rounding added at most 7.04×10⁻¹³. Clipping and simplex tightening left the maximum unchanged. Normalized point placement added up to 0.0003744. These are differences of maxima, potentially at different labels. Earlier sums are missing, so this decomposition cannot attribute the exact cause of a missed earlier look.

### What bound first at 128

Each row uses the limiting site's edge charge C and quarter-diameter Q, with m = 1−C−Q. The site that maximizes their sum can change. The two scope columns give **completed snapshots / last evaluated look / reported radius**. Only A75 and B75 SINGLE actually certified. All other rows are right-censored at the sampling cutoff. The terminal engine state was a deadline after later attempts.

| Key | Site | C | Q | m | SINGLE | ALL |
|---|---:|---:|---:|---:|---:|---:|
| A75 | 124 | .168205 | .726975 | .104820 | 32,768 / 32,768 / .004833 | 39,680 / 32,768 / .005940 |
| B75 | 19 | .172655 | .730109 | .097236 | 32,768 / 32,768 / .004821 | 41,856 / 32,768 / .006205 |
| A80 | 40 | .190983 | .777436 | .031581 | 56,832 / 49,152 / .007546 | 29,312 / 16,384 / .027333 |
| B80 | 66 | .189270 | .787327 | .023403 | 50,176 / 49,152 / .009182 | 31,104 / 16,384 / .034952 |

The change in Q accounts for more of the reported loss in m than C at both keys. The fitted lower bound cannot identify the best certificate or the true spectral gap. All six refusals report positive margins and a completed burn. Their field time was 15.812–16.021 s. The [response reserve](../../src/pgm/backends/response.py#L35) left no recorded same-attempt legacy fallback. Block, quotient and sometimes structural attempts consumed the remainder. The later worker phases can be missing. Recorded phases and terminal states are separate in the ledgers. The evidence points to sampling time and look spacing as the first observed limit. Admission, memory, lack of a positive proposal and exhaustion of the statistical clock did not bind first.

The refusals omit the packed Gram witness, coefficients and reciprocal sums. After sealing all primaries, exactly two deterministic ALL constructions ran, both on the first affected key A. They matched every available binding, B, margin, cost/proof vector, support and coefficient digest including SINGLE slices. The A75 Gram payload also matched the successful SINGLE. Construction took 3.176 / 3.091 s and the extra audits 3.436 / 3.433 s, with respective peak tree RSS below 84 / 73 MiB for construction / audit. These were analytical calls with no samples or public credit. B75 ALL shares the verified same-model SINGLE proof summary. B80 has only the runtime report for both scopes. No reconstructed record authenticates an interrupted path.

## End-to-end accounting

| Arm, including every failed call | Owned s | Cold s | Child CPU s | Monitor CPU s | Audit wall s | Audit CPU s | Cold + audit s | Max tree MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Current | 184.748 | 186.585 | 185.612 | 9.581 | 31.186 | 31.013 | 217.771 | 111.1 |
| Preceding | 464.654 | 466.515 | 465.195 | 23.882 | 8.244 | 8.051 | 474.759 | 592.4 |

All 48 cold partitions reconcile within 10⁻⁸ s. Only cold and its separate audit are added. Owned time sits inside cold, and supervisor CPU runs concurrently. The timed schedule took 695.991 s, of which 653.100 s was cold and 39.431 s audit. The remaining 3.460 s includes launch bookkeeping, hashing and sealing. The 8 ms nominal monitor sleep does not bound actual sampling gaps. Sampled tree RSS can miss peaks or count shared pages repeatedly. Individual process high-water checks also passed. No primary watchdog kill, outer crash, residual process, invalid audit or memory failure occurred. Slots 28 and 43 in the preceding arm exceeded the cold limit at 19.536 and 19.503 s. Both already had zero rows. All other unsuccessful slots ended in a public deadline.

Across 128 attempt records the preceding arm had 23 spectral-width refusals and one spectral construction deadline. Its first attempt took 11.952 / 38.719 / 137.771 aggregate seconds across the eight calls at each size. The block route spent 140.146 / 112.676 / 11.541 s respectively. It reported 9,847,808 and 2,267,136 draws at the smaller sizes, with 16 deadline-partial attempts and no published coordinates. At 128 there is no retained draw count. Such missing work stays unknown. Across both engines the block route recorded 10 other deadlines and four backend exits. Quotient recorded 20 deadlines and 10 backend exits, structural 20 deadlines. A backend exit describes a supervised attempt, distinct from an outer call failure. There is no time-to-success estimate for the predecessor.

### Reproducibility and trust

The host reported AMD EPYC 9V74, Debian 13.7 x86-64 and CPython 3.12.16. Both installed arms used logical CPU 8, one numeric thread, NumPy 2.3.5, SciPy 1.17.0, OpenBLAS 0.3.30 and gmpy2 2.3.2 with GMP 6.3.0 and MPFR 4.2.2. Clang 19.1.7 used the frozen strict settings. The field binary SHA-256 is `be2e7436e1a7b9ba11993c6547defbe7c6e20112980af4a2833cc0593c75e655`. Wheel builds cost 0.809 / 1.278 s, installs 7.535 / 6.497 s and native preparation 4.094 / 0.565 s in preceding/current order. Prepared shared kernels were reused. The separate audit installation cost 5.908 s. Identity and ten historical byte regenerations took 2.286 and 2.853 s. Primary generation was 3.381 s wall and 3.348 s CPU. These preparation figures exclude unmetered downloads, checkout and environment creation. Only prepared immutable code was shared across cold requests.

All eight pre-draw cases passed. Four ordinary calls retained the easy structural route. Exact enumeration over 256 and 65,536 worlds checked every tiny marginal, with maximum public point errors below 2.5×10⁻¹². The two private cases reproduced all 262,250 and 524,597 native steps at 8,192 observations, six looks each, including loop tallies. The observer added 1.599 and 3.045 ms around 13.144 and 26.764 ms inside native batches. This measures wrapper residual on those traces only. Both scheduling/interruption tests passed. Eight altered receipts were rejected. No additional trial ran.

[Public audit](../../research/dense_scaling_1/publicaudit.py), [field audit](../../research/dense_scaling_1/fieldaudit.py) and [row geometry](../../research/dense_scaling_1/rowgap.py) check original bindings, budgets, producer, proof arithmetic and publication. The independent offline replay rechecked 48 primary answers, six public/private control receipts and two constructions. It also checked existing test and rejection records. The original audits and repeat verification are separately charged. See [reproduction](REPLAY.md) for import, exact commands and raw file layout.

The prospective split of D = 10⁻⁶ is D/2 block, D/4 quotient, zero structural, D/4 response. Specialization reserves d = D/8 each for fields and legacy. With E = 2.71828 exactly, the least positive exponents satisfying 1/(2Eᵃ) ≤ d/16 and 128k/Eᶫ ≤ 15d/16 were a = 18 and ℓ = 21 for SINGLE, 25 / 25 / 26 for ALL. The factor 128 covers four labels, two tails and 16 fixed looks per target. The claim concerns the unconditional probability of any incorrect published coordinate in a request under independent uniform bits and the identified strict arithmetic. Conditioning on completion, pooling the panel or claiming exact accuracy for these large models would require more evidence. Public paths and earlier sums are unavailable. Retained statistics permit checking final inversion and the reported look prefix, without authenticating entropy, earlier decisions or every transition.

## One prospective mechanism

**Tighten the certified lower bound after the existing fixed stride.** The [heat-bath argument](../../research/fm45/BOCHNER.md#2-reduce-the-gap-to-an-inequality-for-one-pair) writes uniform random scan as an average of orthogonal projections. On mean-zero functions its spectrum lies in [0,1−m/n]. Thus the gap after 8n steps is at least 1−(1−m/n)⁸ⁿ ≥ 1−exp(−8m) ≥ 8m/(1+8m). This exact-arithmetic inequality applies to the existing fixed cadence. Any implementation would need an independently checked downward bound, for example by bounding the exponential upward, fixing it before sampling and revalidating every use in inversion while retaining the original burn, looks, refusal coupling, risk and resource contract.

At 128 A75 and B75 ALL the illustrative lower bounds are .56767 and .54062 instead of .45610 and .43754. Scaling P by the ratio of the old and new bounds gives 29,483 and 31,245 instead of 36,696 and 38,607. That moves the nominal look from 49,152 to 32,768. Avoiding 16,384 snapshots at 851,968 products each would save **13,958,643,712** products per request relative to the projected later look. Both real trajectories reached 32,768. The old radii exceeded tolerance, the sums are missing, and the frozen proxy already understated four completed counts. A80 ALL would still project to about 78,799 observations before rounding against 29,312 spent. The arithmetic offers a falsifiable opportunity, with no demonstrated new completion.

**Stop condition.** In a future separately authorized paired test, require an independent proof and check, preservation of all 18 completions with the same guarantees and budgets, and at least one additional verified 128-site strength-75 ALL answer. Stop if any requirement fails. No change was implemented or tested. No shared ref was changed. Acceptance and publication remain with the Field Marshal and owner respectively.
