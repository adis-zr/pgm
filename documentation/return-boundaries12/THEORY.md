# Returning a certified answer is part of inference

A request fixes an outer deadline D, an original coordinate inventory, epsilon,
delta and resource limits. Work includes source inspection, construction,
sampling, recovery, certification, process cleanup and output publication. A
certificate computed before D is not permission to publish after D.

For an owner entered at t with return deadline d, reuse the existing scheduling
reserve r(d-t)=min(0.15,max(0,d-t)/10). Its child receives work deadline
w=d-r(d-t). Thus t<=w<=d whenever t<=d. Apply this at CLI/API and
attempt/worker boundaries; the API already reserves its assembly tail. There is
no new accuracy tolerance or failure probability in r. It is not a deterministic
bound on cleanup or operating-system latency. Actual post-cleanup timestamps
remain necessary and sufficient for the temporal part of acceptance.

An attempt stages its candidate. Its output can influence the controller only
if its supervisor receipt establishes completed ownership, both cleanup passes
are resolved, output validation succeeds, and the authoritative terminal sample
is no later than d. The timestamp is after output reading, stderr extraction and
cleanup. A late candidate is refused even if its own certificate is valid.
The API and CLI independently retain their original final publication checks.

For an incumbent with checked original-coordinate rows and a positive-mass
witness, launching another method is optional. Let a be that candidate's current
allowance, u=a-r(a) its child work window, and f=r(B) the original API reserve
for request budget B. Admit optional work only if u>f. The nonshrinking f avoids
launching a new process simply because a tiny shrinking reserve is technically
positive. This is an explicit opportunity-cost rule, not an optimal scheduling
claim or forecast of that backend's runtime. With no incumbent the existing
attempt eligibility remains. If a choice is skipped, later choices can still
be considered; provenance numbers count actual attempts, not skipped choices.

The mathematical inference and the certificate checker are unchanged. Selecting
already valid rows or refusing optional work adds no mathematical approximation.
The existing prospective risk allocation is not reclaimed from skipped methods;
there is no new adaptive confidence rule. Hard correctness and timeliness are
separate from stochastic completion rates. Smaller compute windows can lose
some borderline completions even when return-path losses improve. Only the
paired full experiment can establish the observed net effect.

This advances the common query-plan architecture by making its true cost include
return obligations. It does not change elimination order, coarsening, recovery,
proposal construction or PAC arithmetic. The current diagnosis supports this
runtime repair specifically; it does not prove that internal construction
cutoffs or dense-graph limits have been resolved.
