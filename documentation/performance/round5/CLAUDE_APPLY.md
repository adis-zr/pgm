# Claude Code: restore, review and qualify the cumulative query-adaptivity delivery

Both frozen panels completed with validity **PASS** and release **ELIGIBLE**. The 732-cell all-marginal matrix records automatic completing 54/61 tasks and accepted completing 45/61, with preservation gates satisfied and no own-policy cost flags. The 720-cell query-contract panel records automatic completing 43/60 requests against the baseline's 41/60, with no confirmed coordinate or cost loss. Verify these recorded decisions through replay; they are Linux evidence, not a new Mac performance claim.

Restore the delivery into an isolated local review checkout, reproduce the recorded evidence, and qualify the reviewed source on the user's Mac. Preserve the existing checkout, all branches, worktrees, private records, archives and failed attempts. This instruction does not authorize a remote push, merge into `main`, source repair, policy promotion or another performance campaign.

The public default remains `accepted`. Query adaptivity belongs to opt-in `automatic`, policy version `structural-portfolio-6`. Shared backend code may affect explicit policies; unchanged defaults do not imply that every implementation byte is unchanged. Keep exact, deterministic-enclosure and PAC outcomes distinct. A diagnostic radius wider than the requested epsilon is not a published answer.

## Fixed identities and delivery record

| Identity | Exact value or required source |
|---|---|
| Published bundle prerequisite | `a862f8e25ce214f5dbbe66b457e15a349c9004c1` |
| Prior repair delivery and round-5 baseline | `67bca390807efc115a9ad89aa649526503685ef4` |
| Frozen round-5 measured implementation | `168abcdcb2d531b587969660dff190d6bf967088` |
| Working branch used for this round | `feat/query-contract-adaptivity` |
| Final documentation-only delivery commit | `DELIVERY_IDENTITY.json` field `delivery_commit` |
| Cumulative bundle filename, SHA256 and exported ref | `bundle.file`, `bundle.sha256`, `bundle.ref` in that identity |
| Evidence ZIP filename, SHA256 and external identity filename | `evidence.file`, `evidence.sha256`, `evidence.identity_file` in that identity |
| Final recorded validity and release decisions | Both panels: PASS / ELIGIBLE; require reproduction from the completed evidence |

The top-level `DELIVERY_IDENTITY.json` also binds `frozen_commit`, `baseline_commit` and `prerequisite_commit`. Require exact equality to the fixed identities above. Read the final delivery hash and artifact hashes from this external record; the final commit does not need to contain its own hash. Treat a missing identity file, missing field or mismatched identity as an incomplete delivery and stop before application.

The prior repair has not yet been pushed to the user's `main`. The cumulative bundle must include that repair and this round, starting at the published prerequisite `a862f8e…`; a bundle whose prerequisite is only `67bca39…` is insufficient for this handoff. Verify that `67bca39…` is an ancestor of the frozen `168abcd…` and of the final delivery tip. Do not apply only the newest commits or assume the prior repair is already on the remote.

The packet is self-contained for its new commits and evidence **given the exact existing Git prerequisite**. An incremental bundle is not a complete standalone repository. If the user's repository lacks that prerequisite, stop and identify the missing object; use only an authorized source for it. Private inherited-control fixtures and Mac native dependencies are also separate local prerequisites, not evidence files supplied by this packet.

## Authenticate the packet and create an isolated checkout

Read the existing repository's local instructions. Record its current branch, `git status --short`, recent log, worktrees and configured fetch/push remotes without changing them. Preserve user edits. Use new local paths and a fresh review branch; if a path or branch already exists, choose another name. Do not delete, clean, reset, force-update, rebase or repurpose an existing worktree.

The commands below use variables only. Resolve their values on the receiving Mac: `PACKET` is the unpacked handoff directory, `EXISTING_REPO` is the user's authorized base repository, and `REVIEW_ROOT` is a new directory outside both. Read `PACKET/DELIVERY_IDENTITY.json` and set these variables exactly:

