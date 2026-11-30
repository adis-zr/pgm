# Prospective statistical performance protocol

This round evaluates the already implemented query-aware candidate against
published main. It changes no inference algorithm, planner rate or dispatch.
The old frozen HOLD decisions remain historical facts. The statistical decision
below concerns performance on these fixed exposed benchmark contracts on this
host and build. It does not certify an answer, establish unseen-model
generalization, clear platform qualification, or authorize integration.

## Design and estimand

There are eight paired repetitions for each of 61 all-marginal tasks, 60 query
contracts and 10 former holdout contracts. A pair uses the same task and seed in
both arms. Each task/profile/repetition has an independently derived seed; each
cell runs serially in a fresh process. Pair order is randomized and arm order
balanced prospectively. Two repeats of each libDAI comparator provide separate
descriptive comparisons. Eight prespecified full-suite tasks have eight A/A
pairs for noise and order diagnostics. The declared matrix is 2,748 cells:
2,096 primary PGM cells, 524 libDAI cells and 128 A/A cells.

The two primary panels have 488 and 480 pairs. Each contract has equal weight
within its panel; a model with more coordinates does not receive more weight.
The 50 strict-subset query contracts provide 400 benefit-test pairs. The former
holdout's 80 pairs are reported separately and are not an unseen test. Validity
requirements apply to every cell, including these descriptive cohorts.

The estimand for a panel is the equally weighted mean expected candidate-minus-
baseline metric over its fixed contracts and the declared execution procedure.
The confidence calculation assumes independent paired replications; the
distributions and their means may differ between contracts. This is a
conditional finite-panel claim, not a population-of-models claim. Six question
profiles on one model are fixed contracts, not six independent sampled models.

Independent seeds do not prove independent operating-system noise. Randomized
serial execution and A/A diagnostics reduce confounding and expose large order
effects or drift, but cannot prove the assumption. Any such diagnostic finding
is reported alongside the inference. No A/A result changes the sample count,
confidence allocation or margins. There is no outcome-dependent stopping,
selective replacement of a cell, or retrospective margin adjustment.

## Metrics and censoring

Each metric is bounded in [0,1]. Each paired difference D is positive when the
candidate is better and lies in [-1,1]. The four primary metrics are:

1. Complete valid requested answer within the outer contract, an indicator.
2. Certified requested-coordinate fraction, normalized within each contract.
3. Fully certified requested-variable fraction, normalized within each contract.
4. Time utility: baseline capped normalized time minus candidate capped
   normalized time. The capped normalized time is end-to-end wall / outer
   deadline for a valid complete answer, and 1 for every incomplete answer.

Thus an early refusal is not rewarded as a fast answer. Successful-only latency
ratios and actual consumed resource costs remain useful descriptive outputs,
but do not replace the capped-time primary comparison. Partial output counts
include only accepted, timely, valid publications. Per-task losses, coverage
distributions and completion frequencies remain visible even if aggregate
noninferiority passes; this experiment cannot prove per-task noninferiority
with eight repeats.

## Bounded paired confidence intervals

The implementation is `benchmarks/external/performance_statistics9.py` and uses
the standard Chernoff method for bounded observations. For each pair set
G = max(D,0) and L = max(-D,0). The target mean difference is E[G] - E[L].

For independent Y_i in [0,1] with means mu_i, convexity gives, for any real lambda,

    E exp(lambda Y_i) <= 1 - mu_i + mu_i exp(lambda).

Independence and concavity of log give

    E exp(lambda sum Y_i)
      <= product_i [1 - mu_i + mu_i exp(lambda)]
      <= [1 - mu_bar + mu_bar exp(lambda)] ** N.

Chernoff optimization yields the Bernoulli-KL tail bound

    P(mean(Y) >= y) <= exp(-N kl(y || mu_bar)),  y > mu_bar,

and the corresponding lower-tail inequality. Here
kl(x||p) = x log(x/p) + (1-x) log((1-x)/(1-p)), with its continuous endpoint
conventions. Identical distributions are not required. Invert
N kl(observed_mean || p) = log(1/tail_alpha) on each side of the observed mean.
The endpoints give one-sided bounds at tail_alpha each. For an observed zero,
the upper bound is 1 - tail_alpha**(1/N), not zero.

For two-sided inference, four one-sided allocations give gain lower/upper and
loss lower/upper. The difference interval is

    [gain_lower - loss_upper, gain_upper - loss_lower].

For a one-sided benefit test only gain_lower and loss_upper are allocated.
The module returns no unallocated opposite endpoints. Means are accumulated
as exact fractions of the supplied binary64 values; KL inversion uses
90-digit decimal arithmetic and bracketing. Conversion and subtraction round
outwards with `nextafter`. This is a conservative numerical implementation of
a statistical benchmark bound, not a replacement for exact-rational inference
certificate checking. Nonfinite or out-of-range values are rejected. The keyed
pair helper rejects missing and extra arm identifiers rather than zipping or
truncating unmatched inputs.

## Frozen decisions and multiplicity

There are eight noninferiority hypotheses: the four metrics in each of the two
primary panels. Completion and coverage margins are -0.02 absolute fraction;
the time-utility margin is -0.05 of the outer budget. Each uses a two-sided
interval with hypothesis alpha 0.00375, split into four tails of 0.0009375.
These eight intervals consume at most 0.03 family error probability.

There are two alternative benefit tests on the 400 strict-subset query pairs.
Completion requires an observed gain of at least 0.02 and a strictly positive
lower bound. Time utility requires an observed gain of at least 0.05 and a
strictly positive lower bound. Each uses a one-sided hypothesis alpha 0.01,
split into two tails of 0.005. Either benefit suffices. Their union consumes
at most 0.02 family error probability. Bonferroni therefore bounds the error
probability of the combined collection by 0.05 without requiring independence
between metrics or hypotheses.

- PASS: every noninferiority lower bound is at least its margin, and at least
  one benefit meets both its positive-bound and material-point conditions.
- DEGRADED: at least one noninferiority upper bound is strictly below its margin.
- INCONCLUSIVE: neither of the preceding decisions is supported.

The boundary comparisons above are used literally; no post-run tolerance is
introduced. Hard validity and complete-matrix gates are checked separately and
can block an otherwise favorable statistical outcome. A PASS has no implication
for the unresolved Mac qualification or the prior frozen HOLDs.

This conservative procedure may be underpowered. With 480 zero paired
differences, the two-sided bound is approximately +/-0.01442, so perfect ties
can establish 2-point noninferiority without pretending uncertainty is zero.
One isolated completion loss among 488 pairs with no compensating gains gives
INCONCLUSIVE under the declared allocation, not a proven degradation. Eight
repeats cannot reliably identify small task-specific effects. An inconclusive
result stays inconclusive; it does not release another round of samples.

## Primary references

- W. Hoeffding (1963), *Probability Inequalities for Sums of Bounded Random
  Variables*, Journal of the American Statistical Association 58(301), 13-30.
  https://doi.org/10.1080/01621459.1963.10500830. The MGF argument above supplies
  the particular heterogeneous bounded-observation calculation used here.
- T. Kalibera and R. Jones (2013), *Rigorous Benchmarking in Reasonable Time*,
  ISMM, 63-74. https://doi.org/10.1145/2464157.2464160; author manuscript:
  https://kar.kent.ac.uk/33611/45/p63-kaliber.pdf. This motivates repeated
  execution and explicit runtime uncertainty; this protocol does not claim to
  use that paper's different variance model or effect-size estimator.
