# Price only the explicitly selected stream method

This change removes unused planning from `core._discover_component` when its
caller has already selected `route='stream'`. The old path built and priced a
support elimination order and tried a geometry-derived order, then returned the
requested stream method regardless of those prices. The stream executor and its
exact rational fallback never read that order. The fixed method now records
`order=None`; its discovery record states that support was not priced and makes
no minimum-among-methods claim. Automatic, DAG and support discovery retain the
original code and candidate comparison.

The stream forecast remains

\[
2^{\min(|A|,|B|)}(8|V|+4)+\sum_f |f|.
\]

The same variable order, adjacency insertion, bipartite coloring and global side
counts produce the same value. As before, a nonbinary, nonbipartite or higher
arity input has no stream forecast and reaches the existing execution refusal;
the discovery helper supplies neither a source-validation certificate nor a
positive-mass witness. Mandatory recognition checks the caller's absolute
deadline at entry, phase boundaries, and at most every 256 vertex, factor,
adjacency, queue or forecast visits. There is no later deadline or additional
allocation. A CQR verifier's shorter supplied deadline is respected as supplied.

The execution and exact fallback receive the same model, query mask and deadline.
The support reduction, component split, zero-mass checks, all-component
normalization, alias/evidence decoder, numerical range/width checks and original
output verification remain in place. In particular, an unqueried component must
still establish mass. The fixed stream route cannot select the original-model
DAG using a reduced forecast: that alternative is constructed only for `auto`
and `dag`. CQR's replay of a recorded stream component benefits from the same
skip; its initial automatic discovery still compares methods, and replay still
checks the rows, component partition, native-use facts and binary provenance.

This uses an explicit method choice and graph/domain properties. It makes no
support-versus-rank identification, draws no support conclusion from sampled
zeros, and changes no prior or empirical semantics.

The new controls copy the pre-change discovery function from `3ac9c70`, forbid
all unused planners on forced stream paths, and compare real execution with
that reference for full, selected and empty query inventories, weighted aliases,
evidence, scalar factors and disconnected components. A separate flat rational
enumerator checks the requested original answers. The controls retain native
normalizer bits/exponents and counters, exercise the exact numerical fallback,
invalid source/graph and zero-mass refusal, injected recognition expiry, terminal
executor expiry, and recorded CQR replay. Other-route discovery is compared
against the frozen reference, including optional pricing timeouts and inherited
DAG plans.

These are prospective mechanism and equivalence controls. They establish removal
of order search and geometry pricing on the fixed route when executed; they do
not assert a measured wall-time gain, recovery of a particular regression, or
dominance for every finite deadline. This slice does not include the separate
native leaf-invariance change or proposed recovery trace-copy improvements.
