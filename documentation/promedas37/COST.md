# FM37 work and admission proof

The endpoint allowance covers both retained actions throughout the finite domain.
The binding distinction at size 128 on the prescribed supports is workspace.
The budget also pays for every earlier attempted method. A successful numerical
proof does not imply that a request reaches a method or has time to finish it.

## 1. Cost unit and source inventory

Line references are at the pinned FM36-R base. In sections 1–4, paths are
relative to `src/pgm/algorithms/promedas/`. Write R=M for independent random
roots and positive findings, respectively. Let d_j be the number of roots in
chain j, with 2 ≤ d_j ≤ R, distinct within a chain, each inhibition strictly
between zero and one. There are no observed or fixed roots (O=0). Thus the
number Lc of source chain steps equals the number E of distinct nontrivial
root/finding incidences. In particular 2R ≤ E ≤ R². This accounting allows
any driver placement and any coverage-valid support from the numerical theorem,
including unequal chain sizes. The original equal-half construction uses even R.

There are R unary factors, E−M gates of arity three and M terminals of arity
two. With one factor per child, n=R+E and

    S = 3R+11(E−M)+6M = 11E−2R.

Here S counts **table entries plus scope references**. This differs from
`meta['source_entries']` in public planning, which counts table entries only.
Let q be the number of distinct requested coordinates, T the number of requested
random roots, G the number of requested gate variables, H the number of requested
chains, and L the sum of their longest requested prefix lengths. Variables and
coordinates are counted separately. A prefix includes the first root. In
particular q ≤ 2n, T ≤ R, H ≤ M, G ≤ L ≤ E. These facts follow from
`rare_causes.py` 43–118, 136–185 and `prior_plan.py` 17–24. Set

    s = S+q+1                 B = 4096+256s+256s²
    p = 256+2 bit_length(S+2n+1)
    Kk(r) = Σ_{i=0}^k binom(r,i)    Kk = Kk(R)
    hk = K_{k−1}(R−1)         h2 = R    h3 = (R²−R+2)/2
    J = M(M+1)/2.

Binomial terms above the population size are zero. The symbols h2,h3 count
states containing a specified root. They are unrelated to the driver prior.

One endpoint is one charged call for conversion, add, subtract, multiply,
divide, floor or ceiling. Ordinary interval primitives use two calls. Exact
rational preparation, constants, comparisons, min/max, clipping, masks,
hashing, diagnostics and string formatting have separate costs. A charge
counts a directed API call, irrespective of the number of library instructions
behind it. See `rare_causes.py` 188–235 and `three.py` 14–64.

## 2. Complete prices from the loops

The implemented ceilings in `prior_plan.py` 27–45 and `plan.py` 29–38 are

    P2 = 64+40R+6M+16K2+22RE+28J+24ME
         +6L+6RL+4G+7q+4O+4Lc
    P3 = 64+40R+12M+20K3+26h3 E
         +6L+6h3 L+4G+7q+4O+4Lc.

The following partition audits both prices. Each numeral is an endpoint
count. The references give rare lines first and three lines second.