| Variable | Value from the top-level identity |
|---|---|
| `FINAL_DELIVERY_COMMIT` | `delivery_commit` |
| `BUNDLE` | `PACKET` joined with `bundle.file` |
| `BUNDLE_REF` | `bundle.ref` |
| `EVIDENCE_ZIP` | `PACKET` joined with `evidence.file` |
| `EVIDENCE_IDENTITY` | `PACKET` joined with `evidence.identity_file` |

Require the three file fields to name regular files inside the packet. `REVIEW`, `FROZEN_CODE`, `BASELINE`, `EVIDENCE`, `REPLAY_ROOT` and `MAC_OUTPUT` are fresh paths beneath `REVIEW_ROOT`; `PY` is an absolute path to the selected local Python 3.12-or-newer executable. Use an ordinary local JSON reader; do not evaluate JSON strings as shell code.

```sh
BASE=a862f8e25ce214f5dbbe66b457e15a349c9004c1
PRIOR=67bca390807efc115a9ad89aa649526503685ef4
FROZEN=168abcdcb2d531b587969660dff190d6bf967088

shasum -a 256 "$BUNDLE" "$EVIDENCE_ZIP"
git -C "$EXISTING_REPO" cat-file -e "$BASE^{commit}"
git -C "$EXISTING_REPO" bundle verify "$BUNDLE"
git -C "$EXISTING_REPO" bundle list-heads "$BUNDLE"
```

Compare the two hashes with `bundle.sha256` and `evidence.sha256` in the trusted top-level identity before extraction or execution. The evidence ZIP hash must also match its separate external identity. Check the bundle's prerequisite list: the advertised published base must be available, and no undisclosed prerequisite may be required. Its advertised delivery ref must resolve to the exact final commit. Do not proceed on a hash, prerequisite or identity mismatch.

```sh
git clone --no-hardlinks --no-checkout "$EXISTING_REPO" "$REVIEW"
git -C "$REVIEW" fetch "$BUNDLE" "$BUNDLE_REF"
test "$(git -C "$REVIEW" rev-parse FETCH_HEAD)" = "$FINAL_DELIVERY_COMMIT"
git -C "$REVIEW" merge-base --is-ancestor "$BASE" "$PRIOR"
git -C "$REVIEW" merge-base --is-ancestor "$PRIOR" "$FROZEN"
git -C "$REVIEW" merge-base --is-ancestor "$FROZEN" "$FINAL_DELIVERY_COMMIT"
git -C "$REVIEW" switch -c review/query-contract-adaptivity "$FINAL_DELIVERY_COMMIT"
git -C "$REVIEW" worktree add --detach "$FROZEN_CODE" "$FROZEN"
git -C "$REVIEW" worktree add --detach "$BASELINE" "$PRIOR"
```

These commands fetch from the local bundle and create local checkouts. The clone's `origin` may point to the source checkout; it is not an approved publication destination. Retain its configuration and do not push to it.

Record exact `HEAD` values and clean status in all three new checkouts. Review the cumulative history in two parts, `BASE..PRIOR` and `PRIOR..FROZEN`, so the prior repair remains visible. Then verify that the final delivery adds documentation/evidence only:

```sh
git -C "$REVIEW" diff --name-status "$FROZEN" "$FINAL_DELIVERY_COMMIT"
git -C "$REVIEW" diff --exit-code "$FROZEN" "$FINAL_DELIVERY_COMMIT" -- \
  src research tests benchmarks pyproject.toml setup.cfg setup.py
```

Inspect every changed path, including paths outside that explicit source list. Confirm no executable package, tests, benchmark harness, native source, dependency configuration or policy bytes changed after the freeze. Documentation-side packet/review helpers must remain clearly separate from the measured implementation. If any measured source differs, stop the scored-equivalence claim and report the exact diff; do not fix the discrepancy silently.

