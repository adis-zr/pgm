# Two-sided recovery pricing

This prospective refinement applies only when the existing caller explicitly
enables `bound_first`. The private `prepare_recovery` default remains `False`.
It changes the order and amount of structural pricing, not recovery arithmetic,
global mass work, the sampling prefix, or any publication rule.

For a completed, strictly positive shared recovery over every boundary row,
let `B` be the product of boundary cardinalities. Let `E` be the union of the
actual source-factor scopes after removing boundary variables, intersected with
the unique interior elimination order. Each variable in `E` survives until its
own nonempty forward bucket. If that bucket has output volume `O`, its sum
reduction contributes `(card[v]-1)*O` additions and the output rescale contributes
`O` multiplications. Since `O >= 1`, a lower bound on the declared four-category
primary score is

```
shared_lower_bound = B * sum(card[v] for v in E)
mul_lower_bound = B * len(E)
reduction_add_lower_bound = B * sum(card[v] - 1 for v in E)
div_lower_bound = ldexp_lower_bound = 0
```

There is no extra scalar operation per bucket: shared rescaling uses `exp2`,
which the existing work schema counts as auxiliary work. Source rescaling,
products, reverse recovery and other mandatory work are deliberately omitted
from this conservative bound. An interior variable absent from every source
scope contributes zero. Repeated source membership contributes only once.

The source union is accumulated during the existing validated source-scope and
provenance pass; no second factor/trace scan or tape compilation establishes
the bound. The scalar record binds the existing input fingerprint and demand
fingerprint. The latter includes source, query, reduction, cardinalities,
boundary, order and requested columns. All cardinalities, boundary products,
partial sums, scaled counts and total scores stay within the existing unsigned
63-bit count domain. Invalid or unavailable bounds do not become exact scores.

When the validated legacy lower-bound evidence reports exactly zero guaranteed
replay eliminations, positive inputs permit exact legacy pricing first under
the same prospective scratch reservation and absolute planning cutoff. This
condition only chooses inspection order; it is not an estimate of elapsed
time. If the complete legacy score is no larger than the shared lower bound,
the already admissible incumbent preference resolves the comparison, including
a tie, without constructing a shared kernel. Otherwise shared construction and
the existing exact comparison continue. A completed legacy inspection is never
repeated. Other positive demands retain shared-first pricing and the earlier
strict legacy-bound shortcut. Empty demand and zero/nonpositive branch choices
remain unchanged.

The diagnostic uses `shared_lower_bound` and
`exact_shared_inspection="SKIPPED_INCUMBENT_BOUND"`. The decision exposes
`shared_score_lower_bound` while the exact `shared_score` and physical shared
record remain null. No compiler failure is invented. The complete exact legacy
record, including its replay-array reserve, remains necessary for aligned
materialization; neither lower bound prices memory or substitutes for a
numerical enclosure.

Before collecting the source union, the existing transaction admits temporary
metadata of `4096 + 512*(len(cards)+len(boundary)+len(order))` bytes. It also
admits a separate retained 4096-byte scalar-record allowance before record
construction. The helper retains no source union, copied scope inventory or
numerical array. Its temporary reservation is released only after helper and
handled-exception frames are gone. The record remains under the plan owner,
or the existing bounded attempt-diagnostic owner after the plan closes.
Absolute expiry, invalid binding and unexpected exceptions retain their
existing refusal behavior. Optional local refusal still leaves the enclosing
incumbent recovery path available.

This is a bound on a declared partial scalar-operation heuristic. It makes no
claim about whole-work dominance, workspace savings, elapsed time, or recovery
of any historical benchmark loss. Existing numerical, range, memory,
execution-deadline and global-proof guards still decide whether an artifact
can be materialized and adopted.
