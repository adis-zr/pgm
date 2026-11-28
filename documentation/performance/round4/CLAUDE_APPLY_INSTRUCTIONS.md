# Claude Code: review and apply the round-4 delivery

Prepare a review branch from the delivered `IDENTITY.json`, incremental Git bundle and evidence archive, then qualify it locally. Do not alter frozen evidence, change the default policy, delete worktrees/archives, or push a remote unless the user explicitly asks for that action.

Primary2 measured source `72ce63ca7b579b7cbe6b5e69d11ce9f36296cc52` against baseline `23a1136bb9cdeca205e7444e58a4aedbb66f6a65`. First candidate `259b8ac46177fcd49839f644727da4c04a2417fb` retains its original FAIL/HOLD. Resolve the full `FINAL_DELIVERY_COMMIT`, bundle ref and filenames/hashes from external `IDENTITY.json`; that placeholder is not a Git ref. Do not guess a branch or JSON key.

The bundle is incremental and requires `a862f8e25ce214f5dbbe66b457e15a349c9004c1` locally. It is not a self-contained repository. Missing prerequisites must come from the user's existing authorized base repository.

## Authenticate and stage

Read local repository instructions. Inspect status, branch, log and configured remotes. Preserve user edits and use a new worktree instead of resetting or cleaning the existing checkout. Do not infer a remote URL from the project name or rewrite remotes.

Verify bundle/archive SHA256 values and the full evidence manifest against `IDENTITY.json`. Set these absolute paths and exact identity values:

```sh
PGM_EXISTING=/absolute/path/to/private/pgm
ROUND4_BUNDLE=/absolute/path/to/delivered.bundle
ROUND4_BUNDLE_REF=REPLACE_FROM_IDENTITY_JSON
FINAL_DELIVERY_COMMIT=REPLACE_FROM_IDENTITY_JSON
ROUND4_REVIEW_BRANCH=review/round4-anytime-routing
ROUND4_REVIEW_TREE=/absolute/path/to/new-round4-review-tree
```

Require the review branch and worktree path to be unused; choose a fresh name/path if they exist. No deletion or forced ref update is needed.

```sh
git -C "$PGM_EXISTING" status --short
git -C "$PGM_EXISTING" remote -v
git -C "$PGM_EXISTING" cat-file -e a862f8e25ce214f5dbbe66b457e15a349c9004c1^{commit}
git -C "$PGM_EXISTING" bundle verify "$ROUND4_BUNDLE"
git -C "$PGM_EXISTING" bundle list-heads "$ROUND4_BUNDLE"
git -C "$PGM_EXISTING" fetch "$ROUND4_BUNDLE" "$ROUND4_BUNDLE_REF"
```

Require `git rev-parse FETCH_HEAD` to equal `FINAL_DELIVERY_COMMIT` from the identity record. Then:

```sh
git -C "$PGM_EXISTING" merge-base --is-ancestor a862f8e25ce214f5dbbe66b457e15a349c9004c1 "$FINAL_DELIVERY_COMMIT"
git -C "$PGM_EXISTING" merge-base --is-ancestor 72ce63ca7b579b7cbe6b5e69d11ce9f36296cc52 "$FINAL_DELIVERY_COMMIT"
git -C "$PGM_EXISTING" branch "$ROUND4_REVIEW_BRANCH" "$FINAL_DELIVERY_COMMIT"
git -C "$PGM_EXISTING" worktree add "$ROUND4_REVIEW_TREE" "$ROUND4_REVIEW_BRANCH"
```

Compare scored source and delivery tip. Executable source, tests, benchmark harness, native sources and package metadata must be unchanged; delivery additions should be documentation/evidence only. Inspect the complete changed-file list and require the source comparison to exit zero:

```sh
git -C "$ROUND4_REVIEW_TREE" diff --name-status 72ce63ca7b579b7cbe6b5e69d11ce9f36296cc52 "$FINAL_DELIVERY_COMMIT"
git -C "$ROUND4_REVIEW_TREE" diff --exit-code 72ce63ca7b579b7cbe6b5e69d11ce9f36296cc52 "$FINAL_DELIVERY_COMMIT" -- src research tests benchmarks pyproject.toml setup.cfg setup.py
```

