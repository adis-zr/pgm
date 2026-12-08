# Finite precision completion of the two retained Promedas routes

**Theorem at the published FM36-R source.** The unchanged numerical kernels enclose the original marginals and resolve positive mass throughout the domain below. With admission, sufficient physical resources and no deadline interruption, the rare action completes A and the three-cause action completes B and C. The sufficient widths include conversion, dependent interval operations, normalization and publication. The result covers all legal parameter choices and chain orders in these profiles, including the split-driver example. It requires neither a fitted model nor previously returned answers.

| Profile and action | Retained mass floor z | Prior cap bound U | Upper bound on published width |
|---|---:|---:|---:|
| A, rare | 7623/131072 | 69/8388608 | 0.000141410542 |
| B, three | 363/8192 | 31/98304 | 0.007066332348 |
| C, three | 7623/2097152 | 19019/34359738368 | 0.000152256449 |

These are ceilings at twelve decimal places, calculated with the deliberately weaker precision floor 256 and the prospective inflation in §8. Required width is 0.01. A also passes three. B/C rare and either D action lack a narrow-width conclusion from this test. There is no claim of a refusal theorem for them.

[RANGE.md](RANGE.md) and [COST.md](COST.md) are integral proofs of the range and resource lemmas. [INVENTORY.md](INVENTORY.md) applies them to historical inputs. The references R2 and R3 mean `src/pgm/algorithms/promedas/rare_causes.py` and `three.py` at `a5323f9ae2763048e23d1f059691c012c6c7f169`. All statements below concern this implementation. Earlier theoretical sources are the retained identity and tilts in Round30, the portfolio and competing price in Round31, and the three-cause extension in FM32. This proof replaces the qualified numerical argument in FM36 §§2–4. It makes no claim about the independent reference arithmetic in FM36 §5.

## 1. Quantifiers and assumptions

Take any integer R=M from 32 to 128. There are R independent unobserved Bernoulli roots, M disjoint serial finding chains conditional on those roots, one factor per child, and no other factors or evidence. All terminal variables are observed one. Use exact rational inputs in the recognized child-first binary format. For each chain take 2 through R distinct roots in any order. If the first two inhibitions in order are a,b, the first gate's zero row is [1,a,b,ab] with parents second root and first root. Subsequent gates take the new root and previous gate, with zero row [1,0,b,0] for the new inhibition b. One rows are complements. The terminal zero row is [λ,0]. The original chain has one internal variable for each prefix of length at least two.

* All driver priors h equal 1/16. There is one driver in A/B/D, present in every chain. C has two, exactly one present in each chain. Its prescribed split is equal halves, hence even R. In the original C construction the ordinary supports use distinct cyclic offsets over a common permutation with length R/2. Even in a worst column, of R/2 covering offsets at most two are missing, so each chain has at least R/2−2 ordinary roots. All A/B/D chains in the generator are dense.
* The proof allows any supports satisfying the stated chain and driver conditions, including unequal splits at odd R. No equal per-finding degree or equal ordinary priors are used. The dense and half-dense cost examples apply only at their own incidence counts. The split condition matters. An omitted all-covering driver without a replacement could destroy the witness. A chain of one root cannot encode the prescribed nonzero inhibition with the generator's [λ,0] terminal and no gate.
* Choose ordinary weights independently from {1,2,3,4}. Their priors are μ times the weight divided by the total ordinary weight. Use μ=1/64 in A/C and 1/4 in B/D. Every connected ordinary inhibition is 1/4, 1/2 or 3/4. The driver inhibition is 1/(16M) in A/B/C and 1/16 in D. Each λ is 1/2, 3/4 or 7/8. Absent incidences act as one. All rational table entries, including products and complements, have numerator and denominator under 2^16. In particular the ordinary denominator is at most 64·508 and any first-gate denominator is at most 4·16·128 or 16. They pass the R2:48–64 scalar guard.
* ALL requests both states of every nonterminal. FOCUSED requests both states of driver zero, an ordinary root and two gates in distinct findings at the prescribed quarter and three-quarter prefix positions, rounded half up and clamped. The numerical proof works for arbitrary legal selections of those roots and prefixes, and indeed any ordered subset of distinct nonterminal coordinates. Keep epsilon 1/200 and delta zero. The historical deterministic automatic requests use seed 1701 and unchanged 120-second and 3072 MiB contracts.

