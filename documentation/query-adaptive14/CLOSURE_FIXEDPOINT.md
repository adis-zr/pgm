# Stop after a stable quotient of GAC-closed support

The closure loop previously compared the post-quotient size tuple with the
pre-GAC tuple. GAC already runs to its own fixed point. If GAC deleted states
but the subsequent quotient was an identity, that comparison forced another
complete GAC and quotient pass without changing the model.

The comparison point now follows GAC and immediately precedes the quotient.
The existing tuple is sufficient for this implementation: the quotient never
adds variables, domain states or factor occurrences. Removing a fixed variable
or merging a nontrivial bijection component strictly reduces the number of
variables; inconsistent cycle states strictly reduce the domain-state count;
extracting constants strictly reduces the number of factors. Equality of all
three counts therefore excludes every such operation. Each surviving variable
then has its own identity map, and substitution only sorts factor axes. That
permutation preserves the already established GAC fixed point and all pair
projections, so another quotient cannot discover a new relation.

Any quotient that changes those counts still forces another iteration. This
includes relations exposed by a preceding substitution, singleton states left
by cycle filtering, and extracted scalar factors. The round ceiling continues
to bound quotient passes; reaching the ceiling without this fixed-point test
still raises `ClosureRefused`. A GAC-only reduction can now complete with a
one-round allowance because its quotient already establishes the fixed point.
No partial closure or caught refusal becomes an accepted result.

The motivating saved OD43 trace has one GAC pass deleting 60 states and no
quotient relation, constant extraction, cycle deletion or row deletion. It
then repeats 34,650 exact local entry checks in an unchanged second quotient.
This identifies redundant work in that saved trace; it is not a prospective
runtime or deadline-coverage guarantee. The repair is independent of graph
family, weights, query inventory, and measured rates.

Exact support and all source weights remain unchanged by this stopping rule.
Nonempty local support still does not establish positive global mass. Controls
independently enumerate source and reduced weights, all singleton numerators
and global normalizers, including zero weights, evidence, reversed and weighted
relations, duplicate occurrences, scalars and cases requiring later rounds.
Injected deadlines must refuse atomically without mutating the source model.
Numerical qualification is separate and root-supervised.