| Block | Rare | Three | Derivation |
|---|---:|---:|---|
| Random prior setup | 14R | 8R | Two conversions, odds division, all-inactive product. Rare also accumulates odds, computes their squares and accumulates the squares. 293–298 / 120–124. |
| Absorbing prior tail | 18R | 24R | Two operations for the tail, one for bin zero and three for each of k other bins, each directed twice. 361–366 / 66–73, 187–191. |
| Observations and chain steps | ≤4O+4Lc | ≤4O+4Lc | Conversion and multiplication per observed root or coefficient. 271–284, 300–313 / 97–110, 126–139. |
| Finding baseline | 6M | 6M | Leak conversion, complement, product. 300–321 / 126–147. |
| Per retained state outside incidences | ≤14 | ≤18 | Up to k prior multiplications, one weighted product, k root sums, one optional sole-zero sum, one Z sum. The sole-zero sum is absent here. 331–359 / 157–185. |
| Per changed finding | ≤10 | ≤12 | Up to k multiplications, one complement, baseline division and replacement multiplication. 325–348 / 151–174. |
| Per touched recovery state | ≤12 | ≤14 | Up to k multiplications, one complement, division to remove the finding, two positive sums. 399–414 / 194–209. |
| Per requested chain | 6 | 6 | Subtraction from Z, division by the baseline and an addition for H_j. 415–419 / 210–214. |
| Prefix and gate recovery | ≤6L+6h2 L+4G | ≤6L+6h3 L+4G | Per step convert, complement and subtract. Per indexed state multiply, add and multiply. Per requested gate multiply and subtract. 420–436 / 215–231. |
| Ratios and grid | ≤2+7q | ≤2+7q | Two denominator adds globally. Per nonobserved coordinate two divides, one numerator add, two rescalings and floor/ceil. 441–471 / 236–266. |
| Final normalizers | 6 | 6 | Two interval multiplications and one interval add even when root evidence mass equals one. 481–486 / 275–280. |

Each root belongs to exactly hk states by choosing its companions. Union over
adjacent roots bounds changed visits by hk E, and independently bounds recovery
visits by hk E. Thus their prices sum to at most 22RE and 26h3 E. Index lists
also give ≤hk L prefix visits. The guards in `rare_causes.py` 472–486 and
`three.py` 267–280 follow, including the second check **after** finalization.

**Rare tilted tail, lines 367–396.** The half conversion costs two endpoints
once. For one transform, the leak product takes two endpoints per finding.
The e2 calculation has three interval operations, retained has three and
the returned tilted tail has two. The singleton correction takes one further
interval subtraction, the pair correction two subtractions and one addition.
Fixed prices are therefore 20 per singleton and 26 per pair, ≤28J overall.
For each touched root, there are ≤2 theta multiplications, one changed-odds
multiplication, two u operations, four v operations and three operations for
the total product, ≤24 endpoints. Each incidence appears in one singleton
and M−1 pairs. Unions count shared roots only once, so visits are ≤ME.

**Reconciliation of the chain overhead.** The rare quote has no separate
6H term. The 40R prior allowance has 8R left after 14R+18R, enough for
6H because H ≤ M=R. Independently, the unused fixed tilt allowance is at
least 2J ≥ 6H for M≥5. Only one such credit is needed. Three uses 6M+6H
within 12M. The constant 64 in each quote covers 2+6 fixed publication
endpoints and the rare half conversion. No part of a prefix visit is charged
twice to make this reconciliation work.

**Signed alternative.** This audit needs no signed numerical lemma.
For K=2^M the third quote, when constructed, is

    PF = 64+40S+(K−1)(2R+2)+K(6R+4+6T)
         +(K/2)(2H+10L+6G)+4G+2H+2T+6q.

In `findings.py` 41–70 the initial conversions and multiplications cost at
most 4O+4R+2M+4Lc+2L ≤40S. Lines 99–113 have K−1 changed branches at 2R+2.
Lines 72–97 have K leaves at 6R+4+6T, with half the leaves for a chain
taking a two-endpoint correction and the other half its ≤10-per-step and
six-per-gate recovery. Lines 114–143 charge two for Z, 2T+2H+4G for recovered
sums, ≤6q for normalized publication and two for original mass. The planner
rejects before constructing K if M ≥ bit_length(B). The proof below rules
out this entire alternative even when K is constructed.

## 3. Work admission and actual query savings

For 32 ≤ R ≤ 128, q ≤ 2(R+E) ≤ 3E and 10E ≤ s ≤ 13E+1 ≤ 14R².
Hence 25600E² ≤ B < 65536R⁴. The signed quote satisfies
PF ≥ 6R·2^R > 65536R⁴. At 32 its displayed lower bound is 12 times the right side,
and the ratio grows by 2(R/(R+1))³ > 1 per increment. Using K2,J ≤ R²,
K3 ≤ R³, h3 ≤ R²/2 and the prefix bounds gives

    P2 ≤ 64+46R+44R²+52RE+35E
    P3 ≤ 64+52R+20R³+16R²E+35E
    (P2+P3)/E² ≤ 1+1+11+26+2+5R+8R
                 = 41+13R ≤ 1705 < 25600.

