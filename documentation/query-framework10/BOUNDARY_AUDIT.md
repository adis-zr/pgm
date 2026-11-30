# Query framework boundary audit

This is a read-only source review during implementation, before the candidate
freeze and external regression. It is not a qualification or promotion verdict.
The audit changed only this document; implementation fixes belong to their
respective authors.

## Scope and invariants

Reviewed `planning/problem.py`, `planning/decisions.py`, the switchboard,
attempt transport, worker, shared adapter context and all five adapter entry
points. The intended change is a shared semantic and planning boundary. Existing
inference algorithms, scheduling order, rates, allowance fractions and risk
shares remain the comparison baseline.

- A query-aware problem retains all original factors, including distant,
  disconnected and scalar factors. Evidence conditions scopes without claiming
  that the query-induced graph is sufficient. A BAYES header does not prove CPT
  normalization.
- Original query order, the distinction between `None` and an empty query,
  original states, source identity and the request contract are bound together.
  Empty and observed-only queries still require global positive mass.
- The worker independently reconstructs the descriptor from its exact input.
  Its publication normalizer retains the full original nonobserved inventory;
  the controller alone crops requested outputs.
- Planning evidence separates inspected facts and structural checks from
  forecasts. A chosen order is not minimum treewidth; source zeros do not prove
  sparse intermediate messages. Backend capability is not a completed
  certificate.

## Findings addressed before freeze

The first worker integration applied public policy risk shares to historical
direct worker probes. Those probes intentionally select adapters independently
of a public policy, so zero shares under the default compatibility policy
incorrectly refused them. The revised boundary requires the exact selected
policy allocation when the public fingerprint and total request delta are
transported together. Legacy direct calls retain their explicit local delta.

The first descriptor also rejected internal zero-risk `auto` contexts used by
deterministic structural probes. Such internal contexts are now admitted without
inventing risk; public request normalization and PAC eligibility remain enforced
at their existing boundaries.

Compact diagnostics now use precomputed counts. Descriptor allocation is
admitted in addition to retained input/inspection estimates, and construction
loops poll the existing deadline. The controller accepts a missing descriptor
acknowledgment only for a typed nonanswer that contributes neither published
rows nor a positive-mass witness. A present mismatching fingerprint is refused.

## Remaining qualifications

The added conservative memory accounting and metadata work can affect requests
near their resource limits. Resource behavior and performance are not asserted
unchanged merely because numerical algorithms are unchanged; the paired
regression must report any observed loss.

An internal caller can mutate a `BoundModel` after compilation while retaining
its old binding. The adapter compatibility helper checks its descriptor and
context, not a fresh hash of every factor value. Public workers reconstruct
immediately before dispatch and expose no such mutation interval. This review
does not expand the internal API into a hostile-mutation boundary.

## External harness review

The proposed experiment retains the exposed 61-model and 60-query inventories,
paired seeded ordering, full libDAI costs, source/input/native identities and
unique terminal-receipt accounting. Comparator resource kills and nonzero exits
remain censored nonanswers; BP points are not certificates. Replays resolve
authenticated relative inputs and frozen Git objects rather than requiring the
creator's checkout paths.

The initial harness reused the historical output reader, which did not check
the new framework records or individual attempt risk. The reviewed revision
independently reconstructs the candidate descriptor from source headers,
evidence and the frozen request, checks planning/attempt fingerprint and risk
linkage, and binds START and terminal receipt limits, scope, command, working
directory and identity to the frozen launch. Negative controls cover these
boundaries. No remaining source-review blocker was identified in that revision.

The harness author reported 53 passing unit controls; this audit did not rerun
them. Final qualification outcomes, source identities, execution counts and any
limitations belong in the qualification and experiment reports. The campaign
has not been asserted complete or passing by this audit.
