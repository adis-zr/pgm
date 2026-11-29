# Claude Code: import and qualify query-adaptive round 7

Apply the supplied implementation and evidence as an isolated review branch,
review it, and qualify it on this Mac. Complete the import, replay, and local
checks without stopping for intermediate approval. This qualification pass
leaves canonical main, remote refs, existing environments, records, and worktrees
unchanged. Publication follows a successful review and the user's publication
instruction; it is not part of this import pass.

This is a completed implementation delivery, not a request to design another
method or tune rates. All normative theory, implementation, controls, benchmark
protocol, input bindings, and analysis code ship in the packet or its published
Git prerequisite. No absent external theory packet or probe file is required.
Existing private-record fixtures for inherited controls are a separate dependency:
use the user's existing records when available, and identify actual absences.

## 0. Delivery identity

The delivery tip is recorded in the outer authenticated `IDENTITY.json`; this
committed document deliberately does not contain its own commit hash.

| Item | Identity |
|---|---|
| Published prerequisite | `b26959890dcf75c1fa72f822d31482655d4dad39` |
| Qualified production implementation | `c85b1dd4a85234b27d5136956b4a7dd6779e45af` |
| Frozen scored source and harness | `65da3e1779d52890d552f5e55b94da3f8048e8d6` |
| Delivery tip | Exact `delivery_commit` in authenticated outer `IDENTITY.json` |
| Bundle ref | `refs/heads/feat/query-projected-stream` |
| Package version | `0.3.2` |
| Automatic policy provenance | `structural-portfolio-8` |
| Evidence cohort directories | `runs/all_marginal`, `runs/query`, `runs/unseen` |

Full commit IDs, bundle and archive hashes, member hashes, source/harness
identities, native artifact provenance, and cohort identities are bound by the
packet's delivery and evidence manifests. Use those complete identities, not a
filename's short commit or an abbreviated hash in prose. Read `START_HERE.md`,
the packet report, the manifests, and
`documentation/query-adaptive-round7/THEORY.md` before qualification.

## 1. Authenticate and import without modifying main

1. Run the packet's verifier using its documented invocation. Authenticate the
   outer packet, Git bundle, evidence archive, and every declared evidence
   member. Reject duplicate, unsafe, missing, or unexpected archive members.
2. Record the canonical checkout's HEAD, status, local refs, and freshly queried
   remote main. Confirm whether both main refs equal the stated prerequisite.
   A moved main is a precise divergence to report; do not overwrite it or silently
   change the prerequisite.
3. Run `git bundle verify` against a repository containing the prerequisite.
   Create a fresh isolated clone and fetch the exact declared bundle ref into a
   new review branch. Import the complete branch, not just its last commit.
4. Require the review tip to equal the delivery commit. Require the prerequisite
   and qualified/scored implementation to be ancestors in that order. Verify
   the source identity and intentional-change manifest against the actual Git
   objects.
5. Require everything after the qualified/scored commit to be documentation or
   packaged reporting only. In particular, this check must pass with the real
   scored commit substituted:

   ```sh
   git diff --exit-code 65da3e1779d52890d552f5e55b94da3f8048e8d6..HEAD -- \
     src tests benchmarks research pyproject.toml
   ```

The intended inference change is query projection in the existing certified
bipartite stream, its exact-reduction/component mapping, and its matching
admission forecast. The complete-variable path keeps the legacy specialization.
The existing dense, conditional-bound, PAC, response, quotient, and specialist
methods remain available. Verify the exact changed-file list in the manifest;
do not assume that every preexisting algorithm file is unchanged, because the
stream and structural integration are intentionally modified.

## 2. Reconstruct the archived experiment

Extract the authenticated evidence into a fresh directory. Keep the original
archive and extracted evidence read-only in practice; put replay output elsewhere.
For every cohort listed in the manifest, invoke the exact frozen replay helper
from the imported checkout:

```sh
python benchmarks/external/replay_query_projection7.py \
  --code-checkout /absolute/review-checkout \
  --run-dir /absolute/extracted-evidence/COHORT_FROM_MANIFEST \
  --output-dir /absolute/new-replay-output
```

