# Query demand on the executed macro tape

This next-candidate slice changes the unsplit exact block route. It does not
change the frozen `45beaec` campaign. Qualification and public reachability
must be established separately; the private controls below are not evidence
of a timed public improvement or of any repaired benchmark loss.

## Execution contract

`integrated._macro_backward_for_queries` selects the same minimum-table-size
block, with the same first-index tie, for each wanted separator variable. A
single pass over block scopes replaces repeated selection scans. It also
selects every block containing a wanted interior variable. Selection uses the
effective variable demand already decoded by the checked support-closure
owner; the original query inventory and final decoder are unchanged.

`macro_adjoint.compile_demand` binds these input **occurrences** to the actual
unsplit `MBFloat` tape. Each input or message has one producer and at most one
consumer. Following selected input occurrences through their consumers gives
the required reverse closure. The executed plan records selected members by
their original bucket positions. Equal scopes, values, provenance and tags do
not merge occurrences.

The ordinary full-query route calls the original reverse routine without a
plan, recognition scan, or counter scan. Explicit demand covering every input
also bypasses the graph compiler, after bounded input selection. Existing
empty/fixed/factorless effective-query fallback is retained.

At the `solve` boundary, a proper query subset admits this optional macro
planning only when the caller supplies the shared `QueryProblem` already
checked against the source binding, model metadata and request at entry.
Legacy direct calls without that contract retain the full reverse path,
including calls whose `binding` contains diagnostic text rather than source
hashes. A syntactically valid hash dictionary alone does not opt a caller in.
This avoids imposing new hash requirements or macro metadata charges on the
existing direct API. It does not relax the compiler's strict malformed/stale
binding checks for explicitly admitted plans or turn a mismatched supplied
query contract into an optional fallback.

## Exact arithmetic and positive mass

All original forward operations, every scalar root, and the full normalizer
remain. The caller still rejects zero mass and an enclosure of the normalizer
that reaches zero before publishing normalized results. An unrequested
disconnected component can therefore still invalidate global positive mass.

For a visited reverse step, the implementation retains the complete ordered
bucket, all sibling values, the original `k`, tile budget, leading-axis tile
order, prefix/suffix products and range check. It changes only which member
derivative outputs the tiled helper produces. Each retained output has the
same multiplication, reduction, tile accumulation and rescale order, and the
same exponent and exact error-label calculation. Induction from the scalar
roots to each required input therefore gives the same retained mantissa,
exponent and rho as the preceding full reverse whenever both computations
complete.

The scalar-root prefix/suffix products still include **all** roots, in their
original order. Only unneeded root-derivative outputs are omitted. These
zero-safe products never divide by a sibling value. Missing derivatives remain
absent; they are never interpreted as zero-valued answers. Unrequested reverse
arithmetic may formerly have refused on range, so identical refusal sets are
not claimed.

The independent native crosscheck retains the complete separator model,
order and global forward mass. Its existing output mask requests the separator
variables for which exact rows are actually proposed. An empty mask is still
executed and must return `CERTIFIED`; it does not waive global mass. The final
coverage, missing-coordinate and disjoint-enclosure checks are unchanged.
`qix` remains the full effective risk-family inventory.

## Recognition, binding and ownership

Selection, tape recognition and binding verification share one optional
cutoff: the existing `min(0.15, remaining/10)` construction allowance, capped
by the owned absolute compute deadline. There is no nested fraction of that
window. The guard checks global expiry first. Only local construction-time or
metadata-memory refusals fall back to the original full reverse, before any
forward value has been released; malformed or stale binding is an error.

Recognition is linear in occurrence nodes, bucket edges and scope entries,
apart from bounded scalar source-hash handling and the linear JSON digest
serialization. It does not enumerate factor values, repeat elimination,
search orders or dispatch by graph family. Metadata is admitted before maps,
sets and fingerprint scratch are allocated, using the existing exact-route
headroom and a maximum one-MiB allowance. Cardinalities and allowances have
bounded integer domains. The original full reverse memory-admission gate is
unchanged. Compact retained diagnostics are charged to later interior-plan
headroom; when they cannot fit they are omitted explicitly.