## Verify and replay recorded evidence

Use a standard ZIP tool to list the authenticated archive, reject traversal, links and duplicate members, and extract it into a fresh directory. Its payload root is `evidence/`; set `EVIDENCE` to that extracted directory. The archive helper is `packet_tools/packet_round5.py`, and its separate external identity uses schema `PGM_ROUND5_EVIDENCE_IDENTITY_1`. Verify the archive using the shipped helper:

```sh
"$PY" "$EVIDENCE/packet_tools/packet_round5.py" verify "$EVIDENCE_ZIP" \
  --identity "$EVIDENCE_IDENTITY" --output "$REVIEW_ROOT/archive-verification.json"
```

Require `all_ok: true`. This verifies the archive SHA256 and size, full manifest coverage, extracted file hashes/modes, freeze artifacts, and the archived receipt rollup. It does not by itself qualify the algorithm or establish a performance win. Inspect `within_declared_budget` separately. The helper extracts a temporary verification copy; also check every member of the working `EVIDENCE` tree against `EVIDENCE_MANIFEST.json` before and after replay. Do not mistake re-verifying the original ZIP for checking the working extraction.

Use the **exact frozen** replay helper, not a current unrelated checkout. Put source, evidence and replay output outside all creator roots named in each freeze; the helper explicitly denies reads from those roots. Output must be new and outside evidence and source:

```sh
"$PY" "$FROZEN_CODE/benchmarks/external/replay_performance5.py" \
  --code-checkout "$FROZEN_CODE" --run-dir "$EVIDENCE/all-marginal" \
  --output-dir "$REPLAY_ROOT/all-marginal"

"$PY" "$FROZEN_CODE/benchmarks/external/replay_performance5.py" \
  --code-checkout "$FROZEN_CODE" --run-dir "$EVIDENCE/query" \
  --output-dir "$REPLAY_ROOT/query"
```

Capture each command's stdout, stderr and exact exit code separately. Do not place these commands in a `set -e` chain that discards the second replay after a faithful HOLD. The default expected report directory is the phase's run directory; if the actual final packet deliberately separates reports, use `--expected-dir` with the exact delivered report directory and record that binding.

| Replay exit | Meaning and required handling |
|---|---|
| `0` | Byte-identical replay with validity PASS and release ELIGIBLE. Inspect the receipt; do not infer broader claims. |
| `1` | May be a faithful reproduction of a validity/release HOLD. Require `replay_ok: true`, inspect the recorded decisions, and preserve HOLD. |
| `2` | Replay, provenance or evidence mismatch. Stop and report it. |

For this delivery, expect exit 0 from both replays. Require each new `REPLAY_RECEIPT.json` to report `replay_ok: true`, all report byte comparisons identical, `protected_evidence_unchanged: true`, validity PASS and release ELIGIBLE. The query replay also compares `CONTRACT_MAP.svg`. Reconcile the complete inventory of 732 all-marginal and 720 query cells. An unexpected HOLD or any mismatch must be retained and investigated, not rewritten to match this summary. Keep validity and release eligibility separate. A faithfully reproduced HOLD is a review result and **must not be merged**.

Preserve interruption evidence, abandoned attempts, all failing qualifications, raw cells and logs, root receipts, explicit external interruption charges and the original budget declaration. Do not replace an earlier failure with a successful retry, omit its cost, rewrite archived paths, or rerun cells to improve the result. If the packet also includes separate prior-round raw evidence, replay that evidence with its own frozen helper and instructions; current-round replay does not revalidate prior-round raw results.

The interruption accounting includes a conservative **1,754-second external bound** for the user-interrupted root and a separate **1-second prelaunch reconciliation**. Preserve their original classification and supporting evidence. They are not measured terminal supervisor receipts; do not present them as measured inference durations or add them twice to the corresponding reconciled total. Read the full rollup and its interruption disclosures before describing the budget outcome.

