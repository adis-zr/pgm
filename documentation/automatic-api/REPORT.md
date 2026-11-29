# One automatic public interface

The accepted-versus-automatic user choice has been removed. Ordinary Python,
request-object and CLI calls always use the already-benchmarked automatic
switchboard (`structural-portfolio-6`). Users specify a question and contract;
the library chooses the computation.

```python
from pgm import infer
result = infer('model.uai', queries=[(0, 0)],
               budget=20, epsilon='1/200', delta='1/1000000')
```

`mode='exact'`, `mode='deterministic'`, epsilon and delta remain guarantee
constraints. They are not algorithm choices. No constraint is weakened during
fallback. Output still identifies the policy version, actual producing backend,
route reasons, risk allocations and resource use.

This is version 0.3.0 because it deliberately removes an API argument. Callers
must remove `policy=...` and `--policy ...`; such overrides fail clearly rather
than being ignored. Public inference rejects private policy-bound request
objects. Historical accepted/experimental strategies remain behind private
reference adapters and in the Git history, so regression comparisons survive.
Benchmark runners choose the entrypoint belonging to each arm's own checkout;
pinned older sources keep their original command lines.

## What changed, and what did not

The API, request type, CLI, capability descriptions, benchmark invocation adapters
and relevant controls were updated. 135 inference implementation files are
byte-identical to the query-adaptivity delivery 48d9578: algorithms, native code,
policy rules, runtime, backends, planning, input handling, publication and
specialists. The switchboard controller has an identical executable AST after
removing docstrings. See INFERENCE_EQUIVALENCE.json.

Therefore the prior explicit automatic path is now the ordinary path. This is
not a newly optimized scheduler and does not claim a new benchmark speedup.
The historical round-5 source remains 168abcd. Its 732 full-suite and 720 query
cells are included unchanged: automatic 54/61 full-suite completions and 43/60
query-contract completions, versus 41/60 query completions for its baseline.
All models are exposed, broad libDAI speed dominance is not achieved, and the
original report preserves timing flags and partial-coordinate caveats.

## Qualification and disclosures

Final result: **PASS**, at committed source ac5f7aa. **617 tests passed, 7
skipped, 47 subtests passed**; parity IDENTICAL; DGP10 12/12 and native oracle
PASS; installed-wheel gate PASS. Inherited controls: 39 portable, 51 blocked on
missing private records. The inherited H4 optional preflight skip remains
explicit; native H4 execution is separately enforced in the wheel gate.


Final qualification results are in qualification-final/QUALIFICATION.json and
QUALIFICATION_FINAL_RECEIPT.json. The full suite, same-host parity, DGP10
controls/oracle, inherited controls, specialists, native setup and strict
installed-wheel gate are run serially from a committed clean checkout. The wheel
gate enforces ordinary Python and CLI calls with no scheduling selector and
continues testing private historical references and all four native adapters.

Two earlier records are deliberately retained. An early development run omitted
native preparation for its new cache: 95 tests passed and two native-route
controls failed. The first committed full qualification at 099a445 passed every
required step except a stale registry test asserting accepted was the default
(616 passed, one failed). Its wheel and parity passed. The corrected commit
ac5f7aa updates that assertion and separates reference policy labels consistently;
it changes no inference behavior. Its complete qualification is separate.

This is Linux qualification. Private-fixture blocks remain explicit; no fixtures
were fabricated. The historical benchmark was not rerun or relabelled. The
receiving Mac should run the supplied qualification instructions before any
publication. Nothing was merged, pushed or deleted.