The successful optional phase reserves 16 KiB for its bounded compact record
separately from the selection/owner-map allocation, a separately charged
source/query-binding copy and compiler scratch. The compiler receives only
what remains after those reservations. This record reservation continues to
own the parent-attached diagnostic while the returned separator-owner map
remains live. After the separator loop drops that map, later interior plans
subtract the actual compact-record object charge. Thus parent attachment
does not double-spend compiler or map headroom. The bounded bookkeeping needed
to report an optional refusal belongs to the existing 64-MiB exact-route
headroom; no larger user cap or exact-route admission envelope is introduced.

The plan retains occurrence/buffer IDs and shape/stride/dtype metadata, not
FTs or ndarray references. Immediately before pruning it checks the same
ordered tape, cards, source/query hash binding and checked-reduction **owner
identity**. The existing live tape guarantees occurrence-ID stability during
this immediate consumption. The reduction owner remains strongly referenced,
as it already is in the caller. The owner forbids in-place numerical-buffer
or decoder mutation. This is not a reusable independently authenticated
decoder: the fingerprint covers logical occurrence topology, scopes, cards,
selected input indices and supplied source/query hashes, not a new numerical
payload or decoder hash.

All consumer positions perform cleanup, including skipped reverse steps.
A message whose derivative is unnecessary can still be needed as a sibling
value by a visited parent. Its mantissa is released only after that consumer
position. Original inputs and scalar roots are retained. Captured-plan
weak-reference controls check that released message arrays actually die; no
binding object may silently keep them alive. The existing detection of
released forward messages therefore still requires a real rebuild before a
PAC fallback prepares its sampler.

Diagnostics distinguish construction/verification visits and bytes from
executed roots, member adjoints and reverse steps. Counts represent completed
units, including completed units before an interruption; they do not claim a
partly computed tile completed. Skipped counts are recorded at completed
consumer positions. The full-route fallback reports full counts only after a
completed call. These counts do not estimate elapsed time.
The integrated result attaches the record after the macro call returns;
partial counts on an exception are observable through a caller-supplied
low-level record, not promised in a failed public attempt receipt.

## Falsifiable controls

The independent tests retain a copy of the preceding full reverse and also
enumerate a rational source oracle without division. On a connected binary
four-leaf star, demanding one leaf's input adjoint must change actual tiled
calls from five reverse steps/eight member outputs to two steps/two outputs.
For the declared untiled primitive subset (prefix/suffix and sibling products,
output accumulation and rescale), the observed call shapes imply 48
multiplications/24 additions versus 20/6. This is an operation example, not a
complete cost model or elapsed-time guarantee.

Further controls cover tiny tiles with real cross-tile accumulation, mixed
cards, duplicate occurrences, zeros, disconnected roots, first-index ties,
separator plus interior requests, empty native masks, source/owner/tape
mutation, local refusal versus global expiry, actual array lifetime and PAC
rebuild. A separate real-native control verifies noncontiguous separator-ID
renumbering, retained rows and unchanged global mass. Integrated controls use
a controlled partition to expose the exact macro route and explicitly do not
establish that the automatic public selector naturally reaches it.

Admission controls additionally exercise legacy direct subset calls with
diagnostic bindings and with canonical hashes but no `QueryProblem`. They
forbid optional macro selection/compilation and compare the actual full
reverse with the copied pre-slice routine and independent rational truth.
The bound-contract control must still execute the smaller closure; supplied
type/source/query mismatches must fail at entry, and a malformed explicit
plan fingerprint must fail before any forward array is released. The older
sequential-tape accounting and interior-recovery deadline controls retain
their original direct calls and diagnostic bindings unchanged.

The next public experiment must retain natural routing and report both route
selection and completed macro counters. A private fixed-work saving alone
does not establish public reachability or end-to-end benefit. Exploiting a
smaller demanded peak to admit previously rejected exact routes, or reusing
the dry-run memory planner's order, is outside this slice.

A historical natural-route example is preserved at
`repair13/regression-final/runs/query--mastermind_05_08_03-0002--small8__PGM_AUTOMATIC__r2/result.json`.
That ordinary public call completed 10/10 requested coordinates. Its five
original requested variables mapped to three effective interior variables;
the block attempt records 37 blocks, 36 separator variables, 248 eliminated
variables, an unsplit construction and `shared_block_backward` exact recovery.
It proposed six effective interior coordinates. The full native crosscheck
was certified with zero required separator comparisons (recorded 1.7331 s
crosscheck wall, 0.6367 s kernel). This makes it a candidate for a prospective
natural-route control, particularly the empty output mask with retained
global mass. It does not show that the next source will take the same route,
that macro closure is small, or that any of those recorded seconds are saved.