The family and query binding checks are R2:43–185, plan.py:51–92 and planning/promedas.py:119–144. The program recognizes a broader family. The extra profile, incidence and coverage restrictions are **hypotheses** of this theorem, not new selection rules. The frozen 16 models are instances. Neither the digest seed nor a historical timing is a hypothesis.

Write E for incidence count and use ℰ for terminal evidence. Then n=R+E, S=11E−2R including scope references, and p=256+2 bit_length(S+2n+1)=256+2 bit_length(13E+1). For 2R≤E≤R² the precisions are even and between 276 and 292. The weaker 256 floor simplifies the estimates. No kernel precision changes.

## 2. Arithmetic contract and its binding

The qualified environment is Linux x86-64, CPython 3.12.16, gmpy2 2.3.2, MPFR 4.2.2, GMP 6.3.0. [Environment receipt](receipts_v2/02-contexts-retry/stdout.log) and [startup hashes](provenance/START.txt) bind the observed installation. Assume the documented arithmetic, an unmodified fresh runtime with the same default library exponent limits, exact Python integers and Fraction operations, normal formatting limits and no concurrent context or source mutation. The claim relies on those libraries operating as specified. It does not verify their implementations, Python or the OS.

| Context | Precision and rounding | emin, emax | Traps |
|---|---|---|---|
| Ambient | 53, nearest (0) | −1073741823, 1073741823 | All six off |
| Lower | p, toward −∞ (3) | same | Underflow, overflow, invalid, division by zero, erange on. Inexact off |
| Upper | p, toward +∞ (2) | same | Same as lower |

Subnormalization is off. R2:188–209 constructs fresh endpoint contexts by keyword. In gmpy2 2.3.2 these begin with the library defaults. They do not copy an arbitrary active Python context. The plain mpfr zero and one constructors do use the ambient environment. They produce exact constants. R3:14–64 inherits those contexts and conversion, using paired accounting for the same directed operations. No theorem is made for caller-modified ambient settings, externally altered MPFR limits or a trapped inexact operation.

