# Claude Code: import and qualify the conditional-bound inference round

Apply the supplied packet as an isolated review branch. This is an implementation
and benchmark delivery, not a request to design another solver or tune parameters.
Preserve the canonical checkout, existing environments, records and worktrees.
Do not merge, push or delete anything in this qualification pass.

Read the packet's START_HERE.md, REPORT.md, DELIVERY_IDENTITY.json and the committed
`documentation/conditional-bounds/THEORY.md`. All normative theory, implementation,
controls, protocol and benchmark inputs are in the packet or its stated published
Git prerequisite. No separately named missing reference is needed.

## 1. Authenticate and import

Run the packaged VERIFY_PACKET.py. Verify the declared Git bundle in the existing
repository with `git bundle verify`. Its prerequisite is exactly
`9564bfd7f5e998226be9fb3c35f1aff38feb9399`.

Record the canonical checkout's HEAD, status and local/remote refs without changing
them. Create a fresh isolated clone, fetch the bundle's exact declared ref into a
new review branch, and require its tip to equal DELIVERY_IDENTITY.json's
`delivery_commit`. Require the published prerequisite and the qualified/scored
implementation `f22e438c92cf602e21d32da8ae54654128ced3de` to be ancestors in that
order. Import the whole bundle; do not cherry-pick only the final documentation
commit. If identities or ancestry differ, report the precise mismatch.

Require the diff after f22e438 to contain documentation only. In particular,
`git diff --exit-code f22e438..HEAD -- src tests benchmarks research pyproject.toml`
must succeed. Verify SOURCE_IDENTITY.json: all 112 preexisting algorithm and
specialist files retain their baseline blobs. The new solver and block fallback
are intentional additions; the automatic policy version is structural-portfolio-7
and the package version is 0.3.1. The native kernels, existing mathematics,
public request arguments, risk split and scheduling rates are unchanged.

## 2. Reconstruct the Linux experiment, without rerunning its inference

Extract EVIDENCE.zip into a fresh directory. The verifier checks the ZIP hash;
its EVIDENCE_MANIFEST.json checks every extracted member and rejects unexpected,
missing, duplicate or unsafe names. Keep the archive unchanged.

Use the supplied candidate checkout and run its frozen replay helper on each
cohort, with fresh output directories outside the source and evidence trees:

```sh
python benchmarks/external/replay_conditional6.py \
  --code-checkout /absolute/review-checkout \
  --run-dir /absolute/evidence/query \
  --output-dir /absolute/new-query-replay

python benchmarks/external/replay_conditional6.py \
  --code-checkout /absolute/review-checkout \
  --run-dir /absolute/evidence/all-marginal \
  --output-dir /absolute/new-full-replay
```

These commands reconstruct analyses, not Mac benchmark timings. Require the
recorded cell counts, input bindings, validity and release verdicts to match the
packet. Preserve every replay receipt. The normal requirement is byte-identical
ANALYSIS.json, PAIRS.csv and REPORT.md. A cross-platform floating diagnostic
mismatch is not automatically excused: isolate the exact differing leaves and
all verdict fields, preserve the exit-2 receipt, and report for adjudication.
The earlier round's narrowly accepted rounding exception is not a general rule.
Do not alter a frozen analyzer or evidence file to obtain a pass.

## 3. Qualify the imported code on this Mac, serially

Use an isolated Python >=3.12 environment with the committed dependencies and
pytest/build tools. Record Python, NumPy, compiler, GMP/MPFR and platform versions.
Set a fresh external PGM_NATIVE_CACHE and the Homebrew compiler/include/library
paths needed by the native setup. Do not execute archived Linux binaries on Mac.
Point PGM_RECORDS_ROOT at the existing private records checkout when present;
resolve the documented CBI_COUNTEREXAMPLES and H4A_PACKET overrides if needed.
Report every genuine missing dependency; never substitute a fixture or relabel
an unexecuted check as passed.

Create a detached baseline worktree at 9564bfd. Prepare its native cache explicitly
with `python -m pgm.runtime.build --h4`, then generate a same-host reference with
`tests/parity/generate_reference.py`. Set PARITY_REFERENCE to that new reference
and run the imported checkout's existing enforcing gate:

```sh
sh tests/qualification/qualify.sh /absolute/python /absolute/build-python /absolute/new-scratch
```

Run only one qualification chain at a time. Set PGM_LIBDAI and its corresponding
qualification record to the host-qualified Mac comparator if available. The Linux
result was 668 pytest passes, 47 subtests, six private-fixture skips and one explicit
H4 preflight skip; the native wheel gate did execute H4. Inherited controls were
39 portable and 51 blocked because this host lacks the private records. With the
user's records present, require the complete inherited and specialist controls.
Keep any failed launch or timed control and diagnose it explicitly; do not silently
rerun until green or increase a fixed contract after seeing its result.

The new independent controls are:

- tests/test_conditional_bounds.py: exact tiny references, evidence, transposed
  parallel factors, tiny positive rationals, cyclic propagation and interrupted
  ownership transactions.
- tests/test_conditional_adapter.py: publication, original inventory, observed
  rows, deadline, guarantee and fallback admission boundaries.
- tests/test_conditional_benchmark6.py: frozen cohorts, ablation, coverage,
  provenance and confirmed-gain analysis.

## 4. Check the new public path

Use the installed wheel outside both checkouts with `python -I`, as well as the
existing enforcing relocation gate. Confirm that `infer` and the CLI take no
policy argument, report automatic / structural-portfolio-7, and that mode=exact
and delta=0 cannot publish PAC rows.

For a labelled Mac development smoke, use the exact 1jer model/evidence and the
single8 / single8_deterministic contracts from CONDITIONAL_ROUND6_INPUT_BINDINGS
and the frozen query manifest. Query all 36 original states of variable22, use the
same 7.5-second API allowance within the 8-second outer contract, epsilon1/200,
and the exact stated mode/delta. Do not hand-edit or renormalize the model. Verify
all requested states, epsilon-safe geometry, deterministic guarantees, positive
mass, original binding, conditional producer, ledger and final deadline. Record
actual timing and counts; this is a platform smoke, not an additional scored
benchmark or a required claim that Mac timing equals Linux timing.

If the Mac allowance does not reproduce the completion, retain the result and
report the failed stage and actual construction work. Do not tune the policy or
silently enlarge the allowance. Mathematical tiny-reference controls, full local
qualification and external timing are separate claims.

## 5. Return a concise qualification receipt

Report imported/qualified identities, dependency versions, clean-tree status,
each required gate, private blocks, wheel identity, replay equality or exact
mismatches, and the two public smoke results. Confirm that no inference, test or
frozen harness file was changed. State the packet's measured gains and remaining
limitations exactly; do not promote partial coordinates to whole distributions,
claim unseen generalization, or claim broad libDAI speed dominance.

Return the review branch and receipt location. Publication is a separate step.
