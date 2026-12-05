# Work model and the scoped amortized statement

## What is actually counted

The ledger has separate units. `vm_instructions` counts executed CPython 3.12
instructions, including integer operations, comparisons, control flow and
stdlib Python work. Its disaggregated opcode counts sum exactly to its total.
It is not a count of retired CPU instructions. `c_call_boundaries` records
calls into C and, for builtin containers/text, the observed first-argument
length. Those lengths are element/character observations, not inferred CPU
work. C callees remain opaque unless a dedicated counter covers their interior.
The native contraction kernel supplies actual floating additions,
multiplications and visited rows; these are separate from VM instructions.
VM calls into that kernel and its arithmetic must not be summed as equivalent
operations. The ledger explicitly preserves this nesting.

Rational operations record executed constructor/arithmetic/comparison entries,
numeric operand/result bit lengths and a histogram. Text construction inputs
are not mislabelled as numeric bits; the constructed result supplies the exact
numeric width. Operand limb products are a size statistic, not a measured
bit-operation count or an assertion about CPython's multiplication algorithm.
The signed executor's common-denominator and accumulator sizes supplement these
observations for integer intermediates outside Fraction operations.

The meter counts every owned Python process from its observer bootstrap to the
last application atexit callback. It emits a start and terminal receipt per PID.
Pre-observer interpreter bootstrap is represented by a process-start unit, not
silently represented as zero instructions. Kernel/OS service time, interpreter
C implementation details and uninstrumented native library internals are
outside the VM abstraction. A complete ledger means complete process coverage
at this declared boundary, with opaque calls retained; it is not a complete
bit-operation or machine-instruction trace. A missing terminal receipt is
incomplete accounting even if a partial answer survived.

Subsystem attribution is exclusive: source, planning, representation
recognition, numerical execution, validation, publication, supervision/control,
and startup/imports. Standard-library Python inherits the calling subsystem.
This is attribution by code responsibility, not chronological timer spans.
The startup bucket also contains entry scaffolding that has no more specific
owner, including argument parsing in the existing forced-route wrapper. It is
not a measurement of fixed interpreter-import cost alone. Forced-route totals
include that wrapper; automatic totals use the ordinary CLI. Compare like entry
points across revisions and use numerical counters to isolate algorithmic work.
Supervision work depends on polls and therefore can vary with elapsed time.
Both total and numerical work are shown; polling is never discarded from the
end-to-end ledger. The observer changes no clocks, budgets, certificates, plans
or confidence shares. Its overhead can still change a time-sensitive decision,
which is why schedule matches and unmetered preservation are checked separately.

## A previously hidden bulk operation

The signed executor copies the R root factors once for each queried chain and
each subset excluding that chain's finding:

    tt = list(factors[mask])

For c requested chains this copies exactly `R*c*2**(m-1)` element references.
The old `prefix_steps`/`work_touches` fields did not count these copies. They
also are not all scalar arithmetic operations. The new C-call volume ledger
exposes the copies without changing the executor. This is an implementation
cost of the retained method, not a lower bound for inference.

## Query-sharing theorem for this execution schedule

Fix an admitted recognized model and evidence. Let m be its positive findings,
R its roots, r(Q) its requested unobserved roots, g(Q) its requested accumulator
variables, c(Q) their distinct chains, and L(Q) the sum of the necessary chain
prefix lengths, including each prefix's initial root. Count one unit for each
root recovery visit, prefix visit, requested-accumulator addition, terminal
correction, final subtraction, and copied root reference. Then beyond the
unchanged global evidence computation the exact scheduled visit count is

    V(Q) = r(Q)*2**m
         + (L(Q) + g(Q) + c(Q) + R*c(Q))*2**(m-1) + g(Q).

This is a declared heterogeneous visit count, not a claim that all units have
equal physical cost. Its components are also reported separately. For m=0,
there are no finding chains and only the root term remains.

Each requested root contributes a fixed private set of visits. Each chain
contributes its longest demanded prefix; shorter requested prefixes are already
included. Each requested accumulator contributes its own additions and final
subtraction. The root copy and terminal correction are fixed per touched chain.
Thus V is the nonnegative weighted size of a union of fixed work sets. It is
monotone and submodular: for A contained in B and a new coordinate q,

    V(A union {q}) - V(A) >= V(B union {q}) - V(B).

In particular V(A union B) <= V(A)+V(B). Computing a joint question pays common
evidence and shared recovery once instead of once per independently issued
question. This proves a within-request sharing/amortization statement. It does
not claim persistent reuse across API calls. V(Q)/|Q| need not decrease along
every arbitrary query ordering: adding a first deep-chain target can increase
the average. Root-only queries and repeated demand on an already covered chain
have distinct, predictable costs.

For fixed m and bounded arithmetic bit sizes, global subset construction is
O(R*2**m), in addition to reading/recognizing the source and constructing its
R-by-m coefficient matrix. The additional recovery is bounded by the displayed
counts. Increasing m retains a real exponential term in this implementation.
No monotone decrease in work with coupling strength is asserted: equal graph
shape can give equal visit counts but different integer widths, cancellation
or approximation difficulty. Stronger guarantees do not automatically cause a
different method to be selected.

## Claims explicitly left open

This is not a universal optimality, selector-regret or cross-method theorem.
Optional graph-search expenditure is still bounded relative to a time forecast,
not a proved number of useful operations. PAC cost adaptation and blind transfer
remain open. Completing the measurement milestone does not close those research
questions or reopen the accepted easy-case preservation milestone.
