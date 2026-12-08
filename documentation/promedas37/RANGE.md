# Exponent safety of the two retained routes

This is the range lemma used by [THEORY.md](THEORY.md). All line numbers refer
to `src/pgm/algorithms/promedas/` at `a5323f9`. Write R2 for
`rare_causes.py` and R3 for `three.py`. In each case the bound includes the
operands, exact result before final rounding and stored result of every
indicated numerical endpoint operation. It covers execution prefixes as well
as completed calls. No observed exponent is a premise.

**Result.** On the stated finite domain, every such nonzero magnitude lies in
`[2^-80000, 2^1200]`. This deliberately loose envelope replaces the unsupported
`2^-2048` lower bound. It neither needs nor disproves that tighter bound.
The arithmetic environment in THEORY accommodates this envelope with spare
exponent positions on both sides. In the MPFR convention the exponent of a
nonzero x is `floor(log2(abs(x))) + 1`. No claim extends to a context whose
range, traps or arithmetic semantics differ from the qualified assumptions.

## A range induction independent of forward error

Work first in an ideal execution with the same precision and rounding, and
unbounded binary exponent. R2:188–235 and R3:14–64 implement the operations.
This execution uses the directed arithmetic and conversion contract in THEORY.
Exact enclosure in this model follows by the algebra of the method. In
particular, every quantity projected onto the nonnegative half-line has a
nonnegative exact target. An upper endpoint below zero cannot occur there.
The bounds below then imply, by induction in execution order, that imposing the
qualified MPFR exponent limits leaves the results and comparisons unchanged.
There is no need to assume a relative error bound on a cancellation residual
to prove range safety.

Write `[L,A]` for zero **or** a signed magnitude between 2^-L and 2^A. Lower
indices apply to each nonzero endpoint separately. Zero includes either sign
of MPFR zero. For a divisor we separately prove strict positivity of the
lower endpoint. The following rules use representable powers of two and
monotonicity of directed rounding.

* Multiplication adds the two L indices and the two A indices. Division of x
  by positive y gives `[Lx+Ay, Ax+Ly]`. A zero numerator stays zero.
* Addition or subtraction of arbitrary signs has A at most
  `max(Ax,Ay)+1`. For nonnegative addition, L is at most `max(Lx,Ly)`,
  since a nonzero sum dominates a nonzero summand. For cancellation use
  `max(Lx,Ly)+292`. Indeed, every nonzero binary operand of at most 292
  significant bits and magnitude at least 2^-L is an integer multiple of
  `2^(-L-291)`. Zero is also a multiple. The exact difference or signed
  sum is on this lattice, so a nonzero result is at least one lattice step
  in magnitude. Even the weaker displayed floor is preserved by rounding.
  **Reapply this rule to the new rounded operand on every iteration.**
  Clipping a negative lower endpoint to zero, or selecting an endpoint by
  min or max, does not worsen a common envelope.
* A nonnegative running sum from zero of at most 2^19 terms of size at most
  2^A has upper index A+20 at every partial sum. With
  `eta = 2^(1-p) <= 2^-255`, distributing each addition's rounding factor
  back onto the included terms costs at most
  `(1+eta)^(2^19) <= 1/(1-2^19 eta) < 2` by the binomial expansion.
  The same argument for at most 128 unit terms gives A = 8. This rule only
  uses rounding in the ideal model. No term count multiplies the lower
  index of a nonnegative sum.

## Source and retained states

Under the source restrictions, each of M chains contains distinct roots and
has length between 2 and R. This proof allows odd R, arbitrary legal
placements of drivers and permutations, and any legal requested prefix.
With E the total number of incidences, n = R+E, S = 11E-2R and
`S+2n+1 = 13E+1 <= 212993 < 2^18`. Hence
`256 <= p = 256+2 bit_length(S+2n+1) <= 292` (R2:161–165,180–185).
There are no root observations or deterministic roots. The exact constants
zero and one need only one significant bit, even if created at the inherited
precision. All other endpoint inputs use the per-plan contexts.

