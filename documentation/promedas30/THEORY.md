# Two-cause enclosure: theorem, regime, and remaining gap

Status: constructive research candidate. The unrestricted Promedas quadratic
goal is not proved. The public inference runtime is unchanged.

## Model and certificate

After checking the original conditional tables, condition on any observed or
deterministic independent roots. Their original evidence mass remains an
explicit scalar C. The remaining R roots D_i are independent Bernoulli(p_i).
For finding j the failure probability is

    q_j(D) = lambda_j product_i theta_ji ** D_i.

Repeated occurrences multiply into theta_ji. Root observations and fixed active
roots are absorbed exactly into the interpretation, with outward enclosures in
numerical execution. All positive findings remain in E. All original queried
accumulators are retained through their required chain prefixes.

Let A={sum_i D_i <= 2}. Compute Z_A=P(E,A), and for every query X compute
N_A=P(X=1,E,A). Let U be any checked upper bound on P(E,A^c). Then, for Z_A>0,

    N_A/(Z_A+U) <= P(X=1 | E) <= (N_A+U)/(Z_A+U).

Proof: write the omitted denominator as t in [0,U] and omitted numerator as
n in [0,t]. Extremizing (N_A+n)/(Z_A+t) gives the displayed bounds. The formula
retains normalization; a small prior tail by itself never justifies an answer.
The common width is U/(Z_A+U) in exact arithmetic. Outward arithmetic expands
this interval, and publication checks the actual expanded width against 2 eps.
Every successful answer is deterministic: delta is not spent or recycled.

This is a sufficient, general numerical regime, not a statement about every
noisy-OR parameterization. Its exact-arithmetic completion condition is
U <= 2 eps Z_A/(1-2 eps), with a strict margin needed for rounding/publication.
Admission is determined by original probabilities and verified mass, never by
model identity. All original cases, including failures, stay in the panel.

## A quadratic-cost upper bound on the omitted region

T=P(A^c) is computed by a positive four-bin Bernoulli-count recurrence.
For a singleton or pair J of findings, compute

    T_J = E[1_(A^c) product_(j in J) q_j(D)].

Then P(E,A^c) is bounded by each of

    T;  T-T_j;  T-T_j-T_k+T_{j,k}.

Take the minimum upper endpoint. These are probabilities of the omitted region
intersected with zero, one or two positive findings; the other positive findings
can only decrease mass. No sign-based approximation is asserted without the
inclusion-exclusion identity for that explicitly bounded event.

To compute T_J, put o_i=p_i/(1-p_i), t_i=product_(j in J) theta_ji,
A_0=product_i(1-p_i), u=sum_i o_i t_i, v=sum_i(o_i t_i)^2. The tilted total mass
is product_i[(1-p_i)+p_i t_i]; its retained mass is

    A_0 [1 + u + (u*u-v)/2].

Their difference, multiplied by product_(j in J) lambda_j, is T_J.
Only roots incident to J change the baseline u,v or total product. Summed over
all singleton/pair J, the number of touched incidences is at most M E_c, where
E_c is the number of distinct root/finding incidences and M the findings count.
Outward subtraction handles cancellation; unresolved divisors cause refusal.

## Shared retained summation and original-coordinate recovery

There are K=1+R+R(R-1)/2 retained assignments. Each root occurs in exactly R of
them. Start with the all-inactive likelihood product. Each assignment updates
only findings incident to its one or two active roots. Maintain the number and
XOR index of exact zero likelihoods separately from the product of nonzero
likelihoods; no division by zero or per-assignment scan of all findings occurs.
The total number of changed-finding visits is <= R E_c.

Requested root numerators receive at most two updates per assignment. For a
queried chain j, H_j=sum_(D in A) P(D)P(E_without_j | D). Its untouched
contribution is recovered from the common retained sum; only assignments that
touch j need corrections. Exact-zero contributions are accounted for separately.
For an accumulator g, let a_g(D) be its prefix failure probability. Because
g=1 implies terminal j=1 in this checked chain representation,

    N_A(g=1) = H_j - sum_(D in A) P(D)P(E_without_j|D) a_g(D).

Walk the shared prefix once. Updating root i changes only its R retained
assignments. Fixed active roots multiply a common prefix scalar. A repeated
root updates the same states again. All requested gates in a chain share the
running sum. This covers internal original coordinates, not just disease roots.