Use a distinct empty output directory for each cohort, outside both source and
evidence. The helper verifies frozen harness bytes, relocates input bindings,
rejects reads through the creator's old source roots, and reconstructs
`ANALYSIS.json`, `PAIRS.csv`, `REPORT.md`, and `CONTRACTS.csv` from raw records.

Its exit codes are meaningful:

- `0`: byte-identical replay with an eligible recorded campaign;
- `1`: byte-identical replay with a recorded scientific or release hold;
- `2`: evidence or replay mismatch.

A faithful reconstruction of a HOLD is not an eligible result. Report the
archived validity, release verdict, gates, cell counts, and exact matching status
for each cohort independently. Preserve all replay receipts and every first
failure. These are technical reconstructions of the shipped experiment, not
Mac inference timings or a new Mac performance benchmark.

The normal requirement is byte-identical reports. If platform math changes a
floating diagnostic, preserve the exit-2 receipt and report every differing
scalar leaf, the archived/replayed values and hashes, and whether any verdict
field differs. Do not edit the frozen analyzer or evidence, and do not introduce
a tolerance. A prior round's narrow rounding exception is not blanket permission
to accept another mismatch.

## 3. Qualify on this Mac, serially

Create an isolated Python 3.12-or-newer environment using the committed package
dependencies and the qualification/build tools. Record Python, NumPy, SciPy,
gmpy2, psutil, compiler, GMP/MPFR, architecture, and OS versions. Preserve the
canonical environment.

Use separate, initially empty native caches for the baseline, candidate, and
installed-wheel qualification. The supported override is **`PGM_NATIVE_CACHE`**.
`PGM_NATIVE_CACHE_DIR` is not its substitute. Resolve compiler, include, and
library paths explicitly for this host. Build native artifacts here and record
the loaded bytes; do not execute archived Linux binaries on macOS or use an
archival binary as evidence of a fresh host build.

Point `PGM_RECORDS_ROOT` to the existing private records checkout when available.
Resolve the documented `CBI_COUNTEREXAMPLES` and `H4A_PACKET` overrides if needed.
An inherited check blocked by an actual missing fixture remains BLOCKED, with
the dependency named; no fixture substitution or unexecuted PASS is allowed.

Set `PGM_LIBDAI` and `PGM_LIBDAI_QUALIFICATION` to a host-qualified Mac comparator
and its matching record. Check that the record's binary hash matches the actual
executable. If the comparator needs rebuilding, use the committed comparator
sources and qualification procedure, record that setup, and keep it outside the
review checkout. Do not use the packet's Linux comparator executable.

Create a detached baseline worktree at the exact prerequisite. With its own
fresh native cache and source import path, run:

```sh
python -m pgm.runtime.build --h4
python tests/parity/generate_reference.py /absolute/new-baseline-parity.json
```

This reference must be generated on this host with the same qualification
interpreter. Switch to the candidate checkout and its separate native cache.
Set `PARITY_REFERENCE` to the newly generated baseline reference and run the
existing enforcing qualification chain:

```sh
sh tests/qualification/qualify.sh \
  /absolute/qualification-python \
  /absolute/build-python \
  /absolute/new-qualification-scratch
```

The scratch path must not already exist. Run one qualification chain at a time;
do not overlap timed route controls with another test suite, a compiler, or a
benchmark. Require every mandatory step to exit zero and the combined verdict
to be PASS. Preserve stdout, stderr, commands, elapsed times, receipts, and the
clean-tree identities. Any diagnostic rerun must be labelled and retain its
failed predecessor; do not silently retry until green or enlarge a fixed
contract after observing a failure.

The chain includes the full pytest suite, same-host parity, DGP10 controls and
oracle, inherited controls, specialist conformance, a wheel build, and the
enforcing clean-wheel relocation gate. Confirm these new round-7 tests were
collected and executed:

- `tests/test_query_projected_stream.py`;
- `tests/test_query_stream_integration.py`;
- `tests/test_query_stream_planning.py`;
- `tests/test_query_projection_benchmark7.py`.

