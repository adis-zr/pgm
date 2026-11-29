# Query-projected certified bipartite inference

## Question and bounded contribution

Can an already certified exact-enumeration stream avoid recovering marginals
that were not requested, and can its admission forecast reflect the work it
will actually execute? This round addresses that question for the existing
binary, pairwise, bipartite stream. It adds no sampling distribution, relaxation,
learned policy, task-name rule, or benchmark-fitted rate.

The mathematical operation is projection of an existing arithmetic computation
onto the denominator and requested numerators. The implementation obligation is
stronger than equality over real numbers: retained computations keep the same
operation order and rounding labels as the full-output implementation. The
planner must price that projected computation rather than an all-marginal
computation that the worker no longer performs.

This is an incremental algorithm and compiler contribution. Query-directed
elimination, conditioning, and arithmetic-circuit inference are established
methods; this note does not claim their invention. It also makes no claim that
projection removes the exponential dependence on the enumerated side of a
bipartite graph.

## 1. Algebra of the existing stream

After exact evidence restriction and multiplication of parallel factor
occurrences, consider a connected component with a binary bipartition
\(A=\{1,\ldots,m\}\) and \(B=\{0,\ldots,n-1\}\). The different index origins
are only to match the suffix-cost formula below. Every potential is nonnegative.
Write the unnormalized weight as

\[
 w(a,b)=u(a)\prod_{j\in B}q_j(b_j;a),\qquad
 u(a)=\prod_{i\in A}\phi_i(a_i),\qquad
 q_j(c;a)=\rho_j(c)\prod_{i\in A}\psi_{ij}(a_i,c).
\]

A missing pair factor is the identity potential. Define

\[
 s_j(a)=q_j(0;a)+q_j(1;a),\qquad
 W(a)=u(a)\prod_{j\in B}s_j(a),\qquad
 Z=\sum_{a\in\{0,1\}^m}W(a).
\]

For state one, the numerator formulas are

\[
 N_i=\sum_a a_iW(a)\quad(i\in A),\qquad
 N_j=\sum_a u(a)q_j(1;a)\prod_{k\ne j}s_k(a)\quad(j\in B).
\]

If \(Z>0\), each requested probability is \(N_v/Z\), and its state-zero
probability is \(1-N_v/Z\). These identities follow by distributing the finite
sums over the conditionally independent variables in \(B\). They hold with
zero potential entries; no division by an individual \(s_j\) is needed by the
native prefix/suffix implementation.

Let \(Q\) be the set of requested variables in this component. Computing only
\(\{N_v:v\in Q\}\), while retaining the same \(Z\), therefore answers the
same query exactly. A request for just one state of a binary variable can use
the same one-numerator computation; it does not require recovery of other
variables.

## 2. Projection and certificate preservation

Fix the component, bipartition, source normalization, Gray-code enumeration,
product trees, and arithmetic evaluation order. The projection is:

1. Keep every update to the unary product tree and the two conditional product
   trees for each variable in \(B\).
2. Keep all \(s_j\), the full prefix product, every \(W(a)\), and every update
   of \(Z\).
3. For an unrequested \(i\in A\), omit the update of \(N_i\).
4. For an unrequested \(j\in B\), omit its two numerator multiplications and
   its numerator accumulation. Keep each right-to-left suffix multiplication
   needed by a requested variable. If no variable in \(B\) is requested, omit
   the suffix computation entirely.
5. Do not publish zero-initialized storage for an omitted numerator as an
   answer. Absence of a computation is represented explicitly.

**Projection theorem.** If the original and projected runs complete under the
same fixed plan, their component denominator, every requested numerator, and
the rounding labels attached to those quantities are identical. In exact
arithmetic, their requested normalized answers are identical. In the current
strict binary64 implementation, their requested interval endpoints and points
are identical when both runs complete and use the same publication operations.

**Proof.** View the computation as a directed acyclic graph of arithmetic
operations, including the unrolled enumeration and accumulator updates. Delete
only nodes that are not ancestors of \(Z\) or a requested numerator. Every
retained node has the same operands and is evaluated by the same operation in
the same order. Induction over this graph proves exact-value equality. Under
the same floating-point environment and strict compilation rules, the same
induction proves equality of computed binary64 values. The rounding-label rules
are also local deterministic operations on the same operand labels, so the
labels are identical. The downstream rational enclosure and point construction
receive identical inputs. QED.

The suffix at a selected \(j\) must retain the legacy product order
\(s_{n-1},s_{n-2},\ldots,s_{j+1}\). Reassociation is not justified by the
real-arithmetic identity because it could change binary64 results and rounding
certificates. The all-output case retains its legacy specialization and ABI.

The existing native proof uses \(u=2^{-53}\) and a nonnegative exponent label
\(E\) such that

\[
 (1-u)^E x\le\widehat{x}\le(1+u)^E x.
\]

