# Recovery feasibility and paid setup

This round addresses two resource-accounting defects against review checkpoint
278fe4b. It changes no probability formula, epsilon, risk allocation, numerical
rate, model-specific rule or public request budget. Dense throughput remains
explicitly deferred.

## Recovery

A soft construction cutoff is justified only when the continuation is viable.
The common planner now compiles the shared recovery tape and prices its existing
array workspace before numerical recovery starts. For each block it includes
the simultaneous certificate row, the maximum fixed shared workspace, and one
draw of that block. The certificate charge remains `56*K + 16*|S|` bytes. If that
sum exceeds the batch allowance, that shared continuation is unavailable.

Unavailable shared recovery makes fitting dense recovery mandatory. All such
dense outputs and plan metadata are reserved before optional construction can
consume retained space. Mandatory dense work uses the unchanged hard compute
deadline. Optional dense work retains its existing soft cutoff and an admitted
shared continuation. If neither representation fits, refusal happens before
optional numerical recovery. Final batch and microbatch sizes are computed by
the same resource planner from the actual selected representations.

The shared executor consumes the admitted tape, arithmetic choice and workspace
layout. It binds source scopes, ranges, domains, elimination order and demanded
targets, and checks the layout identity before use. It does not reconstruct a
second tape. Numerical products, sum order, error bounds, global normalization
and positive-mass requirements are preserved. Signed range markers from valid
unnormalized factor representations remain supported.

These are conservative named-array and metadata bounds inherited from the
executor, not a proof about Python's allocator. Process-tree memory supervision
and actual numerical range checks remain authoritative. Memory admission does
not prove that an arbitrary continuation will finish in time.

## Setup

The structural work forecast prices numerical work. It cannot establish a
fixed interpreter, supervision, parsing or output cost. The planner now selects
two stages: pay actual setup, then consume a fixed numerical allowance, subject
to the original request's hard compute/worker/attempt boundaries.

Let `H` be the frozen hard compute cutoff, `B` the already selected numerical
allowance, and `r` the time when source parsing, query reconstruction and plan
binding finish. The numerical stage ends at `min(H, r+B)`. Thus its available
time is `max(0, min(B, H-r))`. Setup has already consumed `r-selected_at`; none of
it is refunded. The existing native admission check uses the remaining stage
time. Worker publication, supervisor closure, parent validation and final
publication remain inside their frozen outer boundaries. The parent verifies
the stage record against the selected allocation for any published result.

There is no startup calibration constant, worker reuse, new risk allowance or
fresh request clock. Slow setup can still consume the entire request; in that
case there may be no downstream attempt. Early refusal returns immediately to
the portfolio. The benchmark must measure this tradeoff, including setup,
instead of inferring completion preservation from the scheduling formula.

This is staged execution of a common plan: a measured readiness event fills in
an already specified cutoff formula. It does not authorize the worker to choose
a different method, elimination order, grouping or recovery structure.
