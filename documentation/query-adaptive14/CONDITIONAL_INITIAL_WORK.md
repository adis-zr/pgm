# Omit unused neighbor extrema from initial conditional bounds

Historical scope: this note records the storage-only wave before the separately
authorized `CONDITIONAL_ODDS_SYMMETRY.md` follow-up. That follow-up replaces
`_initial`'s arithmetic and its call to the cheap-extrema path; `_products`'s
default and optional contracts below remain unchanged. Claims here about
unchanged initial operation order describe this earlier wave, not the later
reciprocal construction. Its motivating evidence is preserved below.

This narrow repair was authorized after the preserved wave-B diagnosis and
before its own numerical qualification. It changes construction work, without
changing the conditional theorem, query order, rational operation sequence,
publication rule, deadlines, or allocation rates.

`conditional_bounds._products` computes accumulated lower and upper odds
products and also retains two matrices of individual extrema for every
neighbor. `_conditional_update` needs those individual extrema to replace one
neighbor's worst-case ratio with its fixed-state ratio. `_initial` uses only
the accumulated products and discards the individual matrices immediately.

Add a keyword-only `collect_extremes=True` argument to `_products`, preserving
its existing default return and behavior. `_initial` passes `False`. In that
mode the neighbor min/max matrices, their cell assignments, the duplicate
`hold(lo)` / `hold(hi)` reservations and dictionary insertions are omitted.
The third return remains an empty dictionary. No new mathematical operation
or source-family selector is introduced.

For a variable with `k` supported states and `d` neighbors this removes exactly
`2*d` matrix allocations, `2*d*k*k` retained matrix entries and `2*d*k*k`
`hold` calls during `_initial`. Each ratio division, min/max comparison,
lower/upper product multiplication, row sum and final reciprocal remains in
the same order with the same rational operands. This is a storage/construction
saving, not a reduction in rational-operation count or a claimed runtime bound.

Soundness follows directly from the data dependency. For state `a`, the
conditional denominator is the sum over states `c` of the unary odds times
the product of neighbor odds. The accumulated products still use exactly the
same per-neighbor minima and maxima. Those temporary extrema are consumed by
the same two multiplications before the loop advances. Keeping copies in
separate matrices cannot change either accumulated product or the initial
reciprocal bounds. Later propagation still calls `_products` with its unchanged
default and therefore retains all required neighbor matrices.

The full `_prepare` pass remains mandatory. Evidence restriction, duplicate
factor multiplication, unary-zero support removal, strictly positive supported
pair entries, unrelated components and the global Cartesian positive-mass
witness are unchanged. A missing local or global mass proof is not replaced
by an empty extrema dictionary. Deadline polls remain inside every exact
ratio/comparison/product operation; only polls belonging to the omitted
allocations disappear. Bit-growth admission is unchanged. Completed requested
rows still use the original atomic `_commit` ownership and survive the same
typed later refusals. The smaller computation arena is released by the same
solver cleanup.

The motivating saved query `1jer/all8` had zero conditional-neighbor updates
and zero completed propagation passes in all six candidate/held cells.
Candidate initial-variable counts were 49/45/41 against 50/50/46; common
published rational rows were identical, while candidate subset losses were
3/13/27. These observations locate time spent on initial construction; they
do not establish how much elapsed time the omitted allocations consumed or
promise that this repair reverses a timed loss. The preserved details are in
the wave-B mechanism audit. No model name or measured rate enters the code.

Controls record actual matrix/hold calls and every admitted exact operation,
require default/cheap product equality and full-solver bound parity, compare
against independent joint/conditional rational truth, and retain a real
neighbor-propagation case. Additional controls cover mixed cardinalities,
reversed and duplicate factors, evidence/unary zeros, factorless variables,
unrelated zero mass, insufficient memory and expiry after an earlier commit.
No test, inference, import or build was executed by the implementer; numerical
qualification belongs to the serialized root-run evidence.