Its addition rule is \(E=\max(E_1,E_2)+1\), and its multiplication rule is
\(E=E_1+E_2+1\). Projection changes neither rule nor the labels on retained
nodes. All source-conversion checks, range checks on retained arithmetic,
floating-point environment checks, exponent limits, enumeration completion
checks, and publication geometry checks remain necessary.

Deleting irrelevant arithmetic can avoid a refusal caused solely by that
arithmetic. This does not weaken the certificate: every operation used by a
published answer must still satisfy the original proof obligations. Conversely,
the theorem does not promise that a projected run completes before a wall-clock
deadline merely because a full run completed elsewhere.

## 3. Normalization, positivity, and exact reduction

A query does not license replacing \(Z\) by the mass of a partial enumeration,
or by a sum restricted to queried states. All assignments contributing to a
queried component's denominator remain included.

For a disconnected model, write \(Z_{\rm global}=c\prod_h Z_h\), where \(c\)
is a positive scalar removed by exact normalization. Other component factors
cancel from a requested marginal only when they have positive mass. A zero-mass
unrequested component makes the whole conditional distribution undefined.
Consequently a query in one component requires a valid global positive-mass
witness before publication.

Mathematically, this need not require exact evaluation of every unqueried
\(Z_h\): strict positivity or a checked satisfying assignment may establish
positivity more cheaply. This round introduces no such new mechanism. Its
conservative implementation retains the denominator computations and positive
mass checks for all components, including components with no requested
numerators. Positive scalar cancellation changes neither normalized marginals
nor the positivity conclusion; zero scalars must still be refused.

The existing exact reduction has two decoder entries for original variables:

- `fixed`: the original variable has one supported state;
- `alias`: an original state maps to a reduced representative's state, or is
  proved zero by a missing state-map entry.

To propagate a query through this reduction, map requested original variables
to their alias representatives, deduplicate those representatives, and remap
them to each component's local indices. Fixed requested rows need no numerator,
but they still require global positive mass. Recover requested original rows
through the unchanged state map; proved-zero states remain zero. Multiple
original variables may share one recovered representative. Unrequested alias
rows may remain absent and must not be dereferenced by lifting or validation.

This mapping rule is for the existing exact support/bijection reduction. It is
not a theorem that an arbitrary approximate quotient's decoder preserves a
query without its separate envelope/error proof.

## 4. Exact successful-run arithmetic counts

These counts refer to calls to the native kernel's `add` and `mul` primitives,
not CPU instructions, Python work, bit complexity, or elapsed time. They apply
to a completed enumeration without an early refusal.

Let

\[
 M=2^m,\quad p_A=2^{\lceil\log_2\max(1,m)\rceil},\quad
 p_B=2^{\lceil\log_2(m+1)\rceil},\quad
 d_A=\log_2p_A,\quad d_B=\log_2p_B.
\]

Building the unary tree and the \(2n\) conditional trees, then updating them
after each of the \(M-1\) Gray-code changes, uses

\[
 T=(p_A-1)+2n(p_B-1)+(M-1)(d_A+2nd_B)
\]

multiplications. This work is shared by every query. The number of tree `set`
calls is \((M-1)(1+2n)\).

For the legacy full-output kernel, per configuration there are \(n\) additions
to form the \(s_j\), \(n\) prefix multiplications, one addition to \(Z\),
\(2n\) numerator multiplications, \(n\) independent-side numerator additions,
and \(n\) suffix multiplications. Each enumerated bit is one in exactly half
the configurations. Hence

\[
 C_{\rm all}=T+M(6n+1)+mM/2.
\]

The last term is defined as zero for \(m=0\).

For a strict subset query, let \(a=|Q\cap A|\), \(b=|Q\cap B|\), and let

\[
 s(Q)=\begin{cases}
 0,&b=0,\\
 n-1-\min(Q\cap B),&b>0,
 \end{cases}
\]

where \(B\)'s local indices are \(0,\ldots,n-1\). This is the exact number
of suffix multiplications needed in each configuration: all suffix factors
strictly to the right of the earliest requested independent variable. The
projected count is

\[
 C_Q=T+M\bigl(2n+1+3b+s(Q)\bigr)+aM/2.
\]

Separately, the query-specific recovery counts are

\[
 \text{numerator additions}=aM/2+bM,\qquad
 \text{numerator multiplications}=2bM,\qquad
 \text{suffix multiplications}=s(Q)M.
\]

Again the enumerated-side term is zero when \(m=0\). The public integration
splits components before invoking the stream and normalizes each component's
local query. Its all-variable local case uses \(C_{\rm all}\), since it
deliberately preserves the legacy final suffix multiplication, although that
final product is not consumed. If a low-level caller directly invokes the query
ABI with a complete local mask, the projected formula still applies, with
\(s(Q)=n-1\) when \(n>0\); that is a different ABI choice. Counter tests can
check these formulas against the native execution without relying on timing.

