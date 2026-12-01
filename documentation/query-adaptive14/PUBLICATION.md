# Validate the full answer; transport the requested answer

The numerical model, query fingerprint, original risk and positive-mass
obligations remain unchanged. A public query already determines which original
coordinates the controller can deliver. The worker now uses that same demand
when building its normal and late-suppression output payloads.

`normalize_result` first checks every raw backend coordinate against the full
original nonobserved inventory. It still rejects duplicate/out-of-domain rows,
unknown guarantee labels, malformed or invalid probability enclosures, nonzero
EXACT widths, infeasible full-state interval boxes and publications without a
global positive-mass witness. An epsilon-ineligible enclosure remains unknown.
Only after those checks does it select the requested nonobserved rows, preserving
their original order. Omitting a state never assigns it probability zero.

This is safe because a projection of an already validated full interval box is
consistent with that box when omitted states keep their original unconstrained
status in the public interface. The controller independently checks its final
requested box using the full original variable cardinalities. Neither check
requires emitting an explicit unknown row for every other original coordinate.
An unrequested invalid row cannot be concealed by projection because validation
precedes it. This pass keeps the full normalization computation; its measured
work reduction concerns transport and downstream handling, not factor removal.

Observed requested coordinates remain the controller's responsibility after
positive full-model mass is established. Empty and observed-only queries still
execute the model-wide mass check; a disconnected zero-mass component still
prevents publication. A malformed or unbound query is never used to shrink the
refusal inventory. Once query binding is established, typed refusals and the
late-suppression payload use the requested nonobserved inventory too.

Validation failures and late suppression clear the unaccepted mass witness in
both the header and mechanism. An explicitly proved zero-evidence refusal keeps
its false witness. Fatal backend validation statuses cannot become COMPLETE
through an empty projection, and contradictory zero-evidence/positive-mass
claims are rejected. This closes an inherited path by which failed raw-result
validation could leave a stale true witness for an observed-only or empty
controller request. The control passes invalid unrequested rows through the
real worker and controller, including generic malformed-container failures.

Worker `K`, `published`, outcome and guarantee now describe its emitted
nonobserved family. The public controller continues to own the complete public
request, including evidence answers. A `query-publication-1` record separately
states the full validated inventory/publication counts and emitted counts. The
parent retains that record, so internal certification and transported answer
counts cannot be silently conflated in regression analysis.
On suppression, the emitted count becomes zero and the original staged count
is retained under a separate name; an expired payload cannot report live
emitted publications in its diagnostics.

Controls compare projected rows to full validated rows, cover empty/full/ordered
subsets, retain the original binding/risk checks, and inject malformed and
infeasible unrequested outputs. A controlled encoder charges work by emitted
rows: the old full unknown-row payload misses a commit boundary while the
projected payload returns the identical requested point within it. Actual expiry
still suppresses. This establishes avoidable transport work, not an empirical
runtime gain or repair of any particular killed historical attempt.