1. **Conversion and coefficients.** R2:43–118,204–209,270–321 and
   R3:96–147. Exact source fractions and table recognition precede MPFR.
   For any ordinary prior, `sum(weights) <= 4*127`, giving
   `p1 >= 1/(64*4*127) > 2^-15`. The same dyadic floor holds for drivers.
   Each p1 is at most 1/4 and p0 is at least 3/4, so their directed
   endpoints satisfy these bounds. Use the weaker floor 1/2 for p0.
   Each inhibition is in `[2^-11,3/4]`, each leak in `[1/2,7/8]`.
   Only these scalars, priors and the exact half are converted from rationals.
   The first-gate product in the original table is checked as a Fraction,
   never converted as a combined endpoint. Each coefficient starts from
   one and takes at most one inhibition. Odds lie between 2^-15 and one,
   with divisor lower endpoint at least 1/2. The all-inactive prior product
   has `[128,0]`. Root-evidence and forced-prefix constants stay one.
2. **Success and mass.** R2:314–359, R3:140–185. The baseline success is
   exactly 1/2, 1/4 or 1/8. A changed failure starts from the leak and
   includes at most three coefficients, hence has `[34,0]` and is at most
   7/8 even after upward rounding. Subtraction from one therefore gives
   **both** success endpoints in `[1/8,1]`. Every baseline and changed
   success divisor is strictly positive. No zero-likelihood branch is
   taken. The baseline product has `[384,0]`. At each of at most 128
   replacements division costs at most three upper bits and no lower bits,
   then multiplication costs at most three lower bits and no upper bits.
   Thus all intermediate products have `[768,384]`. The prior multiplies the inactive product by at most
   three odds, giving `[173,0]`. A state mass has
   `[941,384]`. In particular the empty state alone has computed lower
   endpoint at least `2^(-128-384) = 2^-512`.
3. **Accumulation.** The number of states is at most
   `1+128+8128+341376 = 349633 < 2^19`. Thus Z, requested root sums and
   touched masses have `[941,404]`. The computed Z lower endpoint stays at
   least 2^-512 by nonnegative addition. This crude floor is enough here.
   The width proof uses a much stronger source-derived normalizer bound.

## Prior and tilted tails

R2:361–367 and R3:66–73,187–191. After r prior updates each count bin and
the tail have `[15r,r]`. The initial tuple contains one and zeros. Each
step multiplies a previous bin by a probability with `[15,0]` and adds at
most two nonnegative terms, possibly carrying the previous tail unchanged
as one term. This proves the invariant for all r through 128. In particular
the prior tail has `[1920,128]`.

R2:294–298,368–395. Each singleton or pair starts a **fresh** transform.
The initial odds and squared-odds sums have `[30,8]`. Products of at most
two leak factors have `[2,0]`. For each touched root the local theta has
`[22,0]`, changed odds `[37,0]`, and their square `[74,0]`. Both inner
differences at lines 379–380 therefore have `[366,1]`, including the
unclipped lower endpoint. For each of u and v, after i outer subtractions
a common bound is

    L_i <= 366 + 292 i,    A_i <= 8 + i.

The base is the original sum. The update is
`L_(i+1) <= max(L_i,366)+292`,
`A_(i+1) <= max(A_i,1)+1`. This works for every order, including an
endpoint which becomes zero and participates in later updates. At i = 128
the bound is `[37742,136]`. Separately each factor of total is between 1/2
and 2 because of its p0 summand, so total stays in `[128,128]` (its
intermediate p1 times theta has `[37,0]`).