**Primary semantics.** See [GNU MPFR 4.2.2 manual](https://www.mpfr.org/mpfr-4.2.2/mpfr.html), §§4.2–4.4 on representation and rounding, §4.6 on exceptions, §5.2 on assignment including mpfr_set_q, §5.5 on arithmetic functions, and §5.10 on integer rounding. See the [gmpy2 2.3.2 release](https://pypi.org/project/gmpy2/2.3.2/#files), source distribution SHA-256 `f20b7e2f8fd16f8d6846bb5b73359c3cc5aa41ec5cf266321d362f547c8fd097`, docs/contexts.rst **Context Type**, docs/mpfr.rst **mpfr Type** and **mpfr Functions**, docs/mpq.rst **mpq Type**, and their release docstrings. The [online Contexts reference](https://gmpy2.readthedocs.io/en/latest/contexts.html) tracks development. The version-specific dispatch below uses the hashed release.

1. In gmpy2 src/gmpy2_context.c:59–81,594–626,881–894,1010–1049, the default context sets the MPFR default range, parses overrides and distinguishes the two directed modes. The bundled mpfr.h:215–216 defines those limits. R2.value first creates an exact mpq from the two Python integers. For context.add(mpq, mpfr(0)), src/gmpy2_add.c:203–240 takes the real mixed branch and passes precision selector 1 with the operation's context. In src/gmpy2_convert_mpfr.c:248–265,373–385 that selector for an mpq means context precision and mpfr_set_q with context rounding. The zero operand is exact and the following addition cannot change the rounded value. Thus there is one effective rounding. The MPFR warning about unrepresentable rational components does not apply to these small integers.
2. With two mpfr operands the add/sub/mul/truediv real paths use the MPFR operation and context precision and rounding. Their operands are already represented, including the exact ambient constants. See the Real_*WithType functions of the corresponding gmpy2 C sources. The integer 2^40 used in publication is exact in the mixed multiplication path (gmpy2_mul.c:188–207, gmpy2_convert_mpfr.c:130–159). It fits a signed C long here. Context floor and ceil return representable integers in the required directions. These integer results need at most 41 bits. The two diagnostic encodings use as_integer_ratio or as_mantissa_exp, preserving the represented dyadic.
3. The mixed conversion check compares 5,033 distinct rational inputs at nine precision values to exact binade floors and ceilings. This checks binding. The arithmetic contract and the derivation below establish the quantifiers.

## 3. Enclosure and the retained witness

For k=2 or 3, write A_k for at most k active roots, Z=P(ℰ,A_k), and N=P(X=1,ℰ,A_k). Conditional on roots D, the terminal failure probability is

    q_j(D) = λ_j ∏_i θ_ji ^ D_i.

This follows by propagating gate-zero probabilities from the raw rows. A positive gate forces all downstream gates and that terminal positive. Conditional independence between chains holds because each gate belongs to exactly one chain. For each retained assignment the prior equals the inactive product times the active odds. Starting at the product of baseline successes, replacing only affected factors therefore computes the joint mass. All successes are ≥1/8. Every retained subset occurs once. Summation gives Z, and the states containing each requested root give its N (R2:270–359, R3:96–185).

For chain j let w_s be the retained state prior times its likelihood with j removed, H_j=Σ_s w_s. Touched states use their joint mass divided by the recomputed success. The remaining states have baseline success, so their removed mass is (Z−sum of touched masses)/baseline. Adding the touched removed masses gives H_j exactly. Initially current is H_j. For each processed prefix root i the affected states have adjustment w_s times their earlier active prefix inhibitions. Subtracting their sum weighted by 1−θ_ji and multiplying each stored adjustment by θ_ji preserves

    current = Σ_s w_s ∏_{active i in the prefix} θ_ji.

Untouched states keep prefix factor one. A state indexed by the current root necessarily touches j. Its adjustment exists. Hence every decrease leaves a nonnegative current. H_j−current equals the joint positive gate numerator by the forcing property. This proves the exact recovery invariant at R2:398–440 and R3:193–235 for any legal order.

For the prior tail T=P(A_k complement), keep exact count bins 0 through k and an absorbing tail. With x=1−y and y the new prior, start from (1,0,…,0). The simultaneous update is

    T' = T+c_k y,   c'_0 = c_0 x,   c'_i = c_i x + c_(i−1) y.

Conditioning on the new root proves this, including the carried T term. Three uses only T. For rare, a singleton or pair J gives an additional tilted sum T_J over the omitted states of prior times ∏_{j in J}q_j. Write o_i=y_i/x_i and t_i=∏_{j in J}θ_ji. Start u,v as sums of odds and squared odds, and total at one. After any touched subset has been processed, the summands are o_i t_i and their squares there, and the original odds and their squares elsewhere. Each inner decrement is nonnegative because t_i≤1. Each outer residual is a sum of the remaining transformed and untransformed terms. The total accumulates x_i+y_i t_i, equal to one for untouched roots. Thus

    e2 = (u²−v)/2 = Σ_{i<l} (o_i t_i)(o_l t_l),
    T_J = (∏ λ_j) [total − (∏ x_i)(1+u+e2)].

The bracket subtracts the tilted retained terms from the full tilted total. It is nonnegative. T, T−T_j and T−T_j−T_l+T_{j,l} are omitted prior mass intersected with zero, one or two positive findings. Each dominates the true omitted evidence mass. The intermediate two-subtraction expression may be negative and R2:392 keeps it signed until the final addition. This explains every projection in R2:361–396 and R3:66–73,187–191.

Directed endpoint addition, crossed subtraction, nonnegative multiplication and crossed division by intervals with positive lower bound preserve containment by monotonicity. Intersecting an interval with the nonnegative half-line is safe at the proved targets. In particular no negative upper-endpoint exception occurs. An input used twice may widen the box but does not lose enclosure. These observations give an induction in the ideal unbounded-exponent arithmetic of [the range lemma](RANGE.md). Its operation-by-operation bounds then transfer the result unchanged to the qualified finite environment.

Let C be the minimum of the exact candidate caps, and c the selected computed upper endpoint. Then c≥C≥P(ℰ,A_k complement). For 0≤n'≤t≤c, the actual marginal (N+n')/(Z+t) is bounded below by N/(Z+c) and above by (N+c)/(Z+c), since N≤Z. This remains true without independence of numerator and denominator errors. The code rounds the lower quotient with an upper denominator and the upper quotient with a lower denominator. The upper clip at one is safe. This proves soundness independently of the width test.

