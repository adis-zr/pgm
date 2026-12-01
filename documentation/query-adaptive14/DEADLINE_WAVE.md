# Prospective deadline-envelope repair

This wave is developed after the qualified initial round14 candidate; it does
not alter that candidate or any already running diagnosis. No timed improvement
is assumed before qualification and comparison.

The controller will freeze one absolute attempt envelope before launch:
attempt return A, supervised worker return W=A-r(A-start), and, for structural
only, compute C=W-r(W-start), using the existing
`r(t)=min(0.15,max(0,t)/10)`. Runtime will transport these values without
reanchoring them after command preparation. Native identity forecasts will be
priced against the corresponding net compute duration and readmitted at actual
launch time; native execution will retain its independent post-parse and
post-refinement admission. Unknown startup latency is still charged and is not
predicted by the unchanged work rate.

Every structural branch receives C for planning, execution, enclosure creation,
lifting and verification. Conversion of an already checked result to worker
rows and common normalization/staging may use W. The supervisor and parent
monitor still stop the child at W; parent ownership reconciliation and terminal
acceptance finish by A. API/CLI publication guards remain. A written file is
not sufficient for acceptance without clean ownership and timely completion.

C is the cooperative computation/admission boundary, not a new adapter-level
acceptance gate. Existing algorithm polls and typed deadline/refusal behavior
remain under C. The top-level `native_exact.solve`, `source_dag_fallback` and
`core.solve` accept an optional validated `publication_deadline`: only their
final gate after all required lifting/verification uses W. Direct callers that
omit it keep the original deadline. Intermediate CEX/component/forest execution
retains C because top-level proof work may remain. Explicit proof-stage entry
checks use C; no numerical loop receives W. If the algorithm returns a complete verified result without
a refusal, it becomes an incumbent even if the next clock sample is after C;
the adapter must not discard it solely on that new sample. It can be published
only if the unchanged W/A/publication guards pass. An incomplete or refused
certificate never becomes such an incumbent.

Original fractions, candidate ordering, statistical risk shares, support scout
constants and pre-execution source-DAG fallback eligibility are retained. An
unaffordable identity alone does not suppress a launch with an eligible scout
or source-DAG alternative. A truly empty native choice may refuse before launch.
Expired computation does not borrow return time or extend an early fractional
attempt. Previously accepted rows and downstream incumbent opportunities stay
owned by the controller. Legacy forest/stream portfolio selection is unchanged;
this wave changes explicit compiled-native admission and the structural phase
boundaries, not the inherited stream cost model.

Block retains exactly its current worker compute reserve and its original
construction anchor. Other adapters keep their current compute behavior. New
transport fields are internal and excluded from the mathematical query digest;
source/risk bindings are still checked. Direct internal runtime/worker/adapter
calls without transported values receive a single documented local fallback,
never a second reserve on a transported boundary.

Controlled-clock integration tests will cover net/gross admission, setup that
exhausts or shrinks C, unchanged absolute timestamps across owners, live
scout/DAG alternatives, downstream dispatch, structural return after C but
before W, incomplete proof refusal versus a complete returned incumbent,
worker expiry, parent cleanup expiry and
unresolved ownership. Existing block construction, policy risk and hard
publication controls remain in force. Numerical tests/builds are serialized by
the supervising root; this document records no unrun result.

Real tiny forest, forced-DAG, general reduction, native contraction, fixed
support and source-DAG controls additionally cross C only after final proof
completion. They compare the default C gate, the explicit later W gate and
genuine W expiry, keeping exact rational truth and mass checks.

This change intentionally leaves less structural numerical time to own its
return work. It may preserve staged results or lose a completion near C. The
envelope invariant is a correctness/ownership property; improved timed coverage
is a separate empirical question, with all prior losses retained.