The last line bounds 128, 98R, 44R², 52RE, 70E, 20R³ and 16R²E separately
after division by E² using E≥2R. Thus **even the sum fits**. In particular
this is a finite range result and does not extend the sparse conclusion to
unbounded R.

`prior_plan.path` 48–54 sorts admitted rare/findings by quote and method and
subtracts each reserved price. `plan.path` 41–48 appends three only if
admitted and fully affordable in the remainder. In this domain W3 > W2
(section 4), so the unforced portfolio is empty, rare, or rare then three.
`plan.validate` 65–74 recomputes the quotes and schedule. `execute.py` 10–66
validates every returned row, retains the first checked answer for each
coordinate, stops at complete coverage with positive witness, and adds every
attempt's actual arithmetic, including a caught refusal, before comparing
against both method and total bounds. The second action recomputes the
original question. It receives no discount for prior rows. Costs through
rare are ≤P2 and through three ≤P2+P3. If rare has already completed, the
second reservation is unused. If it has only partially succeeded, a complete
three action fills all gaps and the earlier rows keep their own guarantees.

The rare counter charges at call entry and checks the envelope retrospectively.
Three guards each pair, charges one on a lower-call exception and charges both
before the upper call after lower success. Its one-endpoint operations also
have a live guard. Ordinary numeric refusals and polled deadlines preserve
counts. Every interrupted prefix lies within the same static ceilings by
nonnegative call counts. A process kill can lose an in-flight ledger. Neither
the ceiling nor a prior checkpoint recovers that exact spend.

### Exact count for uninterrupted computation

The following identities sharpen the quotes for this domain. They also apply
when the loops finish but the width check withholds rows. Assume a positive
computed Z lower endpoint and no interruption. Let N_j be the chain root set,
V_j=Kk(R)−Kk(R−d_j) the number of retained configurations touching j,
Q the requested chains, and q_u the number of requested nonobserved coordinates.
For each action k the exact query-dependent portion is

    Dk = 2T hk + Σ_{j∈Q}(6 + 2d_j hk + 8V_j)
         + (6+6hk)L + 4G + 7q_u.