## 4. Range and positivity

[RANGE.md](RANGE.md) proves the full induction. A p-bit signed operand of magnitude ≥2^−L lies on the lattice of step 2^(−L−291) at p≤292. Repeating the lattice bound on each rounded pair costs at most 292 lower exponent positions **per cancellation**. The resulting lower indices for u and v are at most 366+292i after i updates. Current has at most 2351+292i. The later square, differences, signed pair combination, removed-finding division, publication ratios and grid scaling are all included. Every nonzero endpoint and pre-rounding result in the numerical path has magnitude in [2^−80000,2^1200]. This replaces the unsupported historical floor. The tighter historical assertion is unnecessary and left undecided.

Computed lower endpoints of x_i are ≥1/2 and of every success ≥1/8 by dyadic comparison under directed rounding. The empty-state lower mass alone gives Z_lo≥2^−512. Both final denominators include at least that value. Exact zero, including a signed zero, is allowed elsewhere. Serialization of rare's tiny diagnostics has the stronger independent 2^−557 floor from an omitted three-root event. No exponent or decimal range limit is approached. The next sections sharpen the Z floor for width.

## 5. Error calculus

Let η=2^(1−p)≤2^−255. A nonzero in-range directed basic result differs from the exact operation on its represented inputs by at most η times its magnitude, by the binary spacing within its binade. Exact zero stays zero. The following bounds apply to **either endpoint**, relative to its mathematical target. They do not require independent roundoff or identical evaluation orders.

Use a multiplicative cost m if the endpoint of a positive target a lies in

    a(1−η)^m ≤ endpoint ≤ a(1−η)^(−m).

For this calculation a zero with cost m must be represented exactly. A conversion costs one. An exact representable input costs zero. For a product or quotient, add both costs and one for rounding. Reciprocal exchanges the two factors of the symmetric bound. For a nonnegative sum take the maximum of the operand costs and add one, by a weighted average. Hence a positive accumulation of l terms costs at most the largest input cost plus l. Carrying a zero term is harmless. For mη≤1/4, Bernoulli gives (1−η)^m≥1−mη and the reciprocal is ≤1+2mη. Conversely a relative error ≤dη embeds in cost 2d when 2dη≤1/4. Indeed (1−η)^(−2d)≥1+2dη, whose reciprocal is ≤1−dη for dη≤1/2. All used indices are below 2^30.

For cancellation let A,B denote absolute error bounds in units of η. Addition or subtraction costs A+B plus a bound on the magnitude of the unrounded expression on the represented inputs. Use 4 for two exact operands of magnitude ≤1 with endpoint errors below one unit of absolute value. Use 8 where one term or a partial result can be larger, as specified below. An exact nonnegative target cannot get farther away when a negative lower endpoint is replaced by zero. For products use

    |a'b'−ab| ≤ |a'| |b'−b| + |b| |a'−a|

before rounding, for any chosen endpoints a',b'. The very small error premise in these local estimates is inductive. All previously assigned absolute coefficients are at most 2^30, so even at the weakest p their errors are at most 2^−225. The positive-cost lemma is only used for a strictly positive target or a structurally exact zero. All other differences use the absolute argument.

## 6. The six loop bounds

### 6.1 Inputs, products and successes

R2:293–329 and R3:120–155. Each x,y, leak and individual inhibition costs one. Each odds ratio costs three. Multiplying an inhibition once into a row starting at one costs at most two. Failure starts at the leak and multiplies at most three such coefficients, so its cost is ≤1+3(2+1)=10. Its absolute error is ≤20η. Subtraction from one adds at most 2η and the success is ≥1/8, giving relative error ≤176η≤256η and cost ≤512. The baseline is an exact dyadic power of two, as is its product at every stage. It is permissible to budget one per product step anyway. The inactive prior product costs ≤2R≤256. Exact prior odds have sum less than one since driver contribution is ≤2/15 and ordinary contribution is ≤4μ/3. Their squares also sum to less than one.

