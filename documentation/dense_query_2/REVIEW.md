# DENSE-QUERY-2 | Field Marshal review

12 December 2026 Pacific. **Accept the sealed partial study as research. The two-key test is unresolved.** Approved scope is research and documentation only. Production and tests stay unchanged. Publication requires a remote receipt.

Changing only the target changed which dense region the prototype solved on all six observed models. A second result matters more for planning. On the same saved observations, **doing less work locally and some work remotely on both targets** could beat the procedure that skipped the remote region on X. The question for the paper is how accurately to resolve each region.

## Scope and evidence

- [Frozen design](DESIGN.md) and [criteria](SCORING.md). Each four-label singleton has maximum absolute error 1/200 and request-wide failure allowance 10⁻⁶. A decides whether to request the remote marginal. F always requests it after four local solves. Both use remote tolerance 1/16. G is the unmodified public engine. The rank-four construction deliberately presents unequal directions to equally sized questions on a pair of cliques joined by one edge.
- Of 48 scheduled calls, 36 yielded verified answers, one stopped before public dispatch and 11 never launched. Each arm verified 12 of 16 scheduled questions, 48 of 64 coordinates. Across arms that is 144 of 192 scheduled coordinates. Full-panel preservation remains unassessed. None of the missing comparisons count as wins, losses of the inference method or evidence of low work.
- For all six complete pairs, both A and the independently sampled F trajectories gave X at stage 0 (all remote weights allowed) and Y at stage 2 (remote marginal). F's earlier stages are reconstructed offline. No observed rescue by the intermediate incident-factor bound. The two data keys are the replication units. The signs, sites, streams and sizes are dependent within key. Only block 5 of primary blocks 5 and 7 completed. They cannot be replaced by the two signs of key 0.
- The observed 128-site primary pair saved **813,235,200 / 11,479,132,672 = 7.0845%** in field products against F. The whole difference comes from X. At 64 sites the saving was approximately 0.406% per pair. The [report](REPORT.md) separates all costs and the earlier study's distinct protocol.

## Validity review

The weights are part of the answer. Let $f_j$ be the four sorted bridge columns, $a$ the left endpoint marginal after absorbing column 0, $p_j$ each target response and $t_j$ the detached right endpoint probabilities in the same order. Then $r_j=E_a[f_j/f_0]=Z_j/Z_0$ exactly. The answer is $\sum_j t_jr_j p_j/\sum_j t_jr_j$. Positivity makes the denominator positive on the entire simplex. The same $a$ must be used for all ratios. The label map, axis reversal and relative normalizers survive the reconstruction. I checked the absolute determinant $3/32$ on each decomposed receipt.

For fixed response endpoints each coordinate is linear-fractional in one boundary vector at a time. Its value at a convex combination is a denominator-weighted average of vertex values. Optimizing each vector in turn therefore permits vertex pairs. Forgetting dependence between response intervals is conservative. The normalized minimax grid test respects all four coordinates, unlike a test of widths alone. See [proof](PROOF.md) and [field assumptions](FIELDS.md). The five potential calls have total field allowance $D/32+4D/48=11D/96$ with $D=10^{-6}$. The retained scheduled looks are already covered simultaneously. No independence between comparisons is assumed. For all 48 planned requests a conservative overall bound is $48D$ under the stated model, numerical, execution and randomness assumptions.

The lower bound for Y under completely unknown weights exceeded 0.00750 on every completed A and F left record. This is half a certified separation of possible column responses. It applies to that information set. In the separate tilt experiment a single changed unary multiplies group odds by 49. The three available size/key comparisons bound the actual Y shift below by more than 0.01088 and X above by less than 0.00382 in maximum norm, with a prospective union bound of $16D$ over the planned tilt comparisons. A common Y estimate cannot serve those two worlds at the requested tolerance. The changed unary is visible. Neither argument proves that every method must run a remote sampler.

## What a cheaper comparison changes

The table uses field products summed across the two questions of **block 5 only**. Counts are per local solve, with four solves for each question. Rows below the measured arms are retrospective recompositions of F's verified prefix statistics. All nonzero prefixes pay the full burn. No missing observation is imputed.

| Comparison | Local observations each | Remote X / Y | Products | Status |
| --- | ---: | ---: | ---: | --- |
| G public engine | — | — | 21,317,703,680 | Measured, different representation |
| F mandatory solve | 32,768 | 2,048 / 2,048 | 11,479,132,672 | Measured |
| A conditional solve | 32,768 | 0 / 2,048 | 10,665,897,472 | Measured |
| Common shorter remote prefix | 32,768 | 512 / 512 | 10,455,198,208 | Executor diagnostic confirmed |
| Stop on the first adequate original answer | 32,768 | 0 / 512 | 10,153,930,240 | Retrospective |
| Common shorter local and remote prefixes | 16,384 | 1,024 / 1,024 | 5,880,785,408 | New review diagnostic |
| Same order, stop on first adequate answer | 16,384 | 256 / 1,024 | 5,624,801,792 | New review diagnostic |

**The main saving available in these logs is common to both targets.** The 512-only comparison undercuts A by 210,699,264 products. Halving the local count and using 1,024 remotely undercuts measured A by 44.86%. Stopping X at the earlier remote look would remove a further 255,983,616 products, 4.35% of the latter common schedule. This incremental comparison is 1.97% over all 12 matched F questions (31,208,709,888 versus 31,835,496,192). It does not imply a 44.86% adaptive gain. At 64 sites even this shorter common decomposition uses more products than G on both observed keys.