Check the actual test report rather than copying the packet host's test totals.
The Mac may execute inherited private-fixture tests that the packet host could
only classify as blocked.

## 4. Verify the installed public query path

Use the built wheel in a fresh environment outside both checkouts, with
`python -I`, in addition to the enforcing relocation gate. Verify:

1. `pgm` imports from the installed wheel, and native builds/loads use the new
   external cache. Package and policy provenance match the delivery manifest.
2. `infer` and `InferenceRequest` expose the existing question/contract interface,
   with no public policy or backend selector. `policy=` remains rejected and
   CLI `--policy` remains rejected.
3. An independently enumerated tiny bipartite cyclic model, using the committed
   test fixture recipe, completes a strict-subset query through the projected
   stream. Copy or serialize the fixture into scratch; do not import the source
   checkout to make an installed-wheel check pass.
4. The exact requested coordinate inventory, positive-mass witness, binding,
   interval containment, epsilon-safe points, guarantee labels, and final
   deadline hold. Inspect the recorded producing route and native recovery
   counters: merely cropping a full answer is not the mechanism being checked.
5. The matching all-variable request retains the legacy full recovery, and
   exact-only or delta-zero requests publish no PAC rows. A strict exact request
   must not receive an EXACT label merely because the algorithm enumerates all
   assignments; the actual numerical certificate determines the label.

The evidence includes `wheel_query_check.py`, an independently enumerated K2,3
query smoke. Copy it into new scratch before execution: it writes its fixture
and result beside itself. Never run that writer inside the authenticated
evidence directory. Run the copied script with the installed-wheel interpreter
and `python -I`, using a fresh external native cache.

If a labelled development smoke of an exposed external anchor is useful, use
the exact model/evidence hashes and query/contract from the frozen manifest.
Keep its outcome and timing separate from the archived benchmark. A slower Mac
completion or a missed deadline is reported with its actual route and work;
neither automatically invalidates the algebra nor permits tuning a policy or
rewriting the Linux score. This import pass does not start another full
performance campaign.

## 5. Return the qualification receipt

Return one concise receipt with the following evidence:

- prerequisite, imported tip, qualified/scored commit, ordered ancestry, bundle
  identity, source manifest verification, and post-score diff classification;
- each replay's exact status, report hashes, recorded gates, and any precisely
  isolated mismatch;
- environment/toolchain identities, native artifact identities and cache paths,
  test totals, real blocks, same-host parity, wheel hash, and relocation result;
- installed-wheel public query checks, including actual projection counters;
- any failed first attempts and labelled diagnostics, without overwriting them;
- canonical/review/baseline clean-tree checks and confirmation that main and
  remote refs remain unchanged.

State the packet's measured outcome as written in its final report. Keep
query-contract completions, new model completions, partial coordinates, full
variable distributions, and full-marginal completions separate. Keep exposed
inputs and held-out model bytes separate. Do not infer broad libDAI dominance
from one route gain, turn BP convergence into a certificate, or describe archive
replay as a Mac benchmark.

## 6. Release hold and any later publication

This packet has a frozen full-suite release HOLD because partial certified
outputs regress. A successful Mac qualification or faithful replay does not
clear that hold. Do not merge or push this packet as an eligible release.
A separate, explicitly recorded resolution and user publication instruction
are required; preserve the original HOLD in all cases.

If that later resolution and publication instruction are given,
recheck local main, freshly fetched origin/main, and the live remote head against
the prerequisite. Recheck the exact delivery tip, ancestry, clean canonical
checkout, and documentation-only post-score diff. Import the authenticated
reviewed branch into the canonical repository, fast-forward main with
`--ff-only`, and use an ordinary non-force push. Verify the remote head afterward
with `git ls-remote`, then write a publication receipt binding those identities.

If main diverged, report the exact divergence instead of rebasing, force-pushing,
or silently changing the reviewed delivery. No branch or worktree cleanup is
part of this handoff. Preserve the historical raw results, failures, caveats,
and accepted exceptions unchanged.