### 6.2 Retained and removed-finding masses

R2:331–358,404–414 and R3:157–184,199–209. A state starts from the inactive prior and adds up to three odds multiplications, so the prior costs ≤256+3·4=268. The baseline likelihood product starts with cost ≤128. An affected finding costs one division by its exact baseline and one multiplication by a success of cost ≤512. At most 128 replacements occur regardless of overlap. Multiplying by the state prior costs one more. Recomputing and dividing by a changed success for removal adds ≤513. Thus both mass types cost at most

    268 + 128 + 128(512+2) + 1 + 513 = 66702 < 2^17.

Their relative errors are ≤2^18 η. Baseline division in fact rescales exactly. The proof allows the extra rounding.

### 6.3 Positive accumulation

R2:352–358,408–409 and R3:178–184,203–204. Every sum for Z, a requested root, touched joint mass or positive removed mass starts at zero. A retained state appears at most once per sum, since touched IDs form a set. There are at most K3=349633 states. Each partial sum of exact terms is ≤1, including the sum with a finding removed, by domination by the state priors. The cost is ≤2^17+349633=480705<2^19. Absolute error is therefore ≤2^20 η. Empty sums are exact.

### 6.4 Prior tail, tilted tails and cap

R2:295–298,361–396, R3:66–73,187–191. Each bin starts exact and one step takes at most a conversion, multiplication and addition along any dependency path. The simultaneous recurrence of §3 has cost ≤3i after i roots, even in the absorbing bin. At 128 roots the prior tail has absolute error ≤768η. In particular the prior upper endpoint alone already suffices to control the selected upper cap from above.

For completeness, here is a bound on every tilted transform. All numerical error coefficients in the rest of this subsection multiply η.

1. The initial u,v have cost ≤2·3+1+128=135. Partial exact sums are ≤1. The product t_i takes at most two row-coefficient multiplications and costs ≤6. Changed odds cost ≤10 and their squares ≤21. Hence the initial sums and individual terms in each decrement have absolute error ≤512. Each inner decrement has error ≤2·512+4≤2^11. Each outer subtraction adds at most that and 4. The exact partial sums stay between zero and one by §3. From initial error 512 the bound after i updates is 512+i(2^11+4), ≤263168<2^19 at depth 128. This charges every use of the old interval, including the possibility of a clipped lower residual.
2. The total product starts from one. The term y_i t_i costs ≤8, addition of x_i costs ≤9, and multiplication into total adds ≤10 per root. Thus total has cost ≤1280 and absolute error ≤2560. The product of at most two leaks costs ≤4 using the generic rule. In fact each leak is exactly dyadic and each of their products has at most six significant bits, so its value is exact. Exactness gives zero error, so the allowance of 6 absolute units below is conservative.
3. Squaring u gives error ≤3·2^19+4≤2^21, since the implemented u is ≤2 and the exact one ≤1. Subtracting v and scaling by the exact half gives e2 error ≤2^21+2^19+4≤2^22. Here the bound 4 on the unrounded difference holds since the represented square differs from a number ≤1 by at most 2^21η. Exact binary halving has no rounding loss. Both additions forming 1+u+e2 together give error ≤2^22+2^19+8≤2^23. Each unrounded sum is below 4 because u≤1 and e2≤1/2 in exact arithmetic.
4. The inactive product has error ≤512, its endpoint is ≤2 and the exact bracket is ≤3. The tilted retained contribution has error ≤2·2^23+3·512+8≤2^25. The exact contribution is ≤1 since it is a nonnegative part of total. Subtract from total, clip and multiply by the leak product, whose endpoints are ≤1. The error is bounded by 2^25+2560+8+2·6+8≤2^26. The factors and difference have exact magnitude ≤1, which justifies the rounding allowances.
5. Forming one cap candidate uses the count tail, at most three tilted terms and at most three further signed additions or subtractions. Exact raw intermediate magnitude is bounded by 3 from the triangle inequality. Thus error is ≤768+3·2^26+3·8≤2^28. This is a per-candidate error. All J=M(M+1)/2 transforms begin independently from the same initialization. The final selection is a minimum of upper endpoints. If candidate i has exact value b_i and upper bound b_i+δ_i with 0≤δ_i≤2^28η, choosing the exact minimizer for comparison gives

       0 ≤ c−min_i b_i ≤ max_i δ_i.

   No J multiplier or independence argument is needed. This also covers equal caps. The box [0,c] is an enclosure for omitted evidence, with intentional truncation uncertainty. Its lower endpoint need not approximate C.

