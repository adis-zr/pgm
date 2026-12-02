# Filter, plan, execute

The public entry point now freezes the validated portfolio into an
`ExecutionPlan`. Each attempt carries a canonical instruction bound to the
original `QueryProblem`. The worker verifies that instruction, consumes its
configuration and echoes its fingerprint. The controller rejects a publishing
worker that executed a different instruction. Request selection does not occur
inside that worker.

Filtering means compiling demand and preserving its obligations. A singleton
query does not authorize dropping a disconnected zero-mass component, a prior,
an evidence constraint or a normalization term. Existing checked reductions and
query-specific recovery still determine where work can actually be removed.

The direct-proposal path now illustrates the same boundary at the arithmetic
level. A shared seed planner records source occurrences and original layouts,
the parent elimination order, stable group memberships, SUM/MAX messages,
intermediate identities, release points and named-storage/work counts. The
joint, global and residual constructors all pass this schedule to the same
numerical executor. Admission reads the schedule's peak instead of pricing an
invented maximum-sized family for every variable. Execution resolves recorded
identities and performs arithmetic; it does not choose another order or regroup
the seed buckets. The independent arithmetic checker remains mandatory.

## Why this preserves the computation

Fix a canonical model, a complete elimination order, the volume and fan-in
limits, and the existing numerical policy. The schedule applies the existing
stable grouping rule to occurrence IDs and scopes. By induction over stages,
the planned and original executions have the same active occurrences. They
therefore group the same inputs in the same order, perform the same exact
products and upward rounding, and form the same SUM/MAX messages. Group zero
produces the same positive integer conditional counts. The terminal scalar
product, proposal cap and proposal distribution consequently agree. Repeating
a factor remains multiplication by another occurrence, even when its scope and
values equal another factor's.

The checked parent order uses the same min-product rule and variable-ID tie
break as the old seed's repeated recognition. Reusing it is legal only when
the canonical owner, domains and ordered source scopes agree. The plan also
binds the live source-container layout and budget owner; stale or altered
schedules refuse before conversion. This binding is structural and is not a
replacement for checking source values or arithmetic.

The storage recurrence mirrors the existing executor: charge converted
sources; before each stage admit its outputs, largest product scratch and
conditional-family work; then release consumed inputs and scalar messages,
retaining only active messages and conditional counts. Plan metadata is
separately owned and released on success or refusal. Optional residual-bank
retention continues to use its existing eviction/accounting rules. These are
named-container counts, not an assertion about process RSS or elapsed time.

## Scope and remaining work

This is a staged compiler boundary. An adaptive algorithm can obtain a checked
reduction or observation and then construct its next plan. It cannot predict
all future numerical decisions before execution. Witness/refinement passes
still stage their own arithmetic; they use the shared grouping rule rather than
a second copy of it. Existing block and structural computation plans remain in
place, including their demand-limited recovery and global forward obligations.

The seed proposal is global, so its forward work is not discounted for a
smaller output query. No new inference method, approximate reduction, learned
timing model or dense-graph breakthrough is claimed. There is not yet one
universal physical instruction vocabulary for every method, nor a theorem
that portfolio selection chooses the cheapest sufficient plan. The next
extension should migrate remaining method-specific construction to these
explicit boundaries and compare actual common operations and recovery costs.
Any claim of faster inference must come from the paired end-to-end benchmark,
including the cost of producing and validating plans.
