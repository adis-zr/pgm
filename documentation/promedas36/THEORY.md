# FM36 prospective completion and cost argument

Frozen before large evaluation. This is a finite-domain, conditional completion
statement about the unchanged FM35 methods, and a separate public routing/time
forecast. No universal successful-inference or wall-time theorem is asserted.
Substantive derivation started 7 December 2026 at approximately 21:17 UTC; the
freeze timestamp records its end, within the commissioned 90-minute limit.

## 1. Original model and retained-region certificate

The generator writes exact rational conditional tables, with child index first
and last index fastest. Roots are independent. Each gate has zero-state table
`[1, tp, theta, tp*theta]` and its complement, where `tp` is the first root's
inhibition at the initial gate and zero subsequently. The observed terminal
has zero table `[lambda,0]`. Thus, after eliminating a chain,

    q_j(D) = P(Y_j=0 | D) = lambda_j product_i theta_ji^D_i.

The root order affects which original accumulator a prefix denotes, but does
not change terminal semantics. An active prefix gate implies the terminal's
positive state. All terminal evidence remains global for both query scopes.

For A_k = {sum D_i <= k}, let Z_k=P(E,A_k), N_k=P(X=1,E,A_k).
If 0 <= P(E,A_k^c) <= U and Z_k>0, then

    N_k/(Z_k+U) <= P(X=1|E) <= (N_k+U)/(Z_k+U).

To prove it, write the omitted numerator and denominator as n,t with
0<=n<=t<=U, and extremize (N_k+n)/(Z_k+t). The exact common width is
U/(Z_k+U). This applies to every root and original accumulator, without a
query-local replacement for the normalizer. A sufficient condition is
U < Z_k/99; a strict margin must also cover numerical and publication error.

## 2. Heterogeneous ordinary priors and imperfect drivers

Let ordinary root count N be a sum of independent Bernoulli variables with
unequal probabilities and mean mu. For every integer t>=1,

    P(N>=t) <= E[choose(N,t)]
             = sum_{|I|=t} product_{i in I} p_i <= mu^t/t!.

The last inequality follows by expanding mu^t: each distinct-index product
occurs t! times, and repeated-index terms are nonnegative. Also
P(N=0)=product(1-p_i)>=1-mu, by the union bound. No exchangeability assumption
or fitted prior is used.

For one driver H of prior h, consider H=1,N=0, which belongs to A_k for k>=1.
The conditional terminal success product is product_j(1-lambda_j theta_Hj).
It is at least 1-sum_j lambda_j theta_Hj when that quantity is positive.
Consequently the proposed bound is valid:

    Z_k >= h(1-mu)(1-sum_j lambda_j theta_Hj).

The product gives a stronger positive alternative even when the sum bound
becomes vacuous. The tail is bounded by

    U_k <= h mu^k/k! + (1-h) mu^(k+1)/(k+1)!.

For two independent drivers with equal prior h, the both-active/no-ordinary
event belongs to A_k for k>=2. Put b_j=lambda_j theta_1j theta_2j. Then

    Z_k >= h^2(1-mu) product_j(1-b_j)
        >= h^2(1-mu)(1-sum_j b_j),
    U_k <= h^2 mu^(k-1)/(k-1)!
           +2h(1-h) mu^k/k! +(1-h)^2 mu^(k+1)/(k+1)!.

For C each finding has exactly one connected driver, so b_j<=7/(128M)
despite the absence of a single all-covering driver. Thus sum b_j<=7/128.
For A/B the same upper bound holds. Their source-independent lower bounds are
h(1-mu)*121/128 and h^2(1-mu)*121/128 respectively. At mu=1/64 A has a
two-cause width bound below 0.00015; B at mu=1/4 has a three-cause bound below
0.0072; C at mu=1/64 has a three-cause bound below 0.00016. These are sufficient
mathematical margins, not observed certificate outcomes. C's two-cause prior
bound fails the 0.01 threshold; that does not rule out the implemented
finding-conditioned two-cause bound or any other certificate.

D replaces the shrinking driver inhibition by 1/16. Its product support
decays with M; the universal product lower bound is h(1-mu)(121/128)^M.
The prior-tail sufficient condition fails on the four prescribed sizes.
Neither this failure nor a forecast refusal proves inference hardness.

## 3. Finite fixed-precision domain and error bound

