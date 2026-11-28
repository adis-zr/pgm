# Query-aware certified adaptivity

The request is `(model, evidence, Q, epsilon, delta, time, memory)`. Q is a
predeclared set of original variable/state marginal coordinates. This round
does not introduce arbitrary joint queries, change the model, or relax a
requested guarantee. It changes the computation used to answer that request.
Accepted remains the default; automatic is an opt-in policy.

## Shared normalization, selective recovery

Write the conditioned unnormalized measure as `w(x) >= 0` and its mass as
`Z = sum_x w(x)`. A requested marginal numerator is
`N[v,a] = sum_x w(x) 1{x_v=a}`. Every numerator shares Z. A small Q does not
justify omitting an unqueried component: that component might have zero mass.

For an elimination order, each outgoing bucket message is consumed by a
later bucket, or is a scalar root. All forward messages and the product of
all scalar roots are retained. To recover variable v, the reverse computation
needs the context at v's bucket and hence all ancestors of that bucket.
The union of these ancestor paths for requested variables is sufficient.
Unrequested descendant contexts can be skipped, because no requested
numerator depends on their adjoints. This is ordinary reverse accumulation
on the unchanged elimination computation, restricted to needed adjoints.

The native executor computes that closure from actual message consumers.
Plan format 3 binds the query mask into the semantic plan hash; it rejects
duplicate, malformed or out-of-range ids. None and an explicit full variable
mask use the original format 2 path. Retained operations have the same order
and numerical bounds as the all-variable computation. Missing marginal rows
are internal `None` sentinels, never probability zero. Full state rows are
computed for each selected variable, then the controller selects the user's
coordinates. Exact support decoders map original requests to reduced variables
and lift checked rows back. Fixed coordinates still require global positive mass.

The scope-only planner independently estimates the same reverse ancestor
closure. Let F be full forward bag volume and R_Q the selected reverse bag
volume. The existing full-marginal rate uses F as its scheduling proxy; the
query proxy is `ceil((F + R_Q)/2)`. This preserves units and the full-mask
value, assuming equal forward/reverse per-volume costs for planning only.
It is not a runtime bound, certificate or fitted coefficient. The conservative
full memory forecast stays unchanged. Only automatic non-strict-exact native
dispatch uses this discount; routes that still compute all marginals do not.
The quotient backend and legacy forest, stream and source-DAG paths retain
their full marginal computation in this round. Selection is at whole-variable
granularity: requesting one state or all states of a variable uses the same
full-state recovery and simultaneous certificate.

## Certified residual sampling

Block construction, the proposal, the denominator and global positive-mass
witness are unchanged. Recovery tables and response columns are built only
for requested variables (mapped through exact support aliases). Where reverse
messages are needed to propagate derivatives, those messages remain even if
their own variable is unrequested. Recovery failures are known before sampling.

Let K_Q be the number of full-state effective coordinate responses actually
prepared for the selected variables. The existing simultaneous confidence
sequence allocates its backend risk over this family before any observations.
Repeated original aliases of the same response introduce no new random event.
Deterministic decoding and exact fixed rows consume no PAC risk. A zero-size
response family does not establish positive mass; the established global
route is retained when it is needed to obtain a witness.

## Query response observers

The checked heat-bath construction retains the full model, its global gap
bound, global update chain, burn-in and global dimension in the response
constant. Native observers are attached only to selected canonical sites.
Moment and response-mean risk use the prospective selected site/state counts.
The raw occupation fallback keeps its original full-coordinate union bound.
The declared checkpoint schedule is unchanged; subset success can stop at
one of those checkpoints. No unproved optional-stopping rule is added.

Across backend attempts and declared checkpoints, the existing prospective
risk budgets satisfy `sum(delta_action) <= delta_request`. On their joint
coverage event every published selected coordinate is covered. Deterministic
rows have no statistical failure budget. The controller's unchanged final
geometry, positive-mass, ownership/cleanup and deadline checks still apply.

## What the experiment can establish

The full external all-marginal matrix tests preservation and end-to-end cost
against the pinned implementation and libDAI. A separate frozen panel varies
query size, time, epsilon and permission to use PAC, using six actual backend
arms under matched contracts. Forced arms are counterfactual diagnostics of
implemented alternatives; they are not an oracle policy or a truth source.
libDAI's existing driver computes all marginals, so the query panel makes no
query-latency claim against that driver.

Success requires observed work changes, not merely fewer returned rows. The
report separates routing changes, recovery work, confidence allocation,
completion, partial publication and end-to-end cost. An envelope wider than
epsilon may be retained as a diagnostic but is never counted as an answer.
Different budget requests are independent runs; pointwise monotonicity is
not promised. Exact, deterministic and PAC methods are competing alternatives,
not an obligatory staircase. The method does not remove worst-case inference
hardness or imply smooth performance on every graph.

All 61 current external models are exposed. New queries on them measure
contract adaptation, not unseen-model generalization. No input name, hash,
prior benchmark outcome or fitted task-specific threshold enters inference.
