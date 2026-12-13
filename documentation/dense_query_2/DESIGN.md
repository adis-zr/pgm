# DENSE-QUERY-2 input and validation protocol

The prediction is X at level 0 and Y at level 2. An X stop at level 1 still qualifies for the solve contrast. The primary comparisons are models 5 and 7, positive tilt at 128 sites, and each key must pass on its own. Within each key, the tilt, target and size variants share parts of the model. Different trajectories, labels and signs do not create independent model replicates.

## Prospective assignment

[design.py](../../research/dense_query_2/design.py) implements the inventory. [SCHEDULE.json](SCHEDULE.json) commits 48 slots in block order by total size 64 then 128, key 0 then 1, negative then positive tilt. Even blocks ask X then Y. Odd blocks ask Y then X. For question position j in model i (both zero-based), select entry (2i+j) mod 6 of GFA, FAG, AGF, GAF, AFG, FGA. All three arms get byte-identical original inputs within a question. A process receives only neutral file names, the original anonymous model, empty evidence, one singleton request and execution contract. Role and label mappings, model and schedule indices, the second query, the stream keys and the salt stay offline.

After validation and durable freeze, draw one 128-bit salt and record its 32 lower-case hexadecimal digits. The stream root is `PGM-DENSE-QUERY-2/<salt>/<key>/`. Append exactly one suffix below. The seed is unsigned big-endian SHA-256 of this UTF-8 string passed to a fresh CPython `random.Random`. Use decimal r equal to 32 or 96, the number of sites on the right.

| Suffix | Action |
|---|---|
| `L/` | [ladder](../../research/dense_scaling_1/models.py) with strength 50 and n = 32, once per key |
| `R/<r>/` | Same unchanged ladder, strength 50 and n = r, once per key and r |
| `map/<r>/sites/` | Shuffle 0 through 31+r. Entry i is the public site of generator site i |
| `map/L-labels/` | Shuffle a new [0,1,2,3] for each left site in increasing order. Entry a is the public label of generator label a |
| `map/<r>/R-labels/` | Same for the right labels |
| `map/<r>/axes/` | One getrandbits(1) per pair in pre-shuffle order. A one reverses the axes and transposes the table |
| `map/<r>/order/` | Shuffle all factor indices, then emit in this order |

The ladder generates all unaries before lexicographically ordered pairs. It centers its integer noise, uses β = 0.50/√(n−1) on each clique, exponentiates and rounds on the 2⁻²⁴ grid. Its arithmetic is authoritative. Parse all six original cliques and require byte-exact round trips. The factor order before anonymization is L, then R with offset 32, then K. In generator labels A, X, Y, B are sites 0, 1, 2, 32. Replace AX and AY in place after generating every original table. For u=(+,+,−,−), w=(+,−,+,−), z=u·w entrywise and c=3/16, use

- AX(a,x) = 1+c w(a)u(x) and AY(a,y) = 1+c u(a)u(y).
- K(a,b) = 1+c u(a)u(b)+w(a)w(b)/32+z(a)z(b)/16.
- Multiply B's existing unary by 1+σ(3/4)u(b), for σ in {−1,+1}.

No edits introduce additional rounding. UAI tables vary the final axis fastest. The offline inverse checks every tensor entry by public ID and label, scopes, signs, axis directions, ordering, positivity, original queries and factors. It checks tilts by exact cancellation and comparison to the original ladder bytes, the single changed public unary, shared left hashes and labels within each key across sizes, eight model identities and sixteen distinct model/query pairs. Maps are stored as `<i>-map.json` and canonical hashes as `invariants.json`. Inference reconstructs the cut and label order independently from the anonymous bytes.

## Rank and source guards

Pulling back the bridge yields K(a,b) = (41,35,25,27)[a XOR b]/32. The four orthogonal Walsh vectors 1, u, z, w have squared norm 4. Multiplication by K gives positive eigenvalues 4, 3/4, 1/4 and 1/8, respectively, also its singular values. Thus the absolute determinant is 3/32 even after independent relabeling and axis reversal. Every entry lies between 25/32 and 41/32. The cross-ratio (41/25)² is attained on the principal indices 0 and 2, certifying the maximal mixed log contrast 2 log(41/25).

