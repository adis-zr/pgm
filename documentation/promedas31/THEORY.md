# Complementary representations with a bounded complete path

The model and original-coordinate question are exactly those of Round30.
Let q_j(D)=lambda_j product_i theta_ji**D_i be finding j's failure probability.
All independent root assignments are integrated by

    Z = sum_{A subset findings} (-1)^|A| Q(A)
    Q(A) = product_{j in A} lambda_j * product_i (p0_i + p1_i product_{j in A} theta_ji).

This is the existing signed-evidence/Quickscore identity, not a new inference
principle. Original source: David Heckerman, A Tractable Algorithm for Diagnosing
Multiple Diseases, https://www.microsoft.com/en-us/research/publication/tractable-algorithm-diagnosing-multiple-diseases/ .

The disease-state-one numerator replaces the corresponding root factor by
p1_i product theta_ji. For an internal accumulator g in finding chain j, let
a_g(D) be its prefix failure probability. Since a terminal-zero event implies
prefix zero in the recognized chain,

    P(g=0,E) = sum_{A subset findings except j} (-1)^|A|
                   ( E[a_g(D) product_{l in A} q_l(D)] - Q(A union {j}) ).

All requested gates in a chain share its prefix walk. Repeated roots update
their own prefix product; they are not replaced by independent copies. Observed
and deterministic roots are conditioned before expansion, with the original
observed-root evidence probability kept as an explicit multiplier.

## Directed numerical execution

Positive and negative terms accumulate in separate outward MPFR intervals.
Subtraction occurs only after the appropriate sums; proved nonnegative masses
may be intersected with [0,infinity). A strictly positive lower denominator is
mandatory. Each requested ratio is rounded outward, clipped to [0,1], compacted
to a dyadic publication grid and checked against the original epsilon.

Precision is the same source-size rule as Round30. If cancellation cannot be
resolved at that precision, execution refuses certification instead of calling
the mass zero, changing the tolerance, or silently increasing precision. Range
errors are typed refusals. Normalizer diagnostics use a mantissa/exponent pair
to avoid expanding a tiny MPFR value into an enormous decimal denominator.
All published rows are deterministic; no confidence allocation is spent.

## Streaming and complete prices

Use the canonical finding order of the checked family. A depth-first subset
walk retains only its ancestor vectors, O(M R) storage, instead of a vector per
subset. The query plan fixes root targets and shared prefix endpoints. At each
leaf the executor forms the root factors and their product, recovers only the
requested roots, and updates only planned prefixes/corrections.

Write K=2^M, R=random roots, T=requested random roots, H=requested chains,
L=total requested prefix length, G=requested gates, q=requested coordinates and
S=source entries plus scope references. The declared signed endpoint price is

    64 + 40 S + (K-1)(2R+2) + K(6R+4+6T)
       + (K/2)(2H+10L+6G) + 4G+2H+2T+6q.

For M=0, H=L=G=0, so the half-subset term vanishes. Prefix coefficients are
converted once during setup, not on every walk. The constants account for
both directed endpoints of each add/subtract/multiply/divide, conversion and
publication rounding. A live counter rejects an attempt to exceed the signed
price as an implementation invariant failure. Interrupted operations retain
their actual spend. The price is an upper bound, not a fitted prediction of
latency or a promise to select the smallest actual work.

The unchanged rare-cause executor receives the same question plan. Its tighter
complete price, derived from the Round30 loop counts, is

    64 + 40R + 6M + 16Kr + 22RE + 28J + 24ME
       + 6L + 6RL + 4G + 7q + 4O + 4Lc,

where Kr=1+R+R(R-1)/2, J=M(M+1)/2, E is the distinct random-root/finding
incidence count, O is observed roots and Lc is all source chain steps. All 80
frozen Round30 arithmetic records satisfy this tighter bound. The old executor
and its independent certificate remain unchanged.

