# One automatic public API

The user requested removal of the accepted-versus-automatic scheduling choice.
Version 0.3.0 removes `policy` from `pgm.infer`, `InferenceRequest`, and the public
CLI. Every ordinary request uses the already-measured automatic switchboard,
`structural-portfolio-6`. The guarantee contract remains explicit: exact,
deterministic, or PAC permitted. It is never silently weakened.

Accepted and experimental remain private reference strategies for benchmarks.
They are not user-facing modes. Result policy/version, routing, risk and resource
records remain available to explain execution. Callers using the removed keyword
must delete it; attempts to select a policy through the public API fail clearly.
The API also rejects private policy-bound request objects.

No algorithm, native kernel, automatic policy rule, rate, risk split, estimator,
publication rule or resource limit is changed in this pass. This is a public
interface change, not a new algorithm or a new performance result. The round-5
measurements remain bound to 168abcd and are not relabelled as measurements of
this wrapper. The installed-wheel gate now enforces ordinary Python and CLI
execution through automatic, alongside private historical controls.

Qualification plan, declared before final qualification: commit the implementation,
run the existing full qualification serially with explicit native preparation,
same-host parity reference from round 5, independent exact-truth API controls,
DGP10 controls/oracle, inherited controls, specialist checks and an installed
wheel outside the checkout. Keep private-fixture blocks and failed attempts.
Inspect unchanged inference source hashes against 48d9578. No new benchmark
campaign is needed for interface routing, and no new speed claim is made.

Development disclosure: an early 97-test focused run used a new native cache
without first running native setup. Two native-route tests failed (structural
fell back to block; a forced quotient attempt returned MEMORY). Its log is kept.
The final serial qualification performs the required native setup before testing;
these failures are not overwritten or hidden by its result.

Delivery is local review material. No merge, remote push or deletion is performed.

The first committed qualification (099a445) passed every step except one stale
registry test that still asserted accepted was the default. It passed parity,
DGP10, inherited controls, specialists and the installed wheel. The next commit
updates that assertion and consistently separates reference policies in registry
metadata; inference code is untouched. A new full qualification is retained
separately rather than replacing that failed record.