For fixed orientation and evaluation order, nested queries have nonincreasing
arithmetic counts as variables are removed. The shared term \(T+M(2n+1)\)
cannot be removed by numerator projection. This is why a tiny query can remain
hard on a large or highly coupled model.

## 5. Admission without refitting the rate

The preceding public policy admits a bipartite component using scheduling units

\[
 S_{\rm all}=2^m(m+n),
\]

with a frozen rate. Those units were never a literal count of the native
arithmetic primitives. To preserve that unit convention while accounting for
query projection, use

\[
 S_Q=\left\lceil S_{\rm all}\frac{C_Q}{C_{\rm all}}\right\rceil
\]

for a projected component, retain exactly \(S_{\rm all}\) for the all-variable
case, and add component units. Use integer arithmetic for the ratio and ceiling.
Keep the existing rate, request deadline, memory policy, addressability limits,
and event-count admission. No instance-specific threshold or measured outcome
enters this formula.

The count ratio is an interpretable scheduling heuristic, not a certified
runtime model. It assumes saved arithmetic is informative about relative cost;
loop branches, cache behavior, process launch, source parsing, conversion,
compilation, and output assembly are not thereby priced exactly. In particular,
one must not call \(S_Q\) a guaranteed physical-operation budget or claim that
reducing it guarantees proportional speedup. Record literal counts and
scheduling units separately.

Memory is not discounted merely because fewer numerators are requested. The
stream still maintains the same conditional trees and global denominator work;
this implementation may also retain full-length output storage. Any future
memory reduction needs its own ownership and admission analysis.

The scope-based planner and executed stream must agree on bipartition
orientation, sorted local indices, and query membership. Exact support reduction
may change the eventual component structure; any difference between a
source-scope forecast and the executed reduced plan must remain inspectable.
A forecast is never evidence that the source has positive mass or that a
requested accuracy has been attained.

## 6. Contract and evaluation implications

Projection removes unnecessary recovery, not uncertainty. It does not consume
PAC risk, change epsilon, normalize only over requested states, or convert a
deterministic rounding enclosure into a strict exact result. Exact-only
contracts still require an accepted exact certificate; requests with delta zero
still prohibit PAC publication. All deadline, cleanup, inventory, resource, and
final publication checks continue to apply.

The useful smoothsort interpretation is an empirically testable adaptation:
the same public engine and fixed policy can choose a different computation when
the requested coordinates or contract changes. For a fixed stream plan, the
projection theorem gives a real arithmetic-work monotonicity statement. For the
whole switchboard it gives no competitive ratio, global optimality, runtime
monotonicity, or guarantee of a smooth performance curve across route changes.
Those larger properties must be measured and any counterexamples reported.

The implementation should distinguish three claims in evaluation:

- **Algebra/certificate preservation:** exact reference truth is enclosed;
  requested native values and labels match a full-output run on fixed plans;
  zero evidence, aliases, evidence, and disconnected components remain sound.
- **Mechanism:** measured native recovery counters match the formulas, the
  planner exposes the projected units, and the worker executes the priced
  query projection. A fixed-route comparison isolates projection from dispatch.
- **End-to-end utility:** a committed untuned policy improves or preserves
  completion and cost on the external suite under identical contracts and
  resource accounting. Compare requested answer sets, distinguish deterministic
  and PAC guarantees, and report full-marginal regressions separately.

An external libDAI comparison should include its full cost for answering the
same requested query. If libDAI's configured junction-tree driver internally
computes all marginals, disclose that behavior; it is not a proof that every
possible query-specialized libDAI implementation has the same cost. Belief
propagation convergence alone is not a replacement for a certified-error
contract. Previously exposed inputs remain exposed; altered queries on them do
not create an unseen model evaluation set.

## 7. Prior work and limits

Darwiche's differential formulation represents probabilistic inference using
arithmetic circuits and retrieves probabilistic queries through evaluation and
derivatives. Chavira and Darwiche show how variable elimination can compile such
representations while exploiting local structure. These are relevant foundations
for the general separation between shared normalization and query recovery.

- Adnan Darwiche. *A Differential Approach to Inference in Bayesian Networks*.
  Journal of the ACM 50(3), 2003, pp. 280–305.
  DOI: <https://doi.org/10.1145/765568.765570>.
  Author-paper copy read for this note:
  <https://people.cs.pitt.edu/~milos/courses/cs3710/readings/differential-darwiche.pdf>.
- Mark Chavira and Adnan Darwiche. *Compiling Bayesian Networks Using Variable
  Elimination*. IJCAI 2007, pp. 2443–2448.
  Official proceedings: <https://ijcai.org/proceedings/2007/393>.

The count formulas and certificate-preserving projection above are derived for
this library's existing stream, not attributed as new general inference theory
to those papers. They do not resolve dense generic cyclic inference, establish
a new mixing bound, improve an importance-sampling envelope, or prove intrinsic
optimality of the switchboard. Their immediate value is to make an existing
certified method genuinely query-sensitive and make dispatch consistent with
that method's execution.
