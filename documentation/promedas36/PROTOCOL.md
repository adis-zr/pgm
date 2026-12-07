# FM36 prospective protocol

Base `4d2425d9392c93a936160cfe3da90c8ee5cc2543`; src tree
`0e9b14b20a73a39d7339fd42b29b19c2b32ed899`; accepted tests tree
`173d51e8078dbbbc952845f51bf916037dec2b6c`. Local branch
`research/promedas-fresh-scaling-fm36`. No production changes, pushes or merges.
Published main was independently read through GitHub and matched on7 December2026.
No applicable AGENTS.md was found. The supplied FM36 commission governs scope.

## Cohort and exact digest mapping

Exactly16 primary models: A/B/C/D at R=M32,64,96,128, and exactly32 requests.
Eight small development controls use the same profiles at6 and8. They are
never primary result rows. Generator domain `PGM-FM36-fresh-v1`, seed1701.
Digest input is ASCII compact JSON `[domain,1701,*key]`, no whitespace. Use
the SHA-256 digest as an unsigned big-endian integer, reduced modulo the
choice count. A permutation sorts `(digest,index)` lexicographically. There
is no seed search, outcome-dependent rejection, case replacement or tuning.

Key tuples after domain/seed are `(R,"weight",root)`, `(R,"leak",finding)`,
`(R,"inhibition",finding,root)`, `(R,"chain",finding,root)` and the query
selection/order labels in generate.py. A/B/D share all those keys. Driver0
has prior1/16. C uses drivers0 and1 with that prior each. Ordinary weights
are1..4 and priors mu*w/sum(w); mu=1/64 forA/C and1/4 forB/D. Leaks and
inhibitions have exactly the prescribed rational choices. No driver saturates.

For C, driver0 covers finding indices0..M/2-1 and driver1 the other half.
Sort all M findings by the support-findings key. Independently sort0..M-1
by support-offsets; ordinary root rank a takes the offset at position a,
and connects to the M/2 cyclic positions beginning at that offset in the
finding permutation. Every ordinary root has exactly M/2 neighbors. This
balances each root's degree; equal per-finding ordinary degree is not claimed.
Encode only connected roots, in their independently hash-sorted chain order.

FOCUSED selects driver0, the first ordinary root sorted by query-root,
and two gates in distinct findings selected by query-findings. Gate prefix
length is round-half-up of chain_length/4 or3*chain_length/4, clamped to
[2,chain_length], corresponding to an existing internal gate. It requests
both states of all four variables. ALL requests both states of every original
nonobserved variable. Terminal evidence is identical in both scopes.

The semantic inventory records original variable IDs and every prefix's
root sequence. Input/query hashes are frozen in INVENTORY and FREEZE.
All tables use exact rational tokens; all primary inputs differ from the
accepted panel, whose hashes are checked before freezing.

## Before evaluation

Read accepted theory, numerical implementation, public query/plan boundaries,
FM35 campaign, ownership supervisor and evidence guidance. Derive the input
bounds in THEORY and the per-request properties/predictions. Validate the
generator/reference on the eight controls using exact raw-table elimination;
check shared draws, support, source quotes and process-tree cleanup. Build and
install the pinned candidate wheel outside the checkout and retain the pinned
pre-integration wheel. Verify each packaged Python source against its commit.
Reuse the accepted native cache and qualified libDAI binary by identity.

Commit new theory/tools and original predictions before generating FREEZE.json.
That file hashes exact original inputs, queries, predictions, runner files,
wheels and native cache, and records environment, commit and launch order.
Save the prospective checkpoint durably before launching any large request or
reference. No primary numerical evaluation, including reference evaluation,
precedes that save. Pure source/property and quote calculations are permitted.

## Ordinary campaign

Run32 primary requests once in increasing R, A/B/C/D order. Even zero-based
case indices run FOCUSED thenALL; odd indices ALL thenFOCUSED. Then four
comparison cells: A64,C64,A128,C128, all ALL scope; each runs predecessor PGM,
libDAI JTREE, libDAI BP once, in that order. Total44 planned launches.

Every public call uses automatic installed `pgm.infer`, budget120s,
memory_mib3072, epsilon1/200, delta0, deterministic mode, seed1701. It receives
only the original model and query, no family hints, forced route or saved plan.
The probe asserts research and benchmarks cannot be imported. Numerical work,
precision, source-width admission and maximum2-GiB workspace stay unchanged.

Use the accepted strict supervisor, outer122s, process-tree3GiB,20ms samples.
Reserve122s before a launch, debit actual wall time after owned cleanup,
and stop with UNRUN_BUDGET when the next reservation does not fit5400s.
No extra seed, timeout extension, timing rerun or second campaign. A harness
repair would preserve invalid records and debit repeated work to the same cap.
Every launched process tree must close before the next launch.

The unchanged libDAI query binary accepts exact source rationals with its
qualified nearest-binary64 conversion. JTREE uses SUMPROD/HUGIN/maxmem3GiB;
BP uses SUMPROD/SEQMAX/logdomain0/tol1e-9/maxiter10000/damping0/maxtime120.
The surrounding caller includes query materialization, binding checks,
startup, parsing/output validation and owned binary closure in a120s window;
its outer allowance remains122s. The wall watchdog's subprocess kill/wait
is also covered by process-tree supervision. No libDAI certificate is inferred
from JTREE's label or BP convergence. No VM-counted campaign is added.

## Independent reference campaign

After the ordinary campaign, run one all-coordinate reference per primary
model, in the same model order, with110s owned allowance each and a separate
1800s cumulative cap. Reserve a full next allowance before launch. These
references may use distinct arithmetic/resources and never feed selection.
The reference method and conservative error bounds are in THEORY. Its
original input bytes and bindings must match the primary requests.

Evaluate every published point using the entire reference interval. Require
binding, coordinate inventory, positive mass, deterministic guarantee geometry,
non-disjoint intervals and worst-endpoint point error<=1/200. A too-wide or
missing reference gives REFERENCE_UNRESOLVED; a disjoint reference is a
blocking correctness finding requiring a minimal reproducer and stopped
affected claims. Reference containment of candidate intervals is reported
separately from validated point accuracy. Empirical BP agreement is not an oracle.

## Verdicts and measurements

Positive fresh target: all eightA requests complete with independently validated
coordinates, including96/128 at both scopes, and at least oneC request above64
completes. Keep every B/C/D outcome and every prediction error. This synthetic
mechanism cohort is not a random population sample or real-network transfer.

Return five verdicts: validity; completion/scaling argument; fresh reach;
query savings; comparisons. Advancing to one contrasting family requires both
the fresh target and an explained useful completion/cost regime. Otherwise
name the smallest consequential uncertainty and one bounded follow-up without
launching it. Theoretical route completion and public wall-time observations
remain separate claims.

Report R,n,S,E,L_Q,q separately; actual endpoints, quoted endpoints, failed
attempt spend, workspace admission, precision, returned widths, sampled tree
RSS, API/owned time and censorship per row. The public portfolio does not
export its private retained Z/tail values; mark them unavailable, and label
source bounds/reference normalizers explicitly. Missing killed-run counters
are unknown, never filled with a quote. Preserve controlled refusal, partial,
timeout, memory veto, numeric refusal and setup/evidence failure distinctions.

Source/test identities are checked before and after. Deliver local commits,
an incremental bundle from FM35, one complete evidence archive and one manifest,
the original predictions, inventory, raw results, owned receipts, reference
evidence, focused logs, plots, comparison table and reproduction commands.
