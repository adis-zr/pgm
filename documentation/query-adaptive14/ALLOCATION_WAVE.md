# Prospective structural compute-share allocation

This is a separate, unreleased development change to automatic policy version
`structural-portfolio-9`. It follows the frozen deadline-envelope wave
(`95d6d80`); it is not part of that source or its active controls. No timed
historical recovery is claimed by this change. Qualification and any scored
comparison must identify their exact source commit.

## Rule and scope

At the controller's existing dispatch sample, let `R` be time remaining before
the API work deadline and `f` the existing structural allowance fraction. The
automatic policy interprets `q = f R` as a desired compute window. An attempt
with wall allowance `x` still owns two distinct return reserves:
`r(t) = min(0.15, max(0,t)/10)` and `g(x) = x-r(x)-r(x-r(x))`.

The helper uses the exact algebraic inverse, without a search, calibrated rate,
case identity or measured outcome:

| Desired compute `q` | Required attempt allowance `h(q)` |
| --- | --- |
| `0 <= q <= 243/200` | `100 q / 81` |
| `243/200 <= q <= 27/20` | `10 q / 9 + 3/20` |
| `q >= 27/20` | `q + 3/10` |

The allocation is `x = min(R,h(q))`. Full-remaining choices (`f=1`) remain
capped at `R`. The controller freezes attempt return `A`, worker return `W`
and cooperative compute `C` once; setup and launch never re-anchor them. The
same helper prices preliminary automatic native and projected-stream work.
Represented timestamps are bounded by the owning deadline and checked for
ordering. At most one outward duration correction and one outward absolute
timestamp correction address roundoff. Adjacent timestamps can still produce
the same compute deadline. The desired share is a scheduling target, so such
a shortfall is recorded and the actual envelope is priced; it does not refuse
useful work or justify another extension. Tests cover inverse boundaries and
their representable neighbors.

Only automatic structural allocation changes. Frozen reference policies,
nonstructural schedules, candidate ordering, risk shares, work rates, support
scout limits, source-DAG eligibility and the optional-incumbent admission guard
retain their existing rules. Native admission at launch and execution still
uses the unchanged absolute `C` minus current time. Incomplete proofs still
refuse; a complete verified result can use its separately owned `W` interval.
The supervisor, parent attempt, API and CLI retain their hard return guards.

## Explicit opportunity cost

The extra possible wall charge over the previous `f R` attempt is between zero
and 0.3 seconds in exact real arithmetic. Represented absolute timestamps and
the bounded outward corrections can add roundoff; the diagnostic names this
as a real-arithmetic bound and separately records the actual extra allowance.
For an uncapped short quarter-share choice,
the attempt can consume `25 R / 81` rather than `R/4`. Later choices can then
have only `56 R / 81` rather than `3 R / 4`. An early refusal still returns
immediately. Admission diagnostics record the requested compute share,
effective compute window, previous wall share, additional wall allowance and
minimum downstream remainder if the allocation is exhausted.

This is a scheduling tradeoff, not removal of duplicate costs. Startup,
parsing, planning and computation remain charged inside `C`; work-unit rates
do not predict all those costs. A gain in an early structural attempt can cost
a later block, quotient or response attempt its previously completed prefix.
There is no instancewise coverage guarantee or claim that named historical
failures are repaired.

## Deterministic controls and subsequent evidence

The new allocation tests compare all algebraic branches against an independent
rational reference, including invalid values, zero, tiny durations, both
breakpoint neighbors, late absolute clocks, monotonicity and capped full-share
behavior. Controlled-clock integration checks policy price, controller packet,
runtime launch and worker compute/return timestamps together. Setup remains
charged, expiration launches nothing, early refusal leaves immediate downstream
work, and consuming the enlarged allowance exposes its reduced downstream
opportunity. Valid tiny certificates exercise both the structural benefit and
the downstream tradeoff without changing numerical tolerance or work rates.

The pre-existing deadline, publication, ownership, first-passing-row and fixed
risk controls remain applicable. The author of this change has not executed
tests, imports, builds or numerical probes while the independent frozen wave
is running. Root-supervised qualification and a declared, source-bound
comparison are required before adopting this scheduling hypothesis. Final
external and dense/libDAI campaigns remain necessary for the combined result.