For each row pair, divide the largest cell ratio by the smallest. Let x ≥ 1 be the maximum odds over all pairs. For v=(x−1)/(x+1), bound log x by twice the odd series through degree 31 plus 2v³³/[33(1−v²)], the geometric tail majorant. On the 2⁴⁰ grid, double centering preserves mixed differences before flooring. Per-cell log error below two ticks plus flooring below one tick gives less than twelve ticks across four cells. Conservatively allow 16 ticks, add the [pinned padding](../../src/pgm/algorithms/fields/spectral.py) of 36 and round upward on the 2,048 grid. K alone charges at most 2,027 units, below 2,048. Actual [factor range](../../src/pgm/algorithms/fields/native.py) bounds include each absorbed A unary. These preflight statistics are descriptive only. A numerical, spectral or resource refusal remains in its assigned slot.

## Tiny controls

Eight six-site models, 12 cold calls and 13 tamper tests per validation pass. Both sides are triangles. Use the mapping procedure above with root `PGM-DENSE-QUERY-2/validation/<kind>/` and r = 3. Override A and B labels with [2,3,0,1] and [3,1,2,0] and force the bridge to appear in B,A order, making transposition consequential. Ratio uses the uniform map and dropped uses the direction map. Disordered controls use strength 20 at n = 3 with suffixes L/ and R/ under the disorder root. Other untouched factors are one.

| Model | Kind | Tilt | Ordered calls and required outcome |
|---|---|---|---|
| 0 | uniform | − | F X and F Y must publish after R |
| 1 | uniform | + | A X and A Y must publish. X must stop before R |
| 2 | disorder | − | F X and F Y, checked publication or safe field/final-width refusal |
| 3 | disorder | + | A X with the same rule, then ordinary public G Y must return a four-label answer checked against enumeration |
| 4 | ratio | + | F X and F Y, checked publication or safe field/final-width refusal |
| 5 | broken | + | A X must refuse a rank-three bridge with four distinct columns |
| 2 reused | disorder | − | A X must return a deadline refusal after budget interruption |
| 6 | direction | special | Exact arithmetic only |
| 7 | dropped | special | Exact arithmetic only |

Every original interval and point on a tiny publication must agree with the exact law at the declared tolerance. An exact public-engine output with nonnormalized points is recorded and excluded from credit. No contract is loosened to turn a failure into a success. An independent enumeration in public coordinates sums all 4⁶ rational world weights via a common denominator per table, also accumulating (Q,B) pairs. Separate clique sums verify each Z, the ratio via an expectation under the first law, all four conditional responses per query against the joint sums, the full normalizer, the corrected B weights and reconstructed marginals. This equality holds even on rank-deficient controls where the implementation refuses.

For the uniform laws, summing over X and Y leaves A uniform before absorption. Conditional on B=b, orthogonality gives E[w(A)] = w(b)/32 and E[u(A)] = c u(b). Hence

- p_b(X=x) = 1/4 + (3/2048) w(b)u(x).
- p_b(Y=y) = 1/4 + (9/1024) u(b)u(y).

Averaging over tilted B gives uniform X and a change of magnitude 27/2048 at each Y label across tilts. Multiplying both negative-u columns by eight in model 4 preserves these conditional responses at a fixed b. Their joint cut mass 1/8 becomes full mass 8/15. The Y group responses differ by 9/512 at every label, giving the omission error (8/15−1/8)·9/512 = 147/20480 > 1/200.

Model 6 has X unary (13,1,7,7), AX = 1+(15/64)z(a)u(x), and B unary 1+(7/8)z(b). The X unary sums to 28 and its dot product with u vanishes. Summing out B leaves A weighted by 1+(7/128)z(a). Thus P(X=0) = (13/28)(1+105/8192). Removing the z term of K in model 7 gives 13/28 instead, an error 195/32768 > 1/200. This establishes necessity of a direction on this separate control only.

[controls.py](../../research/dense_query_2/controls.py) checks gate arithmetic apart from the cold calls. Exact local and remote masses, or sound enlarged remote boxes, give stops at each of 0, 1 and 2. A synthetic positive mixture tests a wide final refusal despite a remote box within tolerance. An impossible simplex must alarm. The independent verifier recomputes all arithmetic. Thirteen mutations start from the compulsory F Y receipt on model 0. They separately change source identity, bridge orientation, column mapping, a normalizer coefficient, the subcall inventory, risk, the Gram witness, early reciprocal data, the first passing look, the original site, point normalization, updates and the coefficient digest. Each requires its specified rejection reason. Keep the unmodified original, all altered inputs and rejection log for replay.
