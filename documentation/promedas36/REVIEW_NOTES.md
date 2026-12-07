# FM36 post-freeze qualifications

This note is retrospective. It does not replace the frozen THEORY.md,
PREDICTIONS.json, generator, source inputs, launch order or first outcomes.

## Numerical argument: retain a qualified verdict

The exact retained-mass and heterogeneous-tail inequalities are established.
The finite-precision argument provides noncircular absolute-error majorants
and positive-divisor margins on the stated finite parameter range. However,
the frozen exponent paragraph's assertion that all nonzero subtraction paths
stay above 2^-2048 was not fully justified: a bound for one subtraction does
not by itself bound a recurrent subtraction path. In particular, the `u`/`v`
updates in `rare_causes.tilted_tail` and `current` updates in prefix recovery
need a source-level exponent induction, including rounded cancellation
residuals and the later products. A much wider range may suffice, but this
task does not certify a replacement bound from numerical observations.

Accordingly the numerical completion lemma is **QUALIFIED**, conditional on
closing that range obligation and reviewing the stated loop majorants. No
counterexample was found, and the completed public calls independently pass
the point-accuracy checks where references are sufficiently narrow. Neither
fact supplies the missing universal finite-domain proof. The prospective
labels claiming a fully proved finite numerical margin are retained as
overclaims and superseded by this qualification. The exact width inequalities,
source-derived action prices and workspace vetoes do not depend on that gap.

## Transport before inference

Five closed primary requests fail before a backend worker starts:
A096-ALL, B096-ALL, D096-ALL, A128-ALL and B128-ALL. The runtime file-transports
large execution plans, but appends explicit queries as one `--queries`
argument (`src/pgm/runtime/attempts.py`, lines 317–328 at the pinned base).
The smallest failing frozen request is A096-ALL: 18,432 coordinates and
163,688 bytes including NUL. An OS-only probe accepts a 131,072-byte argument
including NUL and rejects 131,073 bytes with E2BIG. The bound is per argument,
not the larger total `SC_ARG_MAX`. No inference was performed by that probe.

The source/property diagnostic predicts the same transport problem for
C128-ALL and D128-ALL, but these requests were not launched. Do not count
them as observed failures. Do not replace explicit ALL with `queries=None`:
that would change the frozen public request and conceal the exposed defect.

## Campaign interruption

The original execution session became unavailable while B128-FOCUSED was
running. Its original START/SPAWNED journals survive, but there is no result
or terminal cleanup receipt. The execution context changed; the cause of
session loss is not established. A later process listing belongs to a
different isolated execution namespace and cannot prove former ownership
closure. No receipt has been synthesized and no actual time has been imputed.

The frozen harness requires ownership closure before another ordinary launch.
Therefore this campaign stopped: 27 ordinary launches have complete receipts,
one is interrupted, four primary and all 12 comparison rows are unrun.
B128-FOCUSED was not repeated. Its full 122-second reservation remains held;
verified closed ordinary time is 667.0915274319996 seconds. Actual total owned
time and whole-campaign cleanup compliance remain unknown. This is an
execution-evidence limitation, not an algorithmic refusal or exhausted budget.

The separate frozen reference pass completed all 16 model jobs in
17.728096666993224 owned seconds, with checked terminal closure for every job.
This does not retrospectively close the lost ordinary process tree. The
reference inputs, formulas and per-model 110-second cap were unchanged.

## Measurement interpretation

C096-ALL returned DEADLINE with no published coordinates; its checked fallback
checkpoint does not contain a numerical-work ledger. Directed work is unknown,
not the reserved quote. D096-FOCUSED completed both numerical methods without
a narrow enough certificate; subsequent alternatives spent the rest of the
request and the final public outcome was BACKEND_EXIT. Its Promedas endpoint
ledger is available and counted; other backend counters remain separate.

For closed transport failures, zero numerical endpoint work is established by
the no-supervisor/no-worker launch records. It is not an imputation for a killed
or unrun case. Public results do not expose the private normalizer/tail numbers;
the report uses labelled source bounds and independent reference mass bounds.

No full campaign, comparison, general-family or public-completion qualification
is claimed. The observed core A transport failures alone refute FM36's positive
target even without the interrupted tail of the campaign.
