# Review against the query and property principles

This is a source review of the repaired query path and dense-panel definitions,
not another numerical experiment or a claim of a complete architecture overhaul.
The mathematical boundaries are summarized in [PROPERTY_CONTRACT.md](PROPERTY_CONTRACT.md)
and [THEORY.md](THEORY.md).

**One supported inference entry point is present.** `pgm.infer`, implemented in
`src/pgm/api.py`, accepts a question, evidence-bound model, resources and permitted
guarantee. Its public signature has no backend or scheduling-policy selector.
The controller builds an immutable `QueryProblem`, and each worker reconstructs
and checks its source/contract fingerprint. Internal adapters, research solvers
and the private historical-policy API still exist; they are not additional
supported public inference choices. The public query family currently consists
of singleton marginal coordinates, rather than every possible PGM query type.

**The switchboard uses properties with different evidential roles.**

| Property or record | Actual source and role | Boundary |
| --- | --- | --- |
| Domains and evidence | Declared cardinalities and exact evidence restriction | Binary/multivalued domains do not imply sparsity or rank |
| Support hints | Exact lexical zeros and evidence-compatible positive source rows in `planning/features.py` | Scheduling hints; backend reduction rechecks exact bound values |
| Graph structure | Conditioned scopes, components, forest/bipartite checks and factor occurrences | Topology/addressability checks do not certify numerical answers |
| Physical work | Cardinality-sensitive volume of a chosen elimination order and demanded reverse closure | A heuristic admission price, not minimum treewidth or a runtime guarantee |
| Rank in reviewed exact constructors | Rational RREF in layered recognition; GF(2) elimination in affine-support compilation | Different algebraic objects and fields; neither is inferred from sample absence |
| Query demand | Original coordinate identities and selected variables | Reduces response/reverse work while retaining model-wide obligations |

`planning/decisions.py` records these distinctions explicitly: source zeros do
not imply sparse intermediate tables; minimum treewidth remains unknown; an
execution certificate is required. The sole `numpy.linalg.matrix_rank` use found
in the source scan is a quotient cost-model regression diagnostic, not authority
for exact inference reduction. The reviewed public paths do not promote empirical
support or a numerical rank threshold into an exact model property.

**The query-specific work is conservative.** `planning/problem.py` deliberately
keeps the original factor inventory; the question is not treated as permission
to discard unrelated components. `planning/computation.py` preserves forward
operations and root factors while selecting the consumer-ancestor closure needed
for requested reverse computations. Block recovery retains full-state response
families for selected variables and fixes their simultaneous PAC allocation before
sampling. The follow-up retires only repeated inversion of already accepted rows;
it continues all response, weight and accumulator work.

Native/block contraction retains the appropriate global normalization work.
Conditional-bound fallback instead proves positive full-model mass independently;
it does not claim to compute the partition function. Support reduction's nonempty
output alone is explicitly not that witness, and a `BAYES` header alone does not
establish normalized CPT semantics. The common publication boundary requires
positive mass, original inventory/binding, rational enclosure geometry and a
simplex-feasible interval box, in addition to resource and guarantee checks.

**The dense panel separates support from rank by construction and exact checks.**
Its full-support rank-one clique uses pair tables `[[2,3],[4,6]]`; all entries are
positive and every 2-by-2 minor vanishes. Its sparse equality clique uses
`[[1,0],[0,2]]`, which has zeros and ordinary matrix rank two. These are separately
reported structural controls. `properties()` recomputes zeros and rank-one minors
from exact parsed factor values and marks `population_claim=False`. Tests also
distinguish a tiny rank-breaking perturbation from rank one, a tiny positive value
from zero, and the all-zero matrix from rank one. Generic dense inputs receive no
presumed low-rank or sparse-support label. Tiny and structural oracle truths are
enumerated from the serialized rational model. None of these controls establishes
generic dense performance, and libDAI comparison retains its separate numerical
and guarantee interpretation.

The repair improves optional-work survival, deadline ownership, sequential memory
accounting and reuse of existing checked computations. It introduces no dense
family dispatch, fitted rate, new rank-based execution engine or general minimal
query-subgraph extractor. A property-aware path already existed; this work repairs
specific boundaries within it.

Finally, the supplied factor tables define the inference target. A prior can
already be represented through those model values or constraints, but there is no
new subsystem for distinguishing empirical estimates, symbolic priors and
population claims, or for composing and updating such assumptions. An unobserved
sample state is not automatically impossible; prior/model assumptions do not erase
observations. This review supports keeping those meanings separate and makes no
claim that the broader prior/provenance architecture has been implemented.