| R2 operation | L | A | Reason |
| --- | ---: | ---: | --- |
| 382, square u | 75484 | 272 | Double both indices |
| 382, subtract v and multiply by half | 75777 | 273 | Add 292 for cancellation and one lower bit for half |
| 383, add u, add one, multiply by prior0 | 75905 | 275 | Nonnegative additions, then 128 lower bits |
| 384, subtract from total and multiply by leak | 76199 | 276 | Add 292 and two lower bits |
| 388 or 392–393, candidate bound | 77075 | 279 | At most three signed combinations, including the final addition |

At lines 392–393 the intermediate raw interval can have either sign. Each
of the two subtractions and the following addition receives a full lattice
charge, before projection. The min loop only selects among candidates,
without feeding its value into a new subtraction. The selected cap has
`[77075,128]` since it is bounded above by the prior upper endpoint.
The same envelope includes the R3 prior cap.

## Removed findings and prefix recovery

R2:398–436 and R3:193–231 recompute success with the same at-most-three
coefficients. Dividing a state mass by this success costs at most three
upper bits and no lower bits, so the removed mass has `[941,387]` and
its positive sum `[941,407]`. The possibly cancelling Z minus touched
masses has `[1233,405]`, including its signed pre-clip endpoints.
Division by baseline success gives `[1233,408]`, then addition of the
positive sum gives H with `[1233,409]`.

An adjustment begins at a removed mass and takes at most 128 further
multiplications by inhibitions. After i multiplications its bound is
`[941+11i,387]`. One minus inhibition is between 1/4 and one by the
dyadic source bounds. A decrease term thus has `[2351,387]`, using
`941+11*128+2 = 2351`. Each decrease sums at most 8129 such terms
(the maximal root index list), so `[2351,407]` suffices. It is recomputed
from zero at each step. In contrast, current is carried forward. Starting
from H, the recurrence is

    L_(i+1) <= max(L_i,2351)+292,   A_(i+1) <= max(A_i,407)+1,
    L_i <= 2351+292 i,              A_i <= 409+i.

This gives `[39727,537]` through step 128. The forced-prefix multiplier
is one. The final H minus current, including a gate at any earlier step,
takes one more cancellation charge, yielding `[40019,538]`. A gate output
does not feed back into current or into another chain. These bounds do
not presume a lower bound on a true gate probability or on a residual.

## Normalization, publication and serialization

R2:437–494, R3:232–288. Each computed denominator adds a nonnegative cap
to Z and has a strictly positive lower bound of 2^-512 and upper bound 2^405. Both
numerators, including the optional addition of cap, have `[77075,539]`.
Consequently either division, even before upper clipping, has
`[77480,1051]`. Multiplication by `2^40` for epsilon 1/200 adds at most
40 upper bits and loses no lower bits. The enclosure also gives
`0 <= lo0 <= 1`, and the upper ratio is clipped at one. Therefore floor
and ceil yield integers in `[0,2^40]`. Zero is allowed. State complements,
midpoints and the width comparison are exact Fraction operations.
The final addition of the tail box and multiplications by the root-evidence
factor one have the same coarse upper and positive lower bounds as the
denominators.

One extra check is needed for R2:247–249,491–494. The very loose exponent
envelope for internal residuals would by itself be unsuitable for Python's
decimal integer conversion limit. The actual serialized prior-tail and
selected-cap upper endpoints dominate the true omitted evidence mass, by
the inclusion argument in THEORY. Choose any **exactly three** active
roots and all others inactive. This event with all successes alone has
probability at least `2^(-3*15-128-3*128) = 2^-557` and belongs to the
omitted region of R2. Hence all R2 normalizer and tail numbers serialized
as rational strings lie between 2^-557 and 2^405. With at most 292
significant bits their reduced denominators are at most `2^(557+291)`
and their positive numerators at most `2^(405+557+291)`. Even 1254 bits
require fewer than 400 decimal digits. R3 uses a signed integer mantissa
of at most 292 bits and a separate integer exponent (`findings.py:22–24`).
The answer grid is smaller still. This addresses decimal size separately
from exponent safety and from memory admission.
