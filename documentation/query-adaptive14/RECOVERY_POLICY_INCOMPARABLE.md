# Stop automatic recovery planning after an incomparable input property

The fixed `recovery-common-core-1` selector can choose conditional recovery
only when its positive-path operation counts are admissible. A completed
input validation that finds a zero mantissa makes those counts inadmissible;
the selector therefore retains the aligned incumbent irrespective of either
alternative's prospective score. Previously the automatic call nevertheless
constructed the shared alternative and inspected both complete work records.

`prepare_recovery` now has a private, strict Boolean
`automatic_policy_only=False`. Only `attempt_conditional` enables it, together
with its existing `bound_first=True`. Bound-first pricing alone does not enable
the shortcut. Default preparation, including explicit conditional and aligned
materialization on zero-containing inputs, keeps its previous capabilities.
Positive-input preparation is unchanged.

The shortcut is available only after the entire demanded input inventory has
been validated and hashed, the source/query/reduction and full-state demand
have been bound, and every source scope and factor occurrence has passed the
block provenance-partition checks. A zero found early never skips later
tables, bytes, shape/range checks or provenance checks. The unchanged shared
exponent-domain preflight and final plan-commit clock also remain. No sampled
absence, population assumption, rank inference or positive-mass claim enters
this decision. The property concerns the supplied, hash-bound mantissas.

In this mode a completed nonpositive input property skips `SharedBlock`
construction, shared work inspection and exact legacy work inspection. Both
exact inspection fields say `SKIPPED_POLICY_INCOMPARABLE`; both exact records
and decision scores remain null. No compiler failure, zero cost, replay
workspace or memory bound is invented. Existing lower-bound evidence remains
inapplicable under the false `operation_counts_admissible` flag. Shared
reservation/program fields remain zero/null because no shared owner exists.
The fixed diagnostic stays under its existing reservation.

The automatic caller materializes only a selected conditional alternative.
For the incomparable decision it closes the plan and returns no artifact.
The unchanged integrated incumbent path owns its dense allocation, actual
retained elimination, alignment/range checks, numerical widening, sampler,
full normalizer, positive-mass witness, simultaneous risk family and publication.
This shortcut does not supply an aligned artifact. Attempting to materialize
the policy-only plan explicitly still requires real replay workspace evidence
and fails closed when that evidence is absent. Public deadline/memory guards
and transactional rollback remain unchanged.

The saved wave-F OD24 examples contain three completed nonpositive plans per
repeat, each retaining the incumbent. This identifies three constructor calls
and six optional exact inspections that this policy mode can omit at the same
reached inputs. It does not measure the cost of those calls separately from
hashing, and does not establish an elapsed-time, coverage or memory-dominance
claim. The frozen I candidate is unchanged; this is a separate later change.

Controls cover actual skipped calls and null records, positive/default/private
capabilities, continued validation after an early zero, provenance and binding
failures, owner cleanup and unchanged local/global deadline semantics. A bound
integrated fixed-prefix control compares real proposal/RNG/response/certificate
state and independent rational truth while retaining the existing full-state
query and global-mass checks. These are controlled mechanism tests, not a claim
that the public automatic route reaches this representation on every model.
