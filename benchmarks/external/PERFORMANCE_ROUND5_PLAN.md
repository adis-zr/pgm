# Round5: query and contract adaptivity

The normative machine-readable plan is `PERFORMANCE_ROUND5_PLAN.json`; the budget declaration was committed before workloads. The baseline is 67bca390807efc115a9ad89aa649526503685ef4. All models are exposed external regression inputs.

Run the full61-input, six-arm, two-repeat all-marginal matrix unchanged(732cells,20s outer/19.5s public allowance). Separately run ten metadata-selected family representatives through six query/contract profiles, six arms and two repeats(720cells; maximum5040s under5760s). No outcomes participate in selection. No unseen-model or query-latency advantage over libDAI is claimed.

Query profiles are SINGLE8, SMALL8, ALL8, SINGLE2, SINGLE8 with epsilon0.05, and SINGLE8 deterministic with delta0. Every selected variable requests all its original states; nested variables are hashed once. Fixed memory is3072MiB, seeds1and2, outer zero-grace supervision, and public allowance is outer minus0.5s. These are independent requests, not one trajectory.

Forced methods use the same controller, risk allocation, worker, input/publication contract and total allowance. Forcing changes the candidate list and allowance fraction, and reprices the nonexact compiled structural admission against its full allowance; it never inserts evidence, expected outcomes or hindsight parameters into production routing. Optional admission can refuse. Compare only matched contracts and report forced failures.

Freeze clean source, all imported harness modules, queries, original input hashes, native artifacts and qualified libDAI before scoring. Every raw cell is reread, every receipt reconciled, and the archive must replay without creator paths. Full-suite and query preservation are distinct; hold regressions even if a mechanism gains. Only actual published coordinates count as answers. Diagnostic enclosures and incomplete cells remain explicit.
