# Claude Code: qualify the one automatic public API

This packet supersedes the earlier query-adaptivity packet's public API instructions.
Its historical benchmark evidence remains unchanged. Public `infer`,
`InferenceRequest` and `python -m pgm` now always use automatic selection. Remove
`policy=...` and `--policy ...` from user calls; removed arguments are rejected.
`mode`, epsilon, delta, queries, time and memory remain the user's contract.
Results retain policy/version and route metadata for explanation.

Read START_HERE.md, REPORT.md and DELIVERY_IDENTITY.json first. Do not push,
merge, delete branches/worktrees, or alter the existing checkout during this pass.
The intended result is an isolated, qualified review branch. Keep every failed
qualification and all private fixture blocks; do not amend tests merely to pass.

## Import exactly the supplied source

Record the current main/remote refs, worktree status and local instructions. Do
not overwrite user work. Read the exact target and bundle filename/hash from
DELIVERY_IDENTITY.json, and authenticate every listed packet member with
VERIFY_PACKET.py. Verify the incremental bundle with `git bundle verify` in the
user's existing repository. Its prerequisite is the published commit
`a862f8e25ce214f5dbbe66b457e15a349c9004c1`.

Create a new isolated clone/review branch; fetch the bundle's declared ref and
require its tip equal to `delivery_commit`. Require these ancestors, in order:

- published a862f8e25ce214f5dbbe66b457e15a349c9004c1
- prior switchboard repair 67bca390807efc115a9ad89aa649526503685ef4
- query implementation 168abcdcb2d531b587969660dff190d6bf967088
- query delivery 48d95781c948093e25a39d90bd59ab550bd9e1f5
- this packet's `qualified_commit`
- this packet's `delivery_commit`

The bundle is cumulative; do not cherry-pick just the final API commit. Do not
assume the previous repair or query packet was already pushed. If prerequisites
or hashes disagree, report the exact mismatch and stop application.

Inspect the final delivery diff from qualified_commit: only documentation may
follow qualification. Inspect the interface diff from 48d9578: the inference
algorithms, native code, automatic policy rules, risk split, publication and
resource machinery are unchanged. Compare INFERENCE_EQUIVALENCE.json. The
switchboard controller differs only in its module/function documentation.
Version 0.3.0 marks the deliberate public API break.

## Historical benchmark evidence

PERFORMANCE_ROUND5 contains the original evidence ZIP and its identity, unchanged.
Those 1,452 cells measured 168abcd, not this interface revision. They show 54/61
full-suite automatic completions and 43/60 query-contract completions, with the
original limitations intact. Do not rerun or relabel these cells as a new speed
claim. The original report's statements that automatic was opt-in describe that
historical implementation; START_HERE controls this packet's current API.

If replay has not already been performed locally, extract the authenticated
round-5 ZIP into a fresh directory, verify all member hashes using its packaged
packet_tools/packet_round5.py, and use an isolated checkout of 168abcd to run
benchmarks/external/replay_performance5.py separately on the all-marginal and
query directories. Require byte-identical analyses, validity PASS, release
ELIGIBLE and unchanged evidence. Replay is analysis reconstruction, not Mac
inference or benchmark timing. Retain the disclosed interruption accounting.

## Qualify on the Mac, serially

Use Python >=3.12 with the committed dependencies, pytest and wheel build tools;
record versions. Native setup requires compatible Clang and GMP/MPFR headers.
Use new external native caches, never the archived Linux binaries. Preserve the
user's existing environments and private records.

Create a baseline worktree at 48d9578. Generate its parity reference with
`tests/parity/generate_reference.py` after explicit native setup using
`python -m pgm.runtime.build --h4`. Then run the candidate's existing
`tests/qualification/qualify.sh PYTHON BUILD_PYTHON NEW_SCRATCH`, setting
PARITY_REFERENCE to that same-host baseline reference and PGM_NATIVE_CACHE to a
separate candidate cache. Set real PGM_RECORDS_ROOT/H4A_PACKET/CBI_COUNTEREXAMPLES
paths when available; absent fixtures stay explicitly BLOCKED. Set PGM_LIBDAI and
its qualification record only if the matching Mac comparator is available.

Run serially: the qualifier builds kernels before tight-budget controls. Do not
run concurrent CPU jobs or hide first failures. Require the portable suite,
parity IDENTICAL, DGP10 controls/oracle, specialist checks, and enforcing wheel
relocation to pass. The wheel gate now tests ordinary Python and CLI calls
without any policy flag, plus private accepted/experimental references. It also
checks native execution, output geometry, inventory and module origins.

Verify directly from the installed wheel outside the repository:

```python
from pgm import infer, InferenceRequest
r = infer('fixture.uai', budget=20, queries=[(0, 0)])
assert r.policy == 'automatic'
assert r.to_dict()['policy_version'] == 'structural-portfolio-6'
```

Use a supplied known-positive fixture and check its expected inventory/truth,
not merely the two metadata assertions. A public policy override must raise
TypeError; public CLI `--help` must omit `--policy`. `mode='exact'` must not
publish PAC, and delta=0 must forbid PAC. Those controls are in the suite.

Return the exact imported/qualified commits, clean-tree checks, all command
exits, parity and wheel results, failures/skips/blocks, and current main/remote
refs. Stop for review. No remote push, merge, default rollback, performance
campaign, or deletion is included in this instruction.