### 6.5 Removed-finding recovery

R2:399–419 and R3:194–214. The two sums in Z−masses each have error ≤2^20η. Their difference is nonnegative in exact arithmetic. Charge 4η for subtraction, clip, and divide by the exact baseline, a binary rescaling by at most eight. Add the touched positive sum with error ≤2^20η. Exact removed total H_j≤1. Therefore the error coefficient is at most

    8(2·2^20+4) + 2^20 + 4 = 17825828 < 2^25.

This estimate remains absolute even if nearly the entire sum is removed. The difference is never used as a divisor.

### 6.6 Prefix adjustments and gate numerators

R2:420–436 and R3:215–231. Each adjustment starts at cost ≤2^17. At step i its cost is at most 2^17+2i since each update multiplies by a newly converted inhibition. In 1−θ the absolute error is ≤4η and the target ≥1/4, giving relative error ≤16η and cost ≤32. Each decrease starts at zero and sums at most h3=8129 old-adjustment products. By the exact invariant the sum is ≤1. Its cost is bounded by

    2^17 + 2·128 + 32 + 1 + 8129 = 139490 < 2^18.

The absolute decrease error is ≤2^19η. There are at most 128 decreases, each recomputed, even though there can be 128·8129 indexed visits. All indexed operations have been charged inside the positive sum or its input paths. A step uses the **old** adjustment for the decrease. Its update never depends on current. The interval for current starts with the H_j error and after i steps has error coefficient ≤2^25+i(2^19+4). This is below 2^27 throughout. The forced factor is exactly one, so the last subtraction gives gate error ≤(2^27+2^25+4)η<2^28η. Reusing H_j on both sides has been charged as two operand errors. Extracting a gate does not alter the next recurrence.

### Comparison with the historical table

| Quantity | FM36 multiplier of η | Re-derived upper multiplier of η | Metric |
|---|---:|---:|---|
| Input stage including inactive product and changed success | 2^16 | 2^10 | Relative on positive terms |
| Retained and removed masses | 2^20 | 2^18 | Relative |
| Z and positive sums | 2^24 | 2^20 | Absolute |
| Count tail, tilted tail and selected cap | 2^30 | 2^28 | Absolute to their respective exact targets |
| H_j | 2^32 | 2^25 | Absolute |
| Prefix and gate recovery | 2^56 | 2^28 | Absolute |

The error bounds refer to the mathematical operation targets, not to the distance between a truncation cap and the omitted evidence itself. The displayed derivation establishes these bounds afresh. [bounds.py](../../research/promedas37/bounds.py) checks the integer and rational inequalities, including the worst precision floor. Its [receipt](receipts_v2/03-bounds/stdout.log) records the comparisons.

## 7. A priori retained mass and tail

Let d be the driver count, and L the ordinary active count. For t≥1, the event L≥t implies binom(L,t)≥1. Independence and expansion of μ^t imply

    P(L≥t) ≤ E binom(L,t) = Σ_{|I|=t} ∏_{i∈I} y_i ≤ μ^t/t!.

Repeated-index terms in the expansion are nonnegative. Each unordered distinct-index set occurs t! times. By a union bound P(L=0)≥1−μ. Conditioning on the driver count therefore gives

    C ≤ T ≤ U = Σ_{a=0}^d binom(d,a) h^a (1−h)^(d−a) μ^(k+1−a)/(k+1−a)!.