If executable bytes differ, stop the scored-equivalence claim and report the exact differences. Do not silently replace a frozen file or label an unmeasured implementation as the scored candidate.

## Reproduce and qualify

Follow `REPRODUCE.md`. Restore original v4 and v5 snapshots for their own frozen replay wrappers. Require first-primary replay exit 1 with `replay_ok=true`, and primary2 replay exit 0 with `replay_ok=true`. Reproduce the amended first-primary view separately using the v5 analyzer and byte-compare all three reports. Preserve the old HOLD and both views.

Check the full manifest and both freezes' executed native/comparator hashes; the replay wrapper alone is not a full archive verifier. Preserve `primary2/prior_primary/` and its shared-budget debit. Keep development, shorter-deadline diagnosis, qualification and primary results distinct.

For the private Mac, use host-built native kernels and a newly qualified host-built libDAI driver. Set `PGM_LIBDAI`, `PGM_LIBDAI_QUALIFICATION`, `PGM_NATIVE_CACHE`, compatible `CC`/`CXX`, private `PGM_RECORDS_ROOT`, and independent `H4A_PACKET`/`CBI_COUNTEREXAMPLES` overrides as appropriate. Bind an explicit same-host parity reference or `PGM_BASELINE_ROOT`. Keep missing private controls BLOCKED and retain all supervised receipts in new directories. Replaying Linux records is not a Mac timing result.

Do not repeat the benchmark to obtain a better outcome or spend a closed budget. A new experiment needs its own declared scope and budget. No task-specific routing, seed/tolerance changes, coefficient fitting or gate changes belong in this application step.

Accepted remains the default; automatic v5 remains opt-in. Shared return/provenance repairs can affect both policies, but a label alone must not strengthen a guarantee. Keep strict exact computation, numerical enclosure, certified model perturbation and PAC classifications separate.

## Apply or publish within the explicit request

Preparing a branch and authorized local qualification does not authorize a remote push. This delivery made no remote push. Return the reviewed commits, source-equivalence check, replay results, Mac qualification results and remaining BLOCKED items.

If the user explicitly requests local target-branch integration, first verify the target's clean state and ancestry, then use only a fast-forward merge of the reviewed delivery commit. Do not reset, rebase, cherry-pick, force-update or overwrite a divergent branch. Divergence needs a separate reviewed integration decision.

If the user additionally asks to publish, obtain the intended remote and target branch from their request and existing configuration. Verify both fetch and push URLs match the expected private repository; do not substitute a remote. Fetch it and require the local and remote target tips to be ancestors of the reviewed delivery commit. For explicitly authorized `main` integration/publication:

```sh
PGM_REMOTE=REPLACE_WITH_CONFIRMED_REMOTE_NAME
git -C "$PGM_EXISTING" remote get-url "$PGM_REMOTE"
git -C "$PGM_EXISTING" remote get-url --push "$PGM_REMOTE"
git -C "$PGM_EXISTING" fetch "$PGM_REMOTE"
git -C "$PGM_EXISTING" merge-base --is-ancestor "$PGM_REMOTE/main" "$FINAL_DELIVERY_COMMIT"
git -C "$PGM_EXISTING" merge-base --is-ancestor main "$FINAL_DELIVERY_COMMIT"
git -C "$PGM_EXISTING" switch main
git -C "$PGM_EXISTING" merge --ff-only "$FINAL_DELIVERY_COMMIT"
git -C "$PGM_EXISTING" push "$PGM_REMOTE" main:main
```

Run those steps only after confirming a clean target checkout, the intended remote/branch and explicit authorization. If another worktree owns `main`, use that clean worktree instead of forcing a switch. A normal push rejection means the remote moved: fetch, inspect and stop for review rather than forcing. If the user requests publication of the review branch only, publish that branch only and leave `main` unchanged.

Keep every existing worktree, private record, original archive, receipt and report. No cleanup deletions are part of applying this delivery.
