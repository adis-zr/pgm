# Follow-up: retire answered certificate inversions

Declared during the first frozen 870cf84 regression campaign, before follow-up
source changes or measurements. That complete first campaign remains required;
none of its attempts, coordinates, failures or reports may be replaced.

The first OD24, BN13 and BN15 repetitions retain accepted answers but lose some
near-threshold coordinates relative to main. Source inspection found identical
dense sampling/checkpoint arithmetic and a shorter candidate return work window;
lower measured throughput has no established source cause. Independently of that
timing attribution, both reviewers identified concrete redundant work:
`check_publish` calls `Certificate.sets()` for every original coordinate before
skipping coordinates already frozen in `pub`. Each redundant inversion can call
two quadratic exclusions with bounded bisections. Existing receipts do not reveal
when coordinates first certified, so no recoverable-time estimate is claimed.

The bounded follow-up will skip only these already-answered inversions. Preserve
stable original coordinate identities, original alpha=delta/Kq, all accumulator
updates, batch sizes, proposal/RNG, response construction, global mass work,
normalizer checks, numerical widening, first-passing published intervals and
final publication checks. An omitted coordinate's historical accepted interval
must never be presented as a freshly inverted current-prefix interval. Shared
response caches and forward/reverse recovery are outside this change. No fitted
rate, threshold, tolerance, graph-family dispatch or new inference law is allowed.

Meaningful controls must check exact remaining-coordinate identity against the
full inversion at the same complete sample prefixes, original risk allocation,
unchanged stored answers and global statistics, no inversion calls for retired
coordinates, and numerical behavior with no retirement. Fixed-work comparison
and full qualification remain required. An integrated nonvacuous stream control
must exercise partial certification followed by further checks, including both
dense and shared recovery when feasible. The behavioral change needs a new
package/source identity, not a change to historical calibration rates.

After the first 968-cell external campaign finishes, numerical work stays serial:
follow-up controls, full qualification and fixed-work comparison, then a separate
fresh 968-cell campaign with the same three PGM arms, two repeats and JT/BP
comparators. The original held source and published main stay fixed. Dense data
and its 288-cell recipe are unchanged and have not yet been generated or scored;
they will test the final qualified candidate. Results remain descriptive and all
first/follow-up comparisons must be disclosed. This is an adaptive repair of
exposed behavior, not a blind algorithm-discovery claim.

The aggregate 18,500-second supervised ceiling remains. The original 9,000-second
external campaign ceiling stays immutable; a second campaign has its own
9,000-second ceiling and is admitted from remaining aggregate allowance using
actual completed receipts. This replaces the original single-external-phase
allocation. Later phases are likewise prospectively admitted only if their
existing ceilings fit the remaining aggregate allowance; any necessary smaller
phase allocation is declared before execution. No old charge is forgiven and no
new numerical phase starts while the first external run is active. Source review
and implementation are recorded separately from supervised computation.

## First usable reduced forecast: prospective scope amendment

Declared before this additional source edit or any follow-up execution. The first
campaign Pedigree_13/single2 repetition delivered main2/held2/candidate0. The
candidate completed exact reduction at about0.05366s of a0.05897s local scout
window, then expired before completing an optional-order forecast. No native
executor started. The earlier post-order preservation repair correctly cannot
recover a physical order that never completed. This loss remains in the record.

After a complete nontrivial reduction, test whether the current native incumbent
is still admitted under the unchanged structural-attempt clock and memory cap.
If it is, reduced-model forecasting remains an optional improvement and retains
the scout deadline. Otherwise, its first physical forecast may use the remaining
absolute structural-attempt deadline. Do not extend or retry reduction, accept
partial orders, retry failed partial forecasts, or change rates/thresholds.
Preserve current RSS/headroom accounting for original and reduced models, decoder
ownership, post-forecast/refinement admission, native host-RSS admission, the
absolute deadline, independent execution/decoding/publication checks, and release
of rejected representations. A completed reduction is not a mass witness.

This changes scheduling opportunity costs: a first reduced forecast can consume
more of its allocated attempt, leaving less time for source-DAG fallback or later
portfolio choices. No per-case performance preservation is promised. The same
complete fresh follow-up matrix evaluates this change together with retirement.
Controls distinguish no incumbent, a currently admitted incumbent, an incumbent
that became unaffordable, incomplete reduction, global expiry, insufficient
headroom, and a complete but execution-inadmissible forecast. The changed native
adapter source must be explicitly added to the fixed-work source declaration;
all numerical kernels and numerical contracts remain unchanged.
