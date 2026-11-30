# A shared demanded computation plan

The round-10 query representation specifies what must be answered and which
global obligations survive. This round makes it control actual work on two
existing bucket tapes: deterministic interior recovery and sampled conditional
response recovery. The common plan retains every forward elimination and root
factor, then selects the reverse contexts and numerator contractions required by
the query. It does not introduce a new proposal distribution or inference bound.

The sampled response consumer can reuse the compiled bucket and union scopes
across batches. The deterministic consumer reuses the compiled bucket selection
and reverse scopes, while its unchanged `ft_eliminate` arithmetic helper still
reconstructs the forward union internally. Thus complete removal of repeated
scope discovery is not claimed for that helper.

These are the two production consumers added in this round. Native-exact
forecasting shares the same ancestor-closure primitive; the native executor
already performed its own checked query projection and is unchanged. Other
backends retain their existing plans and guarantees. This is not a claim that
every method now executes one universal operation graph.

## Mathematical object

Bucket elimination and bucket-tree message propagation provide the existing
foundation: Rina Dechter, [*Bucket Elimination: A Unifying Framework for
Probabilistic Inference*](https://arxiv.org/abs/1302.3572), and Kalev Kask, Rina
Dechter, Javier Larrosa and Fabio Cozman, [*Bucket-Tree Elimination for
Automated Reasoning*](https://ics.uci.edu/~dechter/publications/r92.pdf).

Fix nonnegative factors after evidence and a particular elimination order. An
operation eliminating variable `v_i` consumes an ordered bucket `B_i`. Its union
scope is `U_i`, its output scope is `S_i = U_i \ {v_i}`, and it computes

\[
 M_i(x_{S_i}) = \sum_{x_{v_i}} \prod_{f\in B_i} f(x_{\operatorname{scope}(f)}).
\]

Each source-factor occurrence has its own tensor ID. Each new message also has
its own ID and is consumed once by a later bucket or remains at the root.
Duplicate factor values or duplicate scopes do not merge occurrences. Operand
order, sorted union scope, and the legacy convention of skipping empty buckets
are part of the compiled tape.

For complete elimination, all remaining tensors are scalars and

\[
 Z = \prod_{r\in \mathrm{roots}} r.
\]

For interior elimination the roots are boundary functions whose product is the
block table. An existing external boundary context `D_b` seeds recovery. For
conditional responses the boundary is clamped to a sampled assignment first,
so the roots are scalar for each sample and their product is the conditional
normalizer.

The context of a message is its adjoint `D_i = dZ/dM_i`, or the corresponding
adjoint of the boundary-weighted block expression. Given this context, the
adjoint of an input tensor `f` is

\[
 D_f(y) = \sum_{x_{U_i}:\,x_{\operatorname{scope}(f)}=y}
       D_i(x_{S_i}) \prod_{g\in B_i\setminus\{f\}} g(x_{\operatorname{scope}(g)}).
\]

The requested numerator at the eliminated variable is

\[
 N_{v_i}(a)=\sum_{x_{U_i}:\,x_{v_i}=a}
       D_i(x_{S_i})\prod_{g\in B_i}g(x_{\operatorname{scope}(g)}).
\]

These equations use products excluding one operand, never division by a factor
or message. The implementation retains the existing prefix/suffix products;
exact zeros therefore require no exception to the identity.

Differentiation as an inference mechanism is established work, not a new theorem
claimed here. See Adnan Darwiche, *A Differential Approach to Inference in
Bayesian Networks*, especially the network-polynomial derivative identities:
[primary paper](https://arxiv.org/abs/1301.3847).
The present contribution is a common guarded demand object consumed by these
library routes, with original-query and global-obligation bindings preserved.

## Demand closure and soundness

For every requested variable that has an elimination step, seed demand for that
step's output-message adjoint. Repeatedly demand the adjoint of the message's
consumer, until a root is reached. An output-message adjoint depends on its
consumer adjoint and all the consumer's forward operands. The latter are always
retained. This is the least consumer-ancestor closure of these seeds on the
fixed tape.

Traverse the original tape in reverse:

1. If the output adjoint is not demanded, omit the reverse operation.
2. Otherwise retain the original operands, range checks, prefix/suffix products,
   and their ordering. Emit a member-message adjoint only if it is demanded.
3. Form a variable numerator only if that variable was requested.

At the roots, form demanded contexts using **all** the other root factors. In a
deterministic block, combine them with the existing full boundary context. In a
sampled conditional block, use the existing full per-sample root product. Source
factor adjoints have no consumer in these two recovery operations and need not
be emitted.

**Soundness invariant.** Every retained forward tensor is unchanged. Every
demanded adjoint equals the adjoint obtained from the full reverse computation.
Consequently, every requested numerator and its normalization are unchanged.

Proof: root contexts use the same external context and all the same forward
root operands. In reverse order, assume the demanded output adjoint equals the
full computation. The equation for each demanded member adjoint uses that
context and unchanged forward operands, so its value is identical. The same
argument applies to each requested numerator. Induction reaches every seed.

This is a statement about actual algebraic dependencies of the fixed tape. It
does not claim that no additional semantic identity could simplify it further.

## Global obligations are not query-local

The plan does not delete an unrequested branch from forward elimination. A
factor outside the requested variable's immediate neighborhood can change its
marginal through a message. A disconnected component can cancel from a ratio
only after establishing the required positive mass; a zero-mass component makes
the original normalized request invalid. Scalar factors also remain.

Empty, observed-only, factorless, or partially fixed requests retain the public
query problem's mass, normalization, source binding, and output obligations.
This inner tape does not synthesize uniform answers for variables with no
bucket; their handling remains with the existing enclosing inference method.

Approximate quotients or support reductions are not performed by this compiler.
If an existing exact reduction has changed variable IDs, its existing original
query mapping must select the correct local target IDs before construction.
The plan fingerprint binds ordered scopes, cardinalities, order, targets, and
retained boundary scope. Source values remain bound by the common query problem
and the executing backend; a structural plan fingerprint is not a certificate
of factor values or positive mass.

## What becomes monotone, and what does not

Let `A_P(Q)` be the demanded reverse-message set for query variables `Q` on a
fixed forward tape `P`. Then

\[
 Q_1\subseteq Q_2 \Longrightarrow A_P(Q_1)\subseteq A_P(Q_2).
\]

This follows because ancestor closure distributes over a union of seeds. Thus,
for fixed nonnegative operation costs, the selected forward-plus-reverse work
does not increase when outputs are removed. The full forward term remains a
floor. A chain may save almost no reverse context work; a branching tape can
save entire reverse branches. Unrelated component roots still contribute to the
global computation.

This is not a claim of monotone wall-clock time, a minimum-width order, a minimum
cost plan, or a new complexity bound for arbitrary dense inference. Compilation,
interpreter overhead, memory behavior, and scheduling still have costs. The
bounded compiler can decline and preserve the existing unpruned alternative.

Demand has variable granularity in this implementation. Requesting selected
states of a variable still invokes the existing whole-variable numerator
calculation. No state-level work minimality or independent state pruning is
claimed.

## Physical work and construction contract

For a union scope `U_i`, the dense bag volume is

\[
 V_i=\prod_{v\in U_i}|D_v|.
\]

The common record counts full forward buckets and message entries; demanded
reverse buckets and their bag volumes; requested numerator contractions and
output states; member-message adjoint contractions and their bag volumes; and
all root versus demanded-root contexts. A member adjoint is charged the union
volume of its consumer, even if its own output scope is smaller. Cardinality
therefore matters directly; graph width alone is insufficient. These are
symbolic dense contraction counts, not measured bandwidth or exact processor
instruction counts. Input sparsity does not make a dense intermediate sparse.

One can write the physical-work vector as

\[
 W(P,Q)=W_F(P)+W_C(P,A_P(Q))+W_N(P,Q),
\]

where the terms count forward work, demanded reverse contexts, and requested
numerator contractions in their respective units. Each component is monotone
under removal of query variables on the fixed tape. Any fixed nonnegative
linear price of these units inherits that monotonicity. Construction, memory
admission, certification and publication costs must still be accounted for;
this expression is not an end-to-end time bound. Existing compatible structural
prices reuse the common closure. Block prices remain physical vectors with an
explicitly unknown conversion to seconds, rather than invented coefficients.

Production counters distinguish their scope. Deterministic recovery records
one call, including partial work on interruption, with an explicit `completed`
flag. PAC cumulative counters include completed calls only; a separate
`last_execution_counts` record preserves partial progress of an interrupted call. An
incomplete call is not counted as a completed work-saving comparison. These
counters are not whole-cell CPU time or the request's resource ledger. Planned
volumes, completed-call comparisons, and attempted partial work remain separate.

Existing method rates, dispatch thresholds, risk allocations and chunk policies
are not refitted. Where existing pricing already uses compatible physical
volumes, the same closure primitive can remove duplicate demand logic without
changing prices. New block work counters explain the consumed plan and its
actual opportunity; this round makes no uncalibrated seconds forecast for them.

The compiler polls the engine's injected clock or guard at entry, inside scope,
bucket and closure construction, and before return. Conservative byte charges
cover retained metadata and transient containers before allocation; count
growth is refused before an oversized integer multiplication. A typed optional
plan refusal retains the legacy execution path. No table payload, native code,
factor values, or floating numerical operation is needed to compile the tape.

## Arithmetic and evidence requirements

The target is identical fixed-work arithmetic for demanded outputs. Existing
forward operations, remaining reverse products and summations, range checks,
error-envelope labels, sampling law, weights, risk budgets, and publication
rules remain unchanged. Existing conservative response error and workspace
bounds are retained initially: pruning cannot be used as an excuse to silently
shrink the envelope or change the sample chunk schedule. A missing **required**
context is an internal defect; it is never replaced by a unit context.

Qualification must separately establish:

- Scope-only demand closure, occurrence identity, boundary roots, zero-safe
  products, cardinality-sensitive work, injected deadline and memory refusals.
- Independent exact-rational equality of requested numerators and the global
  normalizer, including a zero-mass disconnected component.
- Fixed-work deterministic tensors, conditional-response arrays and certificate
  state identical to the unpruned reference, including all-query requests.
- A real reduction in executed reverse operations for at least one branching
  fixture in each consumer, and an honest no-reduction case where the tape
  requires the full ancestor path.
- External all-marginal and query-contract results with their existing validity
  and statistical or descriptive interpretation; symbolic work savings alone
  are not a speed, inference-power, or libDAI-dominance claim.
