# Promedas 30: first constructive quadratic-work experiment

Starting source: `892a27edb4f3306c66e4952bc9c1ee40a37899af`.
Accepted runtime remains the Round27 main runtime. This round develops and
qualifies a research candidate; production selection changes require evidence
that the candidate is useful and a separately justified complete-path price.

## Goal and limits fixed before implementation

The goal is certified inference with an end-to-end quadratic work ceiling on a
substantive, growing Promedas regime, retaining the accepted easy-case behavior.
It is NOT a promise that every parameterization of the noisy-OR family admits
polynomial conditional inference. A finite curve cannot prove an asymptotic
bound. Numerical-kernel bounds, whole-process observations, and coverage are
separate claims. A refusal is never a cheap completion.

This first candidate sums assignments with at most two active, nondeterministic
independent roots. It bounds all omitted mass, including explanations with more
causes; rarity of the prior is never treated as rarity of the posterior. The
tail bound may use any singleton or pair of positive findings. It uses no model
names, learned constants, pilots, sampling, or confidence expenditure.

All original root and accumulator queries are supported. Global evidence and
positive mass remain mandatory. Prefix recovery is compiled once and shared.
The proposed quadratic mechanism is sparse updates: each cause participates in
only O(R) retained assignments, so an incidence or requested prefix step is
visited O(R) times, rather than every assignment scanning every source factor.

The theorem must name its arithmetic model and expose precision. The previous
VM and LLVM IR counters remain different units. No conversion between them is
fitted. A numerical-operation theorem alone does not close the end-to-end goal.

## Pre-implementation exploration disclosed

Two floating-point property probes were run on all 28 exposed original models.
Their records are `property_census.json` and `rare_cause_probe.json`. These are
diagnostics, not certificates or held-out evidence. The second probe suggests
9/28 cases might pass epsilon .005 after a pair-of-findings tail bound; it also
shows severe failures on the others. No original model is dropped from the
qualification panel because of that result.

## Frozen qualification

* Every original model: singleton and all-query candidate runs, checked against
  the existing independently certified original-model references. Reuse the
  unchanged Round28/29 baseline records with their identities.
* Controlled dense noisy-OR sequence: R=8,16,24,32,48,64 independent roots and
  m=R findings. One broadly effective cause has prior 1/16 and inhibition zero;
  other priors are 1/(64R); remaining inhibitions are deterministically selected
  from 1/4,1/2,3/4 by a fixed index hash. Leak failure is 3/4. All causes connect
  to all findings; graph size, overlap, and finding count grow together.
  This is a synthetic mechanism test, not an unseen real-data claim.
* Hidden-difficulty controls use the same graph and queries while increasing
  ordinary-cause priors by factors 1,4,16. No certificate is waived.
* Negative controls require three distinct causes, include impossible evidence,
  deterministic and observed roots, repeated roots in a chain, zero factors,
  empty questions, interrupted work, altered schedules and precision failures.
* Small models: independent full original-variable enumeration; larger controls:
  exact existing signed evidence where affordable. A separate straightforward
  root-assignment oracle checks the optimized recovery formulas.
* Compare libDAI JTREE/BP on the new sequence using the unchanged qualified
  observer binaries. Preserve inaccurate/refused/censored results explicitly.
* Run the repository regression suite and historical controls. The public
  runtime must remain byte-identical unless a later explicit implementation
  amendment and qualification justify promotion.

## Acceptance and closeout

The candidate is qualified only if all published intervals enclose independent
truth, requested point error is certified, positive mass survives empty queries,
work counts obey the predeclared schedule bound, and interruption/refusal cannot
publish unchecked answers. The model, query, precision and plan identities must
be reproducible.

The overall milestone remains open unless the quadratic end-to-end bound and
meaningful growing real-family coverage are both established. Report separately
the theorem proved, empirical coverage, baseline separation, integration state,
and the exact remaining obstruction. No threshold or model selection is changed
to make the candidate appear successful.
