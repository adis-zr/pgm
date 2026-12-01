# Initial conditional odds: exact reciprocal reuse

This prospective follow-up changes only the initial exact conditional envelopes
in `algorithms/structural/conditional_bounds.py`. It follows the separate
unused-extrema storage change in `CONDITIONAL_INITIAL_WORK.md`; that change's
`_products(..., collect_extremes=False)` behavior and the default full-extrema
contract remain available and unchanged. Neighbor propagation still uses the
default full-extrema path. No timing limit, model identifier, query ordering,
publication gate, or risk allocation changes.

## Why the work is redundant

`_prepare` finishes the full-model support check before any initial row. On the
supported Cartesian domains, unary weights and every retained pair entry are
strictly positive. This includes duplicate pair factors, reversed source axes,
conditioned factors, and components unrelated to the query. It establishes the
same global positive-mass witness as before.

For supported states a and c of v, write

    L[a,c] = unary[c]/unary[a] * product_u min_s pair(c,s)/pair(a,s)
    U[a,c] = unary[c]/unary[a] * product_u max_s pair(c,s)/pair(a,s).

Positivity gives L[a,a] = U[a,a] = 1, and

    L[c,a] = 1/U[a,c],     U[c,a] = 1/L[a,c].

The new initial path scans neighbor states only for a<c, retaining the previous
factor and state order for that orientation, then obtains reversed entries with
two exact reciprocals of the complete products. It forms the original row sums
and inverse sums in the original supported-state order. Completed Fraction
endpoints therefore equal the previous full-square construction exactly.

If v has no neighbors, its marginal is exactly its normalized unary row.
The initial path sums the supported unary weights once and divides each weight
by that sum. It allocates two separate output lists and no odds matrices.
Full-model support admission still precedes this shortcut: a disconnected zero
factor or unsupported hard pair zero cannot be canceled by local normalization.

## Declared work

Let k be v's supported cardinality, d its degree, S the sum of supported
neighbor cardinalities, and m=k(k-1)/2. Counts below are actual admitted scalar
rational operations in the initial function; preparation, allocation, polling,
publication, and subsequent propagation are excluded.

| Positive-degree initial work | Previous cheap-extrema path | Reciprocal path |
|---|---:|---:|
| Divisions, including final row inverses | k²(1+S)+2k | m(3+S)+2k |
| Comparisons | 2k²(S-d) | 2m(S-d) |
| Multiplications | 2dk² | 2dm |
| Row additions | 2k² | 2k² |
| Sum of these operation counts | 3k²(1+S)+2k | 3m(1+S)+2k²+2k |

Both positive-degree paths retain two k-by-k matrices. For degree zero, the
previous total is 3k²+2k; direct normalization performs k additions and k
divisions with no matrix allocation. Supported k=1 also follows these formulas.
These counts establish removed arithmetic work, not an elapsed-time or rational
bit-complexity guarantee. Primitive costs differ, and numerator/denominator
sizes matter. There is no newly fitted rate or admission heuristic.

Structural counting of the preserved 1jer source in the earlier wave-B audit
gives 185,170 previous versus 75,029 proposed operations for its first 50 initial
variables; its four isolated variables contribute 5,000 versus 116. These are
formulas from source support/cardinality/adjacency, not a rerun, a replayed
deadline outcome, or a timing prediction. That audit observed no neighbor
updates in any of its six saved runs. The implementation has no source-family
selector and applies the same identities to all admitted models.

## Resources and incomplete work

Every new division, multiplication, comparison, and addition uses the existing
`_Budget` guards. Matrix/list reservations occur before allocation; reverse
reciprocals hold their resulting Fractions through the same arena. Deadlines
are polled through those operations and at diagonal/neighbor/reverse loops.
The isolated normalization sum and each division are admitted separately.

Changing arithmetic order changes some intermediate bit lengths, poll counts,
and possible refusal points. There is no claim that a fixed bit/memory/deadline
limit succeeds on exactly the same models or prefixes. Caps are not weakened,
and no partial initial row becomes active or public. `_run` still commits only
after `_initial` returns; a later typed resource refusal preserves previously
committed owned rows and unwinds the same workspace arena. Propagation and its
atomic per-neighbor commits are unchanged.

In particular, summing isolated unary weights can exceed a bit cap at which
the previous pairwise odds sequence would fit, or the reverse can occur. The
new reciprocal intermediates can likewise have different temporary charges.
There is no universal resource-dominance claim. A concrete representational
case is an isolated unary row `[31,31,31,31]` at max_bits=6: the previous 31/31
odds operations fit, while the conservative 0+31 add admission needs seven.

For BITS only, `_initial` tries the previous cheap-extrema construction once.
The fast algebra runs in a separate helper. After its exception handler has
ended and its failed frame/array aliases are gone, the owner restores only
live bytes and live entries to the pre-trial arena mark. Failed-trial admitted
operations, polls, peak bytes and peak entries remain recorded. A fresh poll
checks the unchanged absolute deadline before the original construction can
allocate. The bit and memory caps are unchanged. The old construction has no
recursive retry. MEMORY and DEADLINE never invoke this fallback. Earlier
committed rows lie before the mark and survive either success or later refusal.
This bounds the representational retry; its trial still consumes real time and
cannot promise identical completion under every timed resource envelope.

## Controls

`test_query_adaptive14_conditional_symmetry.py` compares actual Budget primitive
counts with the formulas, including supported k=1, multivalued mixed-cardinality
neighbors, degree zero, and unary support removal. An independent flat-source
enumeration computes complete conditional odds extrema and exact marginals;
it does not use prepared edges or `_products`. Reversed/duplicate pair factors,
conditioned ternary factors, evidence, and unrelated components are included.

The previous cheap-extrema controls retain their exact default `_products`
operand trace assertions. Their initial/full-solver assertions now require
identical endpoints and fewer operations, because this follow-up intentionally
changes the initial arithmetic sequence. Real propagation still must collect
and use the full per-neighbor extrema. New controls interrupt actual reverse
reciprocals and isolated normalization with each bit, memory, and deadline
guard, verify no partial row publication, and preserve earlier owned rows.
The concrete six-bit row must now return the old exact quarters. Additional
controls observe dead fast matrices by weak references before rollback,
compare restored live ownership and cumulative work/peak counters, forbid
non-BITS retries, expire the original deadline immediately after rollback,
and run the real six-bit fallback after an earlier completed row.

At preparation of this note, only source/AST/whitespace checks are authorized;
numerical qualification belongs to the root's serial execution window.