Because k≥d, all drivers active and no ordinary root active is a retained event. Conditional failures are b_j=λ_j times the product of connected driver inhibitions. In A/B/C each b_j≤7/(128M), including C where no single driver need cover all findings. Thus ∏(1−b_j)≥1−Σ b_j≥121/128. In D each success is at least 121/128, giving the weaker product floor (121/128)^M. In all cases

    Z ≥ z = h^d (1−μ) times the respective support floor > 2^−16.

For D the smallest floor is (3/64)(121/128)^128. Equivalently 3072·121^128 > 128^128, checked by exact arithmetic. The same witness works for both k. In particular positive Z is uniform despite small individual assignment likelihoods. Using actual source-specific support products can strengthen z without using any output.

## 8. Normalization, complements and returned width

R2:441–495 and R3:236–289. Write e=2^30η. The preceding bounds give |N_endpoint−N|, |Z_endpoint−Z| and |c−C| ≤e. Put D₀=Z+C. The exact comparison numerators are a=N or a=N+C, both ≤D₀. The code forms d_lo=down(Z_lo+c) and d_hi=up(Z_hi+c). Each has error ≤2e+4η≤3e. By monotonicity, d_lo≥Z_lo≥z−e>2^−17 and d_hi≥d_lo. The lower numerator is N_lo. The upward addition for the upper numerator gives error ≤2e+4η≤3e. In both cases the unrounded division satisfies

    |a'/d' − a/D₀| ≤ (|a'−a| + (a/D₀)|d'−D₀|)/d'
                     ≤ 6e·2^17.

Thus either unrounded quotient is below 2, so each directed division adds at most 2η. Clipping the upper at one cannot increase error from the exact upper ratio. The ideal span is C/(Z+C), increasing in C and decreasing in Z. Its additional span before grid rounding is at most

    2(6e·2^17 + 2η) ≤ 2^52 η ≤ 2^96 η ≤ 2^120 η.

The integer grid exponent is max(40,bit_length(200)+2)=40. Scaling by 2^40 is exact by the range lemma. Applying floor and ceil and dividing in exact Fractions expands the total width by at most 2^−39. Complementing to [1−hi,1−lo] is exact and preserves width. The exact midpoint then has error at most half of that width. Hence a sufficient test, applied before any invocation, is

    U/(z+U) + 2^120 · 2^(1−p) + 2^−39 < 1/100.

This is the prospective checker test. The derivation also justifies the smaller historical 2^96 multiplier, including the selected-cap perturbation. The first table uses the larger allowance. No post-run Z, width, cap choice or oracle appears in the test. Finishing the two normalizer multiplications and the addition of [0,c] preserves containment. The original root-evidence multiplier is one.

## 9. Admission and what follows

The work lemma in [COST.md](COST.md) proves PF>B and P2+P3≤B for every support here. The original planner therefore cannot reserve signed findings on these inputs. It reserves rare if W2 fits, and appends three if W3 also fits. In the automatic portfolio an unsuccessful rare calculation is fully included. Every requested chain shares prefix recovery, while the evidence and normalizer remain global. The exact uninterrupted cost identities in that proof describe what changes with scope.

Conditional on the problem being correctly bound, the relevant actions being admitted and reached with the stated contexts, real allocations and ordinary callbacks succeeding, and no deadline or external interruption, the finite loops terminate within the quotes. No interval precondition, range exception, unproved zero branch or visit guard can stop them. A completes in rare. For B/C, if rare has not already completed, an admitted three action completes every requested coordinate. Earlier checked rows survive and the true distribution is feasible in their joint interval box. A retained earlier row may be wider than the bound for the subsequent action, while still satisfying epsilon. The table bounds the indicated action's own rows.

R128 three is excluded at the prescribed densities even at the maximum 2 GiB projected workspace. The B/C numerical inequality at that size describes arithmetic headroom only. The automatic public path also requires the planning, transport, peak-worker, physical and clock conditions in COST §5. Its published successes and timeouts are observations in a different layer of the claim. Neither endpoint ceilings nor workspace estimates establish actual wall time or allocator usage. There is no result here for unbounded sizes, arbitrary scalar sets, repeated roots, signed expansion errors, unrelated dense graphs or universal quadratic bit complexity.