## Work theorem and exactly what it establishes

Let L_Q be the total requested prefix length and q the output coordinates.
The schedule performs

    O(S + R^2 + M^2 + R E_c + M E_c + R L_Q + q)

arithmetic and indexed-container operations, where S is source table entries
plus scope references. R,M,E_c,L_Q,q are each O(S+q). Thus this schedule has a
quadratic abstract-operation bound. The implementation checks the sharper
incidence bounds and the conservative predeclared directed-endpoint envelope

    B(s) = 4096 + 256 s + 256 s^2,
    s = source entries + scope references + requested coordinates + 1.

The scaling contract fixes epsilon=1/200 and delta=0. This is quadratic in
the encoded graph/query size, not necessarily in the count of causes alone:
the dense controls have S=Theta(R^2), and their measured arithmetic grows
approximately cubically in R. Allowing arbitrarily long accuracy encodings
would require including their bit length and the resulting publication width
in the cost model; no bound independent of that input is claimed here.

The constant is a conservative count of the fixed instruction sequences per
scheduled visit, not a fitted timing coefficient. The plotted endpoint count
does not include Python control instructions; the whole-process VM observer
reports those separately. The bound does not price opaque C interiors as one
physical CPU instruction.

For example, a retained assignment uses at most 16 endpoint operations outside
its affected incidences; a changed likelihood uses at most 10; a tilted-tail
incidence at most 24; a recovery-state visit at most 12; and a prefix-state
update at most 6. Each singleton/pair tail also has a constant sequence of at
most 28 operations, which is why the M^2 term remains even for empty incidences.
Source conversion, prefix setup, publication and the four-bin recurrence add
linear terms. These bounds fit the displayed conservative 256 s^2 envelope.

Precision is planned as p=256+2 bit_length(S+2n+1), independently of query scope.
Input scalars are checked to have <=512+bit_length(S+n+1) numerator/denominator
bits, so the domain accommodates probabilities such as 1/R as size grows. All interval
endpoints are MPFR values at p bits; rational inputs are explicitly converted
outward into MPFR before any arithmetic. Exponents, underflow and overflow remain
checked. With O(log s)-bit words and the stated bounded-input domain, p occupies
O(1) words, giving a quadratic word-RAM schedule. In a bit-operation model the
arithmetic bound is O(s^2 * cost(p)); a strict quadratic *bit* bound is NOT proved.
The measured records retain actual p and opaque-call counts. Original scalar
validation uses exact rational identities; it is not silently counted as MPFR.
Output intervals are compacted outward to a fixed dyadic grid chosen from eps.

The theorem bounds computation even when the tail certificate refuses. Refusal
is not a completed answer and cannot be used to claim a successful scaling
curve. A whole-engine end-to-end theorem also needs a bounded admission policy,
process/planning/verification costs, and useful completion coverage. Those are
not implied by this research kernel's bound.

## Nonvacuity and limitations

The frozen synthetic sequence has one cause that makes all findings certain
when active (prior 1/16), and total ordinary-cause prior mean <=1/64. Its retained
mass is at least (1/16) P(no ordinary cause), bounded away from zero uniformly in
size. Its omitted tail is bounded by

    (1/16) mu^2/2 + mu^3/6,  mu <= 1/64,

using elementary union bounds on distinct active-cause pairs/triples. Their
ratio is below the eps=.005 requirement uniformly in size in exact arithmetic.
Both root count and dense finding overlap grow. This proves a nonempty growing
certifiable regime for the mechanism. It is an explicitly synthetic regime;
it is not evidence of novel tractability for all real Promedas inputs.

Prior-small / posterior-large cases remain a real obstruction. Three mandatory
distinct causes already defeat a two-cause truncation, even with arbitrarily
small priors. The negative control must refuse, not claim zero evidence.
Increasing the truncation order blindly would lose this quadratic work proof.

Searching likely diagnoses and bounding unexplored mass is established work,
not claimed as a new inference principle. See Henrion (1991), discussed in
Jaakkola and Jordan (1999), sections 1 and 5:
https://www.cs.cmu.edu/afs/cs/project/jair/pub/volume10/jaakkola99a-html/node1.html
The contribution under test here is the explicit sparse shared schedule,
original-coordinate recovery, independently checked tail enclosure, and measured
coverage in this library. The broad breakthrough requires more than this first
candidate.