Read the committed theory and plan at `documentation/performance/round5/THEORY_AND_IMPLEMENTATION.md`, `benchmarks/external/PERFORMANCE_ROUND5_PLAN.md` and `benchmarks/external/PERFORMANCE_ROUND5_PLAN.json`, together with the delivered final reports, audit and accounting files identified by the manifest. Read the supplemental scope and frozen-SVG-label clarifications alongside the byte-preserved frozen reports and chart; do not edit frozen outputs to incorporate those clarifications. Query adaptation concerns the declared original-variable marginal coordinates and implemented methods; it does not introduce arbitrary joint-query inference. Any reported browser-QA limitation of a supplementary interactive atlas concerns that presentation and remains separate from the frozen engine validity/release gates.

## Qualify on the receiving Mac

Recorded-data replay launches no inference and establishes no Mac latency or libDAI speed claim. Local qualification is a separate run with Mac-built binaries. A new Mac performance matrix requires a separately declared scope, budget, committed freeze, same-host baselines and explicit authorization; do not reuse or append to the completed Linux campaign.

Use a local Python environment satisfying the committed `pyproject.toml` (`Python >=3.12`, NumPy, gmpy2, psutil and SciPy) plus pytest and the wheel-build tools (`build`, compatible setuptools and wheel). Reuse the user's suitable environment or create a fresh environment under `REVIEW_ROOT`. Record `sw_vers`, `uname -m`, Python/dependency versions, Clang versions, source hashes and all relevant environment settings. Record environment preparation separately from qualification. Set `PY` and `BUILD_PY` to absolute executables; do not upgrade or mutate an unrelated existing environment.

Select compatible Clang `CC` and `CXX`, preserving the repository's strict floating-point flags. H4 additionally needs GMP and MPFR development headers/libraries. Use fresh, distinct `PGM_NATIVE_CACHE` paths for baseline and candidate. Do not load archived Linux `.so` files or reuse a native cache from another architecture. The repository-native setup command is `python -m pgm.runtime.build --h4`.

Set private fixture overrides only to real user-provided local paths when available: `PGM_RECORDS_ROOT`, and independently `H4A_PACKET` and `CBI_COUNTEREXAMPLES`. An absent declared private fixture may remain BLOCKED; a failure with available inputs is FAILED, and a timeout stays TIMEOUT. Do not add `--allow-failures`, fabricate fixtures or weaken a control to obtain a green summary.

If available, use a Mac-built libDAI 0.3.2 driver from the tracked `benchmarks/external/comparators/libdai/libdai_mar.cpp`. Set `PGM_LIBDAI` to that executable and qualify that exact file in a new directory:

```sh
cd "$REVIEW"
"$PY" benchmarks/external/comparators/libdai/qualify.py "$MAC_OUTPUT/libdai-qualification"
export PGM_LIBDAI_QUALIFICATION="$MAC_OUTPUT/libdai-qualification/LIBDAI_QUALIFICATION.json"
```

Require its `all_ok` and binary hash to match the selected executable. The comparator build script uses a Linux makefile; it is not a Mac build recipe. If no suitable Mac driver is available, retain the explicit comparator skip/block as an unresolved limitation and continue useful portable checks. Do not call that a fully qualified comparator or a libDAI performance comparison.

Generate a new same-host baseline parity reference at the pinned prior repair. `BASELINE_CACHE` and `CANDIDATE_CACHE` below are new Mac cache directories. Keep all command logs and exit codes under `MAC_OUTPUT`; stop on setup/reference failure rather than generating a replacement reference from the candidate:

