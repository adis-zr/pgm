# A mandatory-work lower bound for legacy recovery

The preserved public pilot `recovery-preflight-binary-d` is valid and complete,
with both sources completing both query contracts. Its execution gate still
misses the adaptive 128-chain: optional legacy work inspection reaches its
owned cutoff before shared compilation. This observation motivates doing only
the comparison work needed to decide a representation. It does not establish
a numerical-kernel defect, elapsed-time dominance, or permission to enlarge a
deadline. Earlier pilots remain part of the evidence.

`recovery_work.LegacyLowerBound` accumulates a lower bound on the existing
four-category unit sum: multiplication, reduction-add, division and ldexp.
It receives an eligible snapshot union from the existing input-hashing pass.
It neither reads factor values nor replays eliminations. The caller must retain
the same source, query, reduction and trace binding, and establish the existing
strict-positive completed-execution precondition before using its result.
The optional `_input_hash` observer keeps the existing digest layout and
eligible occurrence order. It forms each union in that same pass, after the
memoized FT validation, without a new factor or floating-value scan. A typed
lower-bound refusal keeps its reason, disables observation, and still finishes
the complete input digest before the exact-comparison fallback.

For a requested interior variable `x`, let `U_x` be the union of the scopes of
the **actual retained snapshot occurrences** whose provenance belongs to the
block. Let `L_x` be the set of block interiors with later retained trace ranks,
and let `boundary` be the block boundary. Require

```
U_x - L_x == boundary union {x}.
```

This test is essential. It rejects absent requested variables, missing boundary
variables, earlier interior variables that would survive, and foreign surviving
variables. It preserves the old exact inspector's final-scope check without
executing that inspector. The supplied interior order must bind to distinct,
strictly increasing trace ranks, and every requested target must be observed
exactly once before a result can be returned.

For each distinct `y` in `U_x intersection L_x`, some current factor contains
`y`. Eliminating a different variable either leaves that factor alone or moves
`y` into the bucket's union-minus-eliminated-variable output. Consequently `y`
is still present when its own bucket is reached. No factor-value cancellation
removes axes in this replay implementation. With cardinality `c_y` and output
volume `O >= 1`, that step's mandatory primary work includes

```
reduction_add = (c_y - 1)*O
rescale_mul   = O
scalar_ldexp  = 1
total        = c_y*O + 1 >= c_y + 1.
```

Product work is nonnegative and omitted from this lower bound. Strict positivity
and successful range admission are necessary for the positive rescale branch;
the bound does not describe a zero branch or a computation that refuses early.
For cardinality one the reduction count is zero, while rescaling and ldexp still
give the claimed minimum of two.

After all later interiors are eliminated, the scope gate proves final volume
`Q_x = B*card[x]`, where `B` is the number of boundary assignments. Final FT
rescaling and aligned numerator storage each multiply all `Q_x` entries and
perform one scalar ldexp. They contribute at least `2*Q_x + 2`. Thus

```
H_legacy >= sum_x (sum_{y in U_x intersection L_x}(card[y] + 1)
                   + 2*B*card[x] + 2).
```

The record also separates conservative primitive lower counts: one rescale
multiplication, `card[y]-1` reduction additions and one ldexp per guaranteed
later bucket; two full final-table multiplication volumes and two ldexp calls
per target; zero lower-bound divisions. Repeated factor occurrences remain in
the input digest and numerical computation but must not count `y` repeatedly.
Scalar factors and disconnected scalar roots only add omitted nonnegative work.
Ordering can change omitted product cost without invalidating the bound.

For a binary chain of length 128 with a binary boundary, this formula gives
25,664. The existing shared-work closed form gives 9,686 primary units. These
are algebraic work counts, not observations of elapsed time. At length 16 the
bound is only 520 versus shared 1,174, so it cannot replace the existing exact
comparison. A last-variable singleton likewise remains inconclusive and must
retain the smaller incumbent when the exact comparison establishes it.

The intended decision rule compiles and prices shared work first, then selects
it without exact legacy pricing only when its exact primary sum is **strictly
below** the certified legacy lower bound. Otherwise the original exact
comparison remains available. A lower bound is never stored as exact legacy
work or a replay-memory forecast. In particular, a later explicit aligned
materialization still needs its own genuine workspace admission. Private
`prepare_recovery` defaults to `bound_first=False`, preserving exact legacy
pricing and its aligned-materialization contract. The adaptive attempt explicitly
enables bound-first pricing. An explicitly bound-first private plan that skips
exact legacy inspection cannot use the lower bound to materialize aligned
numerators; the existing missing-workspace refusal remains. Callers needing
that representation keep the default exact-pricing preparation. All actual
shared construction, numerical-error and output-lifetime checks remain
mandatory; failure returns to the existing incumbent path.
If the shared result is live when the bound is inconclusive, its source/tape
reservation remains charged while exact legacy inspection admits its own
temporary workspace. A failed shared constructor releases its reservation
after the caught exception scope before that fallback work begins.

The accumulator retains only cardinalities, boundary/target sets, trace ranks,
seen-target coverage and four aggregate integers. It does not retain per-target
unions, later-variable lists, factors, arrays or quadratic state. The parent
owns a 4 KiB scalar-record reservation and a temporary builder/one-union
reservation of `4096 + 512*(len(cards)+len(order)+len(chosen))` bytes. The latter
is released only after hashing and helper frames have returned; the bounded
record token stays with the plan owner. Collections are bounded
before copies; cardinalities, products and aggregate counts remain in the
existing 63-bit count domain. Constructor and observation loops poll the same
absolute owner cutoff. An observation validates its complete scope/count proof
before committing counts or target coverage, so a failed observation cannot
produce a partial bound record. Empty demand yields a zero local bound and
never substitutes for global mass work.

The new record schema is `legacy-recovery-lower-bound-1`, with `kind=LOWER_BOUND`,
`primary_lower_counts`, `declared_primary_lower_bound`, guaranteed replay
eliminations and target count. `complete_model` remains false. The missing
costs and unit weights of the existing scheduling heuristic do not change.
A settled comparison records `exact_legacy_inspection=SKIPPED_STRICT_BOUND`:
its exact `legacy_score` stays null and `legacy_score_lower_bound` is separate.
The decision rechecks the lower-bound schema, kind, input fingerprint and
primitive sum against the same demand. This is no construction bypass or
additional numerical guarantee.
Independent controls must compare the bound with the frozen exact walker,
exercise the strict/inconclusive/singleton decisions, reject malformed scopes
and trace ranks, preserve duplicate-occurrence semantics, and check deadline,
overflow, coverage and ownership behavior. No numerical qualification was
performed by the accumulator implementer.