The rare-route bound follows by partitioning its loops, not by fitting those
records. Each retained state has at most two active roots. A root occurs in
exactly R retained nonempty states, so both likelihood and recovery incidence
visits are at most R E. Each incidence participates in at most M singleton/pair
tail transforms, and each prefix step touches at most R retained states.

| Work | Endpoint allowance |
|---|---:|
| Prior setup and positive prior-tail recurrence | 40 R |
| Finding baselines, observed-root mass, source coefficient conversion | 6 M + 4 O + 4 Lc |
| Retained states, root recovery and zero-likelihood bookkeeping | 16 Kr |
| Likelihood updates and query-chain recovery incidence visits | 22 R E |
| Tail transform overhead and incidence visits | 28 J + 24 M E |
| Prefix setup/updates and gate recovery | 6 L + 6 R L + 4 G |
| Publication and fixed overhead | 7 q + 64 |

For the finding route, the binary subset traversal has K leaves and K-1
changed branches. Each changed branch costs 2 R+2 endpoints. Each leaf costs
6 R+4 plus 6 per requested random root. For each requested chain, exactly K/2
leaves contain its finding (one two-endpoint correction); the other half
perform its planned prefix walk, costing at most 10 endpoints per step and
6 per requested gate. Setup and finalization use the remaining displayed
terms. These combinatorial counts also bound any interrupted prefix of a run.

The shared planner admits only prices fitting the original envelope
B(s)=4096+256s+256s², s=S+q+1. An obviously unaffordable 2^M is rejected by bit
length before constructing exponential metadata. It checks complete workspace
projections, orders affordable actions by their declared endpoint prices and
reserves the sum of all planned actions against B. An unreserved fallback
cannot run. Workers validate the source-bound question, prices and canonical
path and then consume it. They do not choose new orders or recovery targets.

Thus the numerical endpoint work of the entire planned path, including failed
attempts, is at most B(s). Both methods use the same logarithmic precision
rule and fixed accuracy contract. This is a numerical scheduling theorem;
it does not prove strict quadratic bit complexity or the public engine's
end-to-end cost. The source checks, planning, Python control, recovery and
publication also appear in the whole-process measurement ledger.

If both routes are reserved, their prices satisfy P1 <= P2. A failed first
route spends at most P1, so a successful second route costs at most P1+P2 <=
2 P2, including that failure. If the first completes, its cost is at most P1.
This is a bound relative to declared complete-work prices, not a constant
regret theorem against the cheapest actual execution. Individually affordable
routes need not both be reserved if their sum exceeds B; conditional completion
always refers to the recorded complete path.

The extra wrapper adds a fixed number of source/query passes, validations and
checkpoint serializations, not a growing search over methods. Root-target
sorting already present in query validation costs O(R log R); the remaining
container visits are O(S+q) under the usual unit-cost model. Integer/string bit
costs and the source recognizer itself are outside this statement. Empirical
whole-process VM deltas are reported separately, rather than calling the extra
planning/publication work free.

## Continuations, guarantees and scope

Previously checked coordinates survive later numeric or deadline refusals.
The first published value for each coordinate stands. All attempted arithmetic
is charged, including an interrupted challenger, and the fallback workspace is
priced before launch. Request checkpoints are atomically replaced before an
action starts and after it returns, so the saved record preserves earlier
checked answers and names the current phase. Outer ownership receipts remain
authoritative for whether a process finished cleanly.

The two representations are complementary: the rare-cause method can avoid
exponential finding work when posterior mass is concentrated; the finding sum
includes arbitrarily many active causes when the subset work is affordable.
Neither certificate is used to predict the other's correctness. The planner's
cost comparison uses source/query properties only.

The guarantee is conditional completion with bounded work. If no affordable
representation certifies, the result remains incomplete. This construction
does not solve every noisy-OR model in polynomial time. The growing controls,
real exposed inputs, forced-arm comparison and remaining failures must all
remain visible beside the work curves.
