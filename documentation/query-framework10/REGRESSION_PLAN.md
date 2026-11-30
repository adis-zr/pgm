# Query framework regression

This verifies the shared query/problem and planning boundaries against published
main `53fd594`. It does not retune or compare new inference algorithms. Freeze
the candidate's clean committed identity before setup and measurement.

Reuse the complete exposed external suite (61 all-marginal contracts) and its
60 frozen query contracts. Run two adjacent, identically seeded baseline and
candidate pairs per contract, reversing their order in the second repetition.
Run libDAI junction tree and belief propagation once per contract, after the
first PGM pair. Total: 726 cells. All inputs are exposed. The original per-cell
deadlines, memory contracts and comparator options remain unchanged.

Charge setup and all cells by unique terminal supervisor receipts against a
6,000-second ceiling. Reserve each next outer allowance plus two seconds for
terminal cleanup; stop incomplete when this does not fit;
never retry an incomplete launch or silently continue an exhausted budget.
Keep native builds and setup smokes separate from scored cells. Source, native,
input, compiler, interpreter, comparator and protocol identities are frozen and
checked around each cell. Archive executed native/comparator artifacts.

Reconstruct validation from raw outputs and receipts. Check original-coordinate
geometry, risk allocation, positive mass, resource cleanup, input identities,
publication clocks, deterministic/PAC cross-arm consistency and available
libDAI junction-tree agreement. A libDAI nonzero exit or resource kill with
clean ownership is a censored nonanswer, never a point reference. BP is an
uncertified comparator. PGM resource kills supply no accepted rows.

Report complete and partial-coordinate preservation, complete-variable gains
and losses, and paired costs with censoring. Wall-clock differences are
descriptive; this two-repeat regression supplies no statistical noninferiority,
speed-dominance, unseen-generalization or automatic promotion claim. Any
observed loss remains visible for review. Fixed-work arithmetic identity is
qualified separately by the implementation controls and unchanged algorithm
source manifest; this harness never equates a timed run with fixed work.