Every requested root is updated once per containing state. In a touched chain,
the total number of active incident factors over all states is d_j hk. Each
touched state also has one success complement, one division and two sums.
All source coefficients are nontrivial and all successes positive, so each
indexed state has an adjustment. This proves equality, including the per-chain
initialization. The remaining global cost is

    Ak = 32R + 6M + 4E + 2R hk + 4Kk + 2E hk + 6Σ_j V_j + 8
    A2 additionally includes
       2 + 20M + 26 binom(M,2) + 2ME
         + 20 Σ_{J'⊆findings, 1≤|J'|≤2} |⋃_{j∈J'} N_j|.

The first three terms of Ak cover setup and the positive count tail.
Prior multiplications across all states give 2R hk, weighted products and Z
give 4Kk, incident products give 2E hk, then each changed finding has three
more interval operations. The final eight cover denominators and normalizers.
In rare's additional term, each actual theta incidence is multiplied M times
across transforms. The other ten interval operations occur once per touched
root per transform. Consequently a completed calculation costs Ak+Dk.
Both Ak and Dk derive from source and query alone.

For the same method, the quote difference ALL minus FOCUSED is only
(6+6hk)ΔL+4ΔG+7Δq. Quotes reserve worst-case root and recovery-state work
in both scopes. The actual difference Dk(ALL)−Dk(FOCUSED) also reflects the
root targets and touched chains. For dense A128, h2=128, V_j=8256,
ΔT=126, ΔH=126, ΔL=16256, ΔG=16254 and Δq=32760. The actual saving is

    32256 + 126(6+32768+66048) + 774·16256 + 4·16254 + 7·32760
    = 25360308 = 61872270 − 36511962.

The two rightmost counts are the retained FM36-R ALL and FM36 FOCUSED
records in `../promedas36r/analysis/QUERY_SAVINGS.json`. Likewise A96
uses 26,251,886 versus 15,526,074 endpoints. These are comparisons across
transport versions. All likelihoods, positive mass, normalizer and tail
obligations remain, and a change of executed methods requires summing the
respective Ak+Dk terms before comparing. No timing ratio follows.

## 4. Workspace and examples

The projected action workspaces in bytes are

    W2 = 2^20 + 2048(K2+s)
    W3 = 2^20 + (4096+32 ceil(p/8))(K3+s)
    WF = 2^20 + 2048s + 1024R(M+3).

See `prior_plan.py` 32,39, `plan.py` 35–37, `rare_causes.py` 286–291
and `three.py` 112–118. K3≥K2 and the larger coefficient gives W3>W2.
For every allowed support W2 ≤ 2^20 + 2048·15·128² = 504,365,056.
For R≤96, S+2n+1=13E+1, so p≤292, K3≤147537 and s≤119809.
Thus W3 ≤ 2^20+5280(147537+119809) = 1,412,635,456.
Both statements concern the maximum portfolio cap. Actual available memory
can be lower.

At R=128 with E≥8192, S≥89856, p≥290 and K3=349633. Even q=0 gives

    W3 ≥ 2^20+5280(349633+89856+1) = 2321555776 > 2^31.

This covers A/B/D dense and the original split C. It does not assert a veto
for arbitrary sparser support. For intermediate sizes or other supports the
exact test at available workspace W is
K3+s ≤ floor((W−2^20)/(4096+32 ceil(p/8))).

Selected records from `../promedas36/PREDICTIONS.json` show the distinction
between reservation and measured execution.

| Case | P2 | P3 | W2 bytes | W3 bytes | Consequence at 2 GiB |
|---|---:|---:|---:|---:|---|
| C096 FOCUSED | 20,604,720 | 550,732,436 | 114,020,352 | 1,040,372,992 | Both reserved |
| A128 ALL | 109,879,376 | 4,269,394,772 | 453,644,288 | 2,970,362,176 | Rare only |
| C128 FOCUSED | 48,685,322 | 1,741,517,320 | 202,002,432 | 2,321,598,016 | Rare only |

For C096 FOCUSED, E=4608, L=48, q=8, p=288. Reservation is 571,337,156
against B=653,006,219,776. The original FM36 report records 10,736,878
endpoints for unsuccessful rare and 122,106,418 for three, 132,843,296
in total. Its 55.684 owned seconds and 197.2 MiB sampled tree RSS are
observations. Its historical validation and C096 ALL's deadline
are compatible with the same conditional numerical theorem. B32's two
reference gaps remain **OPEN**.

## 5. Public planning and execution conditions

Paths here are relative to `src/pgm/`. The following conditions are additional
to the analytical width test.

1. The public request (FM36 uses automatic, deterministic, epsilon 1/200,
   delta zero, 120 seconds and 3072 MiB) passes inspection and query binding.
   `switchboard.py` 74–119 calls policy selection, then
   `planning/promedas.py` 26–68. The binary eligibility screen in
   `planning/competition.py` 15–27 must pass. Existing exact/easy precedence
   must release the opportunity. An empty list of choices, a structural forest
   or stream in first position, an affordable complete-cost forecast, or a fitting structural
   native identity forecast can prevent selection. The estimated common
   startup/cleanup, parsing and publication sum must be strictly below the
   remaining time. These gates include no conversion from Pk to seconds.
2. Write U=3·2^30, I for the inspection estimate before portfolio metadata,
   D for the query descriptor, X for source plus evidence file bytes, A for
   table entries and F for scope references. For this domain with seed 1701
   and the frozen thresholds, `planning/problem.py` 181–188 sets
   D=8192+128n+224M+160n+128F+224q+4b, where b is the sum of byte ceilings of
   the bit lengths of the two epsilon integers, the two delta integers and
   the seed. The planner uses `planning/promedas.py` 69–95 to compute

        parent = max(controller RSS, I+D)
        source = 4096+12X+160A+256(2n)+128F+320n
        metadata = 65536+4096(n+q)
        W = min(2^31, U−parent−source−D−metadata−160·2^20).

   W must be positive. The D outside parent is an additional charge in the
   code. The planner reloads bound source with limit max(1,U−parent−metadata),
   recognizes the family and compiles with W. Each action needs Wk ≤ W.
   The serialized instruction must satisfy 8·encoded_bytes+32768 ≤ metadata.
   The controller inserts the portfolio first and removes the other block
   choice, leaving other backends as possible later attempts.
3. `planning/decisions.py` 225–232 and `planning/execution.py` 67–80 check
   4096+16384·number_of_choices and 4096+Σ(8192+8·encoded_body_bytes),
   respectively, each against U−(I+metadata)−D. These tests use the same headroom.
   Neither charge is separately deducted from W. The executable packet, source,
   query and claimed configuration must survive worker rebinding. Explicit
   query payloads must fit max(0,floor((U−local RSS−4096)/128)) at both write
   and read time. Serialization, validation and launch rechecks use existing
   deadlines (`runtime/query_transport.py` 22–92, `runtime/attempts.py`
   318–394). Other input loading and descriptor guards must also pass.
4. `planning/promedas.consume` 119–144 reconstructs the unforced plan, checks
   source, query, requested epsilon and ownership charges, and verifies
   W+parent+source+metadata+D+160·2^20 ≤ U. It checks minimum ownership
   charges, including a source floor computed with zero file bytes. The
   planner uses actual file bytes. `backends/promedas.py` 13–33 requires

        max_{scheduled k} Wk ≤ U−parent−max(worker RSS,source+D)
                               −metadata−160·2^20.

   This check includes a scheduled continuation even if rare would finish
   first. The peak uses a maximum of sequential projections. It does not
   establish physical reclamation or a theorem on allocator behavior.
5. Actual memory must suffice for allocations and concurrent process-tree
   enforcement. The controller samples the process hierarchy and checks
   deadlines and cleanup (`runtime/attempts.py` 394–435). Launch, numerical
   work, callbacks, checking, output, receipt reconciliation and cleanup must
   finish inside their respective windows. The publication reserve is
   min(0.15 seconds, one tenth of nonnegative remaining time) at its call
   sites, a heuristic (`runtime/deadlines.py`, `runtime/envelope.py`,
   `planning/lifecycle.py`, `backends/promedas.py` 13–20). Exact rational
   row, label, simplex and mass checks in `validation/publication.py`
   41–145 and controller assembly in `switchboard.py` apply. The shared true
   posterior witnesses simplex feasibility even when answers come from
   different actions. Observed coordinates are handled by the controller
   after positive evidence. The final controller clock can suppress late
   results. Other backend attempts consume real time and memory under the
   same request and have their own work units.

## 6. Scope of the cost conclusion

On the dense and half-dense sequences E=Θ(R²), the rare quote grows as
O(R³), three as O(R⁴)=O(S²), and state inventories as O(R²) and O(R³).
These describe the formulas. They imply no unbounded numerical guarantee.
On sparse sequences E=Θ(R) three can outgrow a quadratic encoded-size budget.
A bit model needs at least a separate arithmetic-cost factor for the p-bit
endpoint operations, including conversion and division. It also needs source
bytes, exact rational parsing and validation, integer and container work,
ordering, hashing, traversal, binding, checkpoint and publication costs.
See [range and conversion analysis](RANGE.md) for diagnostic serialization.
The empirical wall/RSS ledgers include processes, startup and cleanup. A
sampled peak cannot exclude shorter transients. Neither a strict quadratic
end-to-end bit bound nor a wall-time completion theorem follows here.
