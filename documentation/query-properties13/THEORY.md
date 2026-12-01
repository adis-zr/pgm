# What the repair preserves

The query contract still specifies the supplied finite model, evidence, requested
coordinates, accuracy, risk and resource limits. Query selection can reduce
response work; every published marginal still refers to the same full model.
The semantic boundary is stated in [PROPERTY_CONTRACT.md](PROPERTY_CONTRACT.md).
This note explains why the repaired scheduling and ownership boundaries do not
authorize a weaker numerical answer.

**A completed forecast remains a price, not a certificate.** Once the physical
order and its full-work forecast are complete, failure of the optional query
discount can retain that completed forecast. No incomplete reverse closure or
discounted price is retained. The full price must still pass the executor's
current time and memory admission. Neither a full nor discounted forecast proves
posterior accuracy, minimum treewidth, or elapsed runtime. Numerical execution
and its checker supply the answer's certificate. An incomplete physical order
still refuses; see [FORECAST_REPAIR.md](FORECAST_REPAIR.md).

**Optional symbolic construction does not change the arithmetic contract.** The
shared bucket compiler has a local construction allowance. Its explicitly local
refusal selects the established recovery implementation, with the same factor
values, forward mass, arithmetic envelopes and acceptance checks. It does not
turn partially computed exact rows into publishable answers. The unchanged outer
deadline is checked before the local allowance and remains terminal when expired.
The allowance includes compiler import time but is cooperatively polled, not an
interrupt guarantee. [CONSTRUCTION.md](CONSTRUCTION.md) records the boundaries
and reused policy constants.

**Memory follows ownership.** Exact recovery returns numerical factors and frees
its call-local symbolic tape. Its next call must reserve for the new temporary
tape plus compact records actually retained, rather than accumulate reservations
for discarded tapes. Diagnostic records retain their byte and count limits.
The recorded peak distinguishes simultaneous ownership from total construction
over time. PAC retains its tapes on shared block objects, so its cumulative
reservation remains appropriate. These are conservative admission estimates,
not measured process RSS.

**A local cutoff permits another certificate; it is not itself a certificate.**
The typed block cutoff is emitted only at the two identified local construction
boundaries, while the outer clock still has time, with no committed answers or
mass witness. Automatic, non-exact dispatch may then attempt the existing
conditional-bound method under a fresh bounded allowance inside the same outer
contract. The adapter rechecks provenance and remaining compute time.

That method independently uses

\[
P(X_v=a\mid e)=\mathbb E_{X_{-v}\mid e}
   [P(X_v=a\mid X_{-v},e)].
\]

Exact rational extrema of the full conditional enclose this expectation. Valid
one-neighbor marginal boxes can tighten it through an exact box-simplex
optimization; propagation preserves validity by induction from enclosing boxes.
No independence, mixing or convergence assumption is needed. Admission checks
the original evidence-restricted model: after unary zero-state removal, admitted
pair factors are strictly positive on the remaining Cartesian domains. Together
with admitted scalar/unary factors, this establishes positive full-model mass,
including unrelated components. Query-local bounds cannot substitute for that
witness. Outward compaction, accuracy checks, model binding and common publication
checks still apply, and no additional PAC risk is spent.

**Return work remains part of the resource obligation.** Computation, validation,
compaction, serialization, process exit/cleanup and controller acceptance must fit
their existing deadlines. Publication reserves schedule time for this work; they
do not prove a latency bound or guarantee that every internally valid row arrives
on time. Neither fewer symbolic operations nor fixed-work arithmetic identity
proves runtime monotonicity across machines, processes or workloads. Final clock,
receipt and publication checks remain authoritative. This pass does not claim a
general dense-graph speedup; the dense panel measures these generic repairs.

**Support and rank are different mathematical properties.** For a nonnegative
pair factor, support is the set of positive entries; algebraic rank describes
linear dependence of its rows or columns. For example,

\[
A=\begin{pmatrix}1&2\\2&4\end{pmatrix}
\quad\text{has full support and rank }1,
\qquad
B=\begin{pmatrix}1&0&0\\0&1&0\\0&0&1\end{pmatrix}
\quad\text{is sparse and has full rank }3.
\]

For a higher-order factor, a rank claim also needs to specify the matricization
or tensor notion being used. Sparse support does not imply low rank, and low rank
does not imply forbidden states. The examples are exact identities of the given
tables, independent of observations or numerical rank thresholds.

Empirical absence describes a sample. A population support or rank claim requires
an explicitly justified inference or modeling assumption. A prior, including a
symbolic constraint, contributes to the declared probabilistic model and its
update rule; it can leave unobserved states possible or impose a structural
constraint. It does not erase the observations. Exact inference certifies the
resulting supplied model, conditional on those choices, rather than proving that
the model equals an unknown population. This repair neither equates empirical
and model properties nor introduces a new prior/data semantics subsystem.

## Follow-up: omit repeated inversion of already accepted rows

The separate [FOLLOWUP_PROTOCOL.md](FOLLOWUP_PROTOCOL.md) authorizes a narrower
streaming optimization after the first frozen campaign. The PAC loop already
retains each coordinate's first accepted interval in `pub` and never replaces it.
Later calls to `Certificate.sets()` previously inverted that coordinate again,
then discarded its new interval. The follow-up omits only this repeated inversion.

The default `sets()` call remains a full current-prefix inversion. Its optional
omission set uses validated original coordinate indices and returns K-sized
arrays, with omitted slots marked NaN internally. The streaming caller ignores
those slots. They are never copied into a published row or serialized diagnostic.
An all-coordinate current-prefix radius is unavailable (`None`, with a reason)
when any current inversion is missing; an earlier accepted interval is never
substituted for it. Constant-size counters record evaluated and omitted coordinate
inversions. All response work and accumulator updates continue for all original
coordinates, so variance and lambda summaries still use complete current histories.

Soundness uses the existing time-uniform, simultaneous confidence-sequence event:
each fixed coordinate's intervals contain its true marginal at every checked
prefix, with the original risk `alpha = delta/Kq`. Retaining its interval at the
first passing stopping time is already the publication rule. Not evaluating that
coordinate again cannot weaken the retained interval or alter another coordinate's
certificate. The proposal, batch size, RNG, global mass, normalizer certificate,
numerical widening and prospective risk allocation are unchanged. Full-model
positive mass, rational publication geometry and the final common validation
remain required.

The new controls compare active inversions against full inversions at identical
complete sample prefixes, verify unchanged state and default behavior, and count
actual quadratic exclusions. Matched dense and shared streams require a proper
nonempty subset to certify before another real check; they compare samples,
responses, all certificate state, normalizer statistics and frozen answers against
full inversion, including an incomplete later batch. Strict JSON serialization
checks that internal omission sentinels do not escape. No response retirement,
cache reshaping or dynamic risk redistribution is included.
