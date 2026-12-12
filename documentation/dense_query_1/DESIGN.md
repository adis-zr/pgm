# DENSE-QUERY-1 · Input and control protocol

We predict that X needs less remote information than Y. The claim of avoiding an entire solve requires agreement on both independent paths at 128 sites, positive tilt, on both disorder keys. Failure to certify a gate cannot show that another algorithm must compute a right marginal. The two keys are the replication units. Tilts, sites, model sizes, coordinates and trajectories reuse structure.

## Immutable inputs

[design.py](../../research/dense_query_1/design.py) constructs and checks the inventory. [SCHEDULE.json](SCHEDULE.json) records every slot before the random draw. Use zero-based model index in lexicographic order of total sites, disorder key and tilt with minus first. Even models query X then Y. Odd models query Y then X. For position j within model i, read entry (2i+j) mod 6 in GFA, FAG, AGF, GAF, AFG, FGA. All 16 three-arm blocks receive the same bytes within a block. An independent coordinator stores the salt and input hashes before inference. Only the unlabelled model, empty adjacent evidence, one query and execution contract go to the worker. Model roles, schedule and keys stay offline.

The root of each stream is `PGM-DENSE-QUERY-1/<salt>/<key>/` with one 128-bit OS salt written in 32 lower-case hexadecimal digits and key 0 or 1. Concatenate a suffix exactly, including the final slash. The integer seed is big-endian unsigned SHA-256 of the UTF-8 string. Use a fresh CPython `random.Random(seed)` per distinct stream. Here r is the number of sites in R as a decimal string, 32 or 96.

| Suffix | Use |
|---|---|
| `L/` | One unchanged call to [ladder](../../research/dense_scaling_1/models.py) with strength 50 and 32 sites per key |
| `R/<r>/` | One ladder call per key and right size, strength 50 and r sites |
| `map/<r>/sites/` | Shuffle the list from 0 through 31+r. Entry i gives the public ID of generator site i |
| `map/L-labels/` | Shuffle a new list 0,1,2,3 for every left site in increasing order. Entries give public labels |
| `map/<r>/R-labels/` | Same procedure for right labels |
| `map/<r>/axes/` | One getrandbits(1) per pair in original order. One reverses axes and transposes the tensor |
| `map/<r>/order/` | Shuffle the list of all factor indices. Output factors follow this list |

Each shuffle uses the standard CPython list shuffle. Ladder draws unaries first, then pairs in increasing lexicographic order, centers its integer noise, scales by 0.50/√(clique size − 1), exponentiates, then rounds to positive multiples of 2⁻²⁴. The unchanged generator determines all arithmetic and serialization details. We parse and require byte-for-byte round trips on all six original cliques. With generator IDs A, X, Y, B = 0, 1, 2, 32, take L in order, then R in order with offset 32, then the bridge. Replace AX and AY in place. For u = (+,+,−,−), w = (+,−,+,−) and c = 3/16, the new entries are 1+c w(a)u(x), 1+c u(a)u(y), and 1+c u(a)u(b). Multiply the original B unary by 1+σ(3/4)u(b). All edits use exact rationals. Tables are UAI last-axis-fastest. Every tilt and target at fixed size and key uses the same mapping.

Pull each anonymous tensor back by its public IDs and label indices. Check its complete entries, order, orientation, support, clique counts, sign patterns and role identity. Undo the right tilt by multiplying each entry by either 4 or 4/7. Verify the recovered right hash against the original ladder output. Check that only the public B unary differs across tilts, that left hashes and left label permutations match across sizes within each key, and that the inventory contains eight distinct models, four underlying right cliques, two underlying left cliques and 16 different model/query pairs. Site numbering can differ between sizes. The files named `<i>-map.json` store every permutation, and `invariants.json` stores the canonical identities.

Source diagnostics inspect every table, both absorbed A unaries and all mixed odds ratios. For each row pair divide its maximum cell ratio by its minimum. Taking the largest such fraction over all pairs gives x ≥ 1. For z = (x−1)/(x+1), the log is bounded above by 2 times the sum of zʲ/j for odd j from 1 through 31 plus 2z³³/[33(1−z²)]. This follows by the geometric majorant for the remaining terms. On the 2⁴⁰ grid, exact double centering preserves mixed differences. The admitted individual log error below two ticks and centering floors below one tick per cell contribute less than 12 ticks to a four-term mixed difference. We reserve 16 ticks, then add the pinned 36 and round up on the 2,048 grid. The resulting bound and actual factor ratios are diagnostics only. The producer and auditor check numerical guards on executed requests. No diagnostic can select or replace a draw.

## Exact tiny controls

There are six six-site models and twelve validation slots. Each side is a triangle. A, X, Y and B are 0, 1, 2 and 3 before anonymization. Use the same mapping recipe with root `PGM-DENSE-QUERY-1/validation/<kind>/`, r = 3 and the correct total of six sites. Set public label maps for A and B to [2,3,0,1] and [3,1,2,0] and force the bridge axes to B,A. A transpose now changes the table. The disordered examples use complete ladder calls on three sites, strength 20, keys `PGM-DENSE-QUERY-1/validation/disorder/L/` and `PGM-DENSE-QUERY-1/validation/disorder/R/`. All other unmodified factors are ones.

| Model | Kind | Tilt | Ordered requests |
|---|---|---|---|
| 0 | uniform | − | F on X, F on Y |
| 1 | uniform | + | A on X, A on Y |
| 2 | disorder | − | F on X, F on Y |
| 3 | disorder | + | A on X, G on Y |
| 4 | ratio | + | F on X, F on Y |
| 5 | broken | + | A on X must reject the reduction |
| 2 reused | disorder | − | A on X with an interrupted budget |

The oracle directly enumerates all 4⁶ assignments per model, accumulating integer weights with one common denominator per original rational factor. It visits every source factor in public coordinates. A separate enumeration sums each cut clique and checks the full normalizer, the ratio via an A expectation and all eight requested marginal entries against the original law on each admissible model. Model 5 adds 1/16 to bridge cell (0,0), creating three distinct columns. Its full marginals are still enumerated.

For models 0 and 1 summing out X and Y leaves constant factors. Averaging the bridge over tilted B leaves A proportional to 1+σ(3/4)c u(a). Thus E[w(A)]=0 by orthogonality, and E[u(A)]=σ(3/4)c. The normalized conditional distributions of X and Y have the corresponding signed term multiplied by c/4. Each X probability is 1/4 and each Y probability is 1/4+σ(3/16)c²u(y). Its shift has magnitude 27/2048, exceeding twice the target error. No single estimate can cover both Y truths within 1/200.

Model 4 multiplies both negative-sign bridge columns by eight. This preserves positivity and the mixed contrast. The cut probability of this class is 1/8. The true mixture weight is 8/15 because its local partition sum is eight times larger. Each Y coordinate differs by 9/512 across local laws. Using 1/8 instead of 8/15 incurs error 147/20480 on every Y label, exceeding 1/200 even with exact subanswers. This checks the normalizer correction independently of sampling.