```sh
cd "$BASELINE"
env PYTHONPATH="$BASELINE/src:$BASELINE" PGM_NATIVE_CACHE="$BASELINE_CACHE" \
  "$PY" -m pgm.runtime.build --h4
env PYTHONPATH="$BASELINE/src:$BASELINE" PGM_NATIVE_CACHE="$BASELINE_CACHE" \
  "$PY" tests/parity/generate_reference.py "$MAC_OUTPUT/parity-baseline67.json"

cd "$REVIEW"
export PGM_NATIVE_CACHE="$CANDIDATE_CACHE"
export PARITY_REFERENCE="$MAC_OUTPUT/parity-baseline67.json"
unset PGM_BASELINE_ROOT
sh tests/qualification/qualify.sh "$PY" "$BUILD_PY" "$MAC_OUTPUT/qualification-attempt-1"
```

The final scratch directory supplied to `qualify.sh` must not exist. The parent `MAC_OUTPUT` must exist. The baseline generator rewrites its canonical test fixtures; inspect the baseline diff afterwards and require unchanged tracked bytes. Use the pinned baseline reference explicitly; do not inherit an ambient parity file, use the Linux reference as same-host evidence, or regenerate a candidate reference to hide a mismatch.

`qualify.sh` runs these existing checks and records per-step logs and exit codes:

| Step | Repository command or check |
|---|---|
| Native setup | `python -m pgm.runtime.build --h4` |
| Full portable/public tests, including query controls | `python -m pytest tests -q -rA -p no:cacheprovider` |
| Candidate parity and comparison | `tests/parity/generate_reference.py`, then `tests/parity/compare.py` against the explicit same-host reference |
| DGP10 controls | `python -m research.campaigns.hp.check_dgp10` |
| DGP10 oracle | `python -m research.campaigns.hp.dgp10_oracle` |
| Inherited D1–D90 controls | `tests/qualification/run_inherited_controls.py` with a 900-second per-control timeout and explicit classifications |
| Specialist conformance | `pytest tests/specialists tests/benchmark_legacy` with collection errors retained |
| Wheel build | `python -m build --wheel --no-isolation` from an isolated package-source copy |
| Installed-wheel relocation | `tests/qualification/clean_wheel_relocation_test.py` against the built wheel |

Inspect `qualification/QUALIFICATION.json`, `COMMANDS.log`, the full test logs, `parity_report.json`, DGP10 results, `BLOCKED_CONTROLS.json`, wheel hash/contents and `clean_wheel_relocation.json`. Require all required step exit codes to be zero, parity IDENTICAL, DGP10 and oracle success, and relocation PASS for a complete qualification. Report BLOCKED private controls and all other skipped tests explicitly even when the aggregate qualification reports PASS. Inspect both initial and final tracked diffs; local build artifacts must not alter measured source. The Linux test counts are not a substitute for the Mac receipts.

Retain setup failures and every qualification attempt in new numbered directories with their environment and logs. If an infrastructure dependency can be corrected without source changes, record the correction and run the affected qualification anew. If source changes are needed, stop this application and report the proposed repair separately: it would no longer be the frozen implementation. Supervise local qualification with a distinct local accounting record; do not append Mac work to closed Linux ledgers.

## Return the review before any publication

Return the authenticated hashes and full commits; confirmation that both the prior repair and this round are included; the source-equivalence diff; archive/working-manifest checks; both replay receipts and their validity/release decisions; Mac environment, build and qualification results; every failure, skip and private-fixture block; and the precise local branch/worktree prepared for review.

Any delivered HOLD, replay mismatch, source mismatch, failed required local control or unreviewed qualification limitation keeps the result in review. In particular, HOLD means **review only: no merge**. Neither successful evidence replay nor successful Mac qualification promotes `automatic` to the default or establishes a new speed advantage over libDAI.

Do not merge or push under this instruction. If the user later authorizes integration/publication, first inspect the intended local and remote target tips and both configured remote URLs, verify that all required review gates are satisfied, and use only the reviewed full cumulative delivery. A divergent target requires a separate reviewed integration decision; do not reset, force-push, discard history or silently drop the earlier repair. Preserve all branches, worktrees, archives and evidence after the review.