**Why both targets now use the remote region.** At 16,384 per local response, each of six F X receipts failed both early gates. After the incident bound, X radii were 0.005167–0.005495 approximately. All six first passed at 256 remote observations. All six F Y receipts failed at 512 and passed at 1,024. The same Y ordering held on the six A trajectories. On block 5, X reached 0.004728 at 256, while Y moved from 0.006072 at 512 to 0.004908 at 1,024. With 8,192 everywhere locally, or 16,384 on the two-target call and 8,192 on the other three, none of the available gates passed. These are four inspected allocations, with no claim of optimality. Missing right trajectories for A X remain missing.

The calculation reconstructs boxes from saved reciprocal sums at the original burn, margin, padding, exponents and risk. It tests only the composed original question at each stored look. It does **not** turn a failed intermediate accuracy test into a 1/400 left or 1/16 right certificate. It has no alternative runtime, operational publication or fresh success credit. A field path with $n$ sites, $k$ targets, $U$ burn updates and $M$ observations costs $4nU+(36n^2+16kn)M$ core binary64 products. That count omits the cost of deciding, constructing, auditing and publishing an answer.

**End-to-end caution.** Measured block 5 cold totals were 8.837 s for A, 10.964 for F and 13.364 for G. Across 12 matched questions G was fastest in aggregate cold time at 42.863 s, then A at 44.885 and F at 49.081. Including separate offline audits gives 62.407, 73.087 and 84.989 s respectively. The full counter types matter. One A level-1 check on block 5 Y took about 0.264 s, and level-1 integer cross-products reached 12,115 bits. A and F used 54 and 60 field paths against G's 12. A 4.35% product difference may disappear after these costs. No cross-host timing claim is justified.

## Failure and integrity

The original host interruption predates validation. The later stop was mandatory. On slot 36 the supplied binary64 cutoff equals the monitor's forward sum. Subtracting the start from that rounded cutoff differs from 19.5 by exactly $2^{-43}$ seconds at the 1,024-second boundary. The wrapper rejected the valid contract before calling G. The verifier then looked up the absent public result and failed. No answer, field trajectory or complete cost audit exists for that slot. Preserve its paid time and the missing official count. The 11 later slots remain unlaunched. The original scorer's unmet conjunction is consistent with missing evidence.

I checked the clean import, commit ancestry and unchanged runtime, tests and pinned subtrees. The 343 freeze files, 46 input files and 1,118 archived prefix files matched the final evidence. All 728 sealed slot files matched. The durable freeze preceded the draw, and the input inventory preceded launch. The [offline replay](REPLAY.md) matched all 1,144 file digests, 12 control audits, 36 successful scheduled audits and the original slot 36 failure. The score tables, plot, recount and two post-seal descriptions regenerated byte for byte. Thirteen tamper cases were rejected. Independent checks reconstructed 126 field paths, 828 A/F reciprocal histories and 12 terminal G histories. Earlier G scalar records lack their full sums. Replay can check saved receipts and formulas but cannot recover unseen random bits or independently establish exact dense truth.

The cold limit was 19.5 s, outer watchdog 20 s, sampled process-tree cap 3 GiB. No recorded violation. Longest cold request 6.817 s, largest sampled request RSS 112,766,976 bytes, maximum request scan gap 32.99 ms. Unobserved transient peaks remain possible. The audit is separately timed. There were no new inference launches in this review.

## Reproduce the additional check

The executor delivery is commit `6cffcde5ac5cfb95e55c1dcffa5f10cea08e34a9` above freeze `3065099a87de2a868a5a8cd8b533e0be7d459efd` and prerequisite `f4243d81be3a22ab6c83eae88d6b4ffb4c9dba90`. The [executor manifest](https://chatgpt.com/library?file_id=libfile_fde3_f-5b3d77fc3e8c81919008b47de125a6c8_bbb2ea79caf88191a80b78b93d03e4c5&account_id=personal) and REPLAY.md refer to the two-commit executor bundle. The reviewed increment adds only this review and the [diagnostic](../../research/dense_query_2/review.py). Retain raw evidence separately. The [evidence archive](https://chatgpt.com/library?file_id=libfile_fde3_f-388e5fdf8ad88191b9d8e68c0c32c0b7_bbb2ea79caf88191a80b78b93d03e4c5&account_id=personal) has SHA-256 `c1680a0237a710103bdb9c4f882044002447f6cfc494913845e893431fa6d73b`.

From the reviewed tree after offline verification, use Python 3.12 with assertions enabled.

```bash
python3 -I -B research/dense_query_2/review.py /absolute/path/to/evidence > diagnostic.csv
sha256sum diagnostic.csv
```

Expected 408 data rows. SHA-256 on Linux is `ea97f211bc5fcd2a46e9a7657506778e3f2557f8580163fd945eb4bf748d6928`. For each allocation the 24 unknown-weight gates, 18 incident-bound gates and 60 observed remote looks are matched by slot. The original allocation reproduces all 102 radii exactly.

## Decision for the first paper

Keep the observed full-rank mechanism as supporting evidence. Keep the formal two-key result, stronger economic claim, coverage preservation and transfer open. Do not resume the old schedule. Correct the wrapper with a forward deadline identity or integer clock, handle pre-dispatch refusals explicitly without awarding credit, and test both rounding directions, genuine expiry and missing dispatched records.

For fresh evidence, retain the original primary comparison on fresh keys as a separately scored replication inside the next bounded study. Test joint local and remote resolution with a fixed common order allowed to stop at every valid original-query check. Compare any more elaborate target-sensitive ordering to that economical control as well as the public engine. Give all strategies the same safeguards and charge the extra decisions. If a common order with simple early stopping explains the effect, report that narrower contribution. No tuning on unseen keys, production integration or new campaign is approved here.