The claim here covers R=M in [32,128], the exact A/B/C/D scalar sets, a root
occurring at most once per finding, and either allowed query. Source input
widths are far below the existing logarithmic admission limit. Precision is
the unchanged p=256+2 bit_length(S+2n+1), at least 282 bits on this cohort.
MPFR directed basic operations and rational conversions have relative error
at most eta=2^(1-p) when nonzero and in range. This is the standard MPFR basic
operation contract, not a claim that interval dependency is absent.
Primary source: [GNU MPFR manual, rounding](https://www.mpfr.org/mpfr-current/mpfr.html#Rounding).

Here is a deliberately loose, input-based error majorant. It also explains
why arbitrary tiny normalizers or arbitrary chain repetitions are excluded.
For m eta<=1/4, repeated nonnegative product/division factors with individual
relative error at most c eta have relative error <=2mc eta. For a sum of m
nonnegative terms, their maximum relative error plus 2m eta bounds the sum's
relative error. For subtraction use absolute error: operand errors add and
the additional rounding error is <=eta times the sum of operand magnitudes.
Clipping a mathematically nonnegative quantity at zero cannot increase its
distance from the exact value. These three elementary inequalities prove the
following loop bounds by induction; bounds refer to either endpoint's error.

| Stage | Conservative error bound | Input facts and loop bound |
| --- | --- | --- |
| Priors, odds, source coefficients, successes | 2^16 eta relative for nonzero positive products/successes | p0>=3/4; odds<1; at most 128 factors; each success>=1/8, so complement conversion errors are amplified by at most 8 |
| A retained state's mass and its likelihood with one finding removed | 2^20 eta relative | At most three odds and 128 changed findings. Baseline success is exactly 1/2,1/4 or 1/8, so its divisions are exact binary rescalings; final removed-finding division has denominator>=1/8 |
| Z, root sums, touched masses, positive recovery sums | 2^24 eta absolute | At most K3=349633<2^19 states; sums of exact masses or removed-finding masses are <=1; positive-sum lemma |
| Prior-tail recurrence and two-cause tilted-tail transformations | 2^30 eta absolute | Count bins<=1, sum odds<1, sum odds squared<1; <=128 updates per transform; cancellation is charged absolutely; min with the positive prior tail retains a valid upper bound with this error |
| H_j recovery | 2^32 eta absolute | Subtract two sums, divide by baseline>=1/8, add a positive sum; all exact target masses<=1 |
| Prefix adjustments and gate numerator | 2^56 eta absolute | <=128 prefix steps; <=8129 indexed state updates per root, <2^20 total per chain; multipliers/complements in [0,1]; each decrease sums masses<=1; errors in subtraction accumulate, never divide by a prefix mass |

The last row can be checked with a particularly coarse recurrence: initialize
every adjustment from a 2^20 eta relative enclosure, use the product lemma for
<=128 further multiplications, bound every decrease by the sum lemma with
<=2^19 terms, and then add <=128 decrease errors to the initial H error.
Even dropping the mass weighting and multiplying 2^24 eta by 2^19 terms and
128 steps gives <2^51 eta; the stated 2^56 allowance covers complements,
rounding and the final H-current subtraction. All earlier bounds are smaller.
Use e=2^60 eta uniformly for numerator, retained denominator and tail errors.
Every listed arithmetic block is present in the frozen rare/three source;
the signed finding expansion is outside this finite numerical lemma.

All four profiles have Z_3>2^-16 from the displayed product lower bound,
including D at128; Z_2 has the same lower bound for one driver and for C's
two-driver/no-ordinary event. Thus computed positive divisors are resolved.
The ratio error from numerator/denominator perturbations <=e is bounded by
2^34 e; two endpoint divisions and the cap perturbation fit within
2^96 eta. Publication adds at most 2*2^-40. Therefore a sufficient, entirely
input-based completion condition for a completed retained route is

    U_bound/(Z_lower+U_bound) + 2^96*2^(1-p) + 2^-39 < 0.01.

This proves numerical margin for A's rare route and B/C's three route on
this finite domain. It does not prove that the planner reaches those routes.
No observed returned interval appears in this condition. D has no such
certificate-width conclusion.

Exponent safety is also input based: positive priors/inhibitions are bounded
below by 2^-16, baseline products by 2^-384, retained masses by 2^-500, and
prefix-adjusted masses by 2^-800. A nonzero subtraction of finite p-bit
operands can lose at most p further exponent positions relative to their
smallest operand; subsequent bounded chain products stay above 2^-2048.
Magnitudes stay below 2^16 before the 2^40 publication rescaling. The frozen
environment records MPFR's exponent range and traps; that range contains
[-2048,2048]. Exact zeros are handled as zeros, not positive-divisor witnesses.

Open scope: no uniform theorem for arbitrary scalar sets, repeated roots,
growing unbounded R at logarithmic precision, or signed-expansion cancellation.
The finite loop majorants are mathematical bounds, not an independent formal
verification of the production Python interpreter or MPFR implementation.

## 4. Complete work and memory, including failed actions

Let L=L_Q be the sum of longest requested chain prefixes, G the requested
gates, T requested roots, H requested chains, q coordinates, O observed roots,
Lc all chain steps, E distinct nontrivial root/finding incidences. Here O=0
and Lc=E. S is original factor entries plus scope references, not variable
count. Let K2=1+R+choose(R,2), J=M(M+1)/2,
K3=sum_{i=0}^3 choose(R,i), H3=sum_{i=0}^2 choose(R-1,i).
The unchanged complete directed-endpoint quotes are:

    P2 = 64+40R+6M+16K2+22RE+28J+24ME
         +6L+6RL+4G+7q+4O+4Lc
    P3 = 64+40R+12M+20K3+26H3E
         +6L+6H3L+4G+7q+4O+4Lc
    PF = 64+40S+(2^M-1)(2R+2)+2^M(6R+4+6T)
         +2^(M-1)(2H+10L+6G)+4G+2H+2T+6q.

These follow the loop partitions in the accepted Round30/31/32 theory, read
against the promoted source. Tests compare independent formulas with source
quotes without evaluating any primary likelihood. The planner rejects an
exponential quote by bit length; orders affordable rare/findings by quote;
then appends three only if its entire quote fits remaining B(s). Hence a
failed rare followed by three costs at most P2+P3, not P3 alone. Every
interrupted prefix is bounded by its admitted price. The public path may
retain a pre-existing affordable exact/easy route instead; our route
predictions are explicitly conditional on that precedence decision.

At s=S+q+1 and precision p, workspace projections in bytes are

    W2 = 2^20 + 2048(K2+s)
    W3 = 2^20 + (4096+32 ceil(p/8))(K3+s)
    WF = 2^20 + 2048s + 1024R(M+3).

The actual admitted portfolio allowance is the minimum of 2 GiB and total
3 GiB less parent/descriptor/source/metadata charges and 160 MiB headroom.
The public source charge is 4096+12*source_bytes+160*entries+256*sum(cards)
+128*scope_references+320*factor_count. Retained portfolio metadata is
65536+4096(n+q), and the physical plan has its additional existing serialization
reservation. These are implementation-specific projected allocations, distinct
from sampled process-tree RSS. At128, W3 alone exceeds2 GiB in every profile,
including the less dense C representation. This is an input-only veto.

For dense A/B/D, E=R^2, n=R+R^2, S=11R^2-2R. For C, E=R^2/2,
n=R+R^2/2 and S=11R^2/2-2R. Full queries have q=2E and L=E;
focused queries have q=8 and L of order R, with exact lengths frozen.
Rare work is O(R^3), three work O(R^4), and three storage O(R^3).
Since encoded S=Theta(R^2), three numerical work is O(S^2) on these sequences.
For truly sparse E=Theta(R), K3 is still cubic and can exceed a quadratic
encoded-size envelope; explicit work/workspace admission is indispensable.

Query-dependent quote differences are (6+6R)Delta L+4Delta G+7Delta q
for rare and (6+6H3)Delta L+4Delta G+7Delta q for three. Incidence likelihood
work and global normalizer/tail obligations remain. Full/focused differences
in backend or selected numerical method must be analyzed separately from
shared-method recovery savings.

Directed endpoints exclude Python control, exact source rational validation,
hashing, sorting, source recognition, graph construction, process startup,
serialization, publication and cleanup. Those are charged in wall/RSS records.
Numerical bit cost is endpoint count times arithmetic cost at p bits, plus
exact input manipulation; strict quadratic bit complexity is unproved.
No conversion from quotes to a wall-time theorem is made. The explicit
timing heuristics in PREDICTIONS.json use accepted FM35 timing only and are
allowed to be wrong.

## 5. Independent reference and its remainder

The reference independently parses source bytes. It never imports pgm or
uses candidate answers, retained-state enumeration, count recurrence or
prefix-recovery code. On the eight small controls it sums all 2^R root
assignments and eliminates each original chain's two-state tables with
forward/backward matrix messages. This is an exact raw-factor calculation.

For a large reference, condition all designated drivers active (weight w).
Ordinary roots remain independent and are integrated analytically. With
b_j=lambda_j product_driver theta_dj, q_j(D)<=b_j. For any subset J of at
most two findings the exact failure moment is

    T(J) = product_{j in J} b_j
           product_i(1-p_i+p_i product_{j in J} theta_ji).

Inclusion-exclusion through order two gives an upper bound Z2 on P(E),
with lower bound Z2-(sum b_j)^3/6. Pointwise Bonferroni and
sum_{j<k<l} b_j b_k b_l <= (sum b)^3/6 prove the remainder.
For root numerator X=1, multiply the moment by p_i t_i/(1-p_i+p_i t_i);
the remainder is at most p_i(sum b)^3/6. For a gate with prefix failure a_g,
its joint positive numerator is E[(1-a_g) product_{l!=j}(1-q_l)].
Integrate a_g by replacing the independent-root factors with
1-p_i+p_i t_i theta_prefix_i. This is a finding-moment identity, independent
of the candidate's retained-state recovery. The remainder is at most
E[1-a_g]*(sum_{l!=j}b_l)^3/6. Driver prefix factors are deterministic.

For each other driver configuration, drop findings covered by an active driver.
For the remaining m findings, concavity of log(1-exp(x)) gives

    product_j(1-q_j(D)) <= (1-(product_j q_j(D))^(1/m))^m.

For exactly k ordinary activations, minimize product q_j by selecting the k
smallest source-derived products product_j theta_ji. This bounds every such
assignment, without enumerating diagnoses. Multiply this maximum likelihood
by mu^k/k!, sum k=0..12, and bound the remaining k>=13 mass by mu^13/13!.
This deliberately loose bound can cause REFERENCE_UNRESOLVED. Geometric
means use an integer nth root of a rational scaled by 2^(64m), yielding an
exact lower grid point and therefore a rigorous likelihood upper bound.
Branch prior weights are included before normalization. Omitted branch
numerators lie between zero and their evidence-mass bound U_other.

The analytic moments are evaluated in binary64 with an explicit absolute
allowance 2^-24 for each conditional normalizer/numerator sum. At R,M<=128,
there are <=8257 moments and beta=sum b<=7. The sum of unsigned moment
coefficients is at most 1+beta+beta^2/2<=32.5. All positive root factors
are >=3/4 and prefix updates are <=1. Each scalar path, including a complete
reduction and prefix updates, has fewer than 2^20 effective rounding/error
steps after allowing a factor of eight for the well-conditioned divisions
and complements. Using u=2^-53 and gamma_m=mu/(1-mu), the absolute error
is <=128*gamma_(2^20)<2^-24, including the difference of two prefix moments.
Subtractions are bounded absolutely; no relative cancellation assumption is
made. All nonzero arithmetic lies within binary64's normal exponent range.
Reference endpoints are then compacted outward using exact rational arithmetic
to a 2^-60 grid; U_other is rounded upward to2^-80 before normalization.

Validation requires source binding, legal guarantee geometry, non-disjoint
reference/candidate intervals and max(|point-ref_lo|,|point-ref_hi|)<=epsilon.
This independently verifies the requested point-accuracy guarantee. It does
not claim that a wider reference proves containment of every candidate
interval; containment is recorded separately. Too-wide references are
REFERENCE_UNRESOLVED, never accuracy failures or empirical substitutes.

## Claims frozen before observations

| Claim | Type | Scope |
| --- | --- | --- |
| Retained mass and heterogeneous-tail inequalities | Proof / sufficient bound | Independent roots; original positive noisy-OR evidence |
| Numerical margin for A rare and B/C three | Finite-domain sufficient bound | R=M32..128 and the specified scalar/occurrence restrictions; route finishes |
| Complete endpoint/workspace formulas | Source-derived bound | Frozen FM35 implementation; all failed numerical actions included |
| All A and C96 focused will complete | Forecast | Public automatic execution; may be refuted |
| D certificate weakness and large continuation limits | Forecast plus proved workspace veto | Width failure is not an impossibility proof |
| Reference enclosures | Independent analytical bound | Same original inputs and all coordinates; may be too wide |
| General Promedas, real population, dense generic or cross-family success | Open | Not tested by FM36 |
