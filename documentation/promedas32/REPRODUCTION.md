# FM32 reproduction and evidence

Base prerequisite: f9bf0cddfa9a3512b75fc437bb640338a11ec925 on published research/promedas-smoothsort. Final numerical implementation: 8e89e638b3dcb1dd532946531084ef0c144c3e9c. Initial candidate: ba50b13cea000dbd9351659cc0b54e5de65f9f96. Later closeout commits may add documentation/results only. The final incremental bundle advertises refs/heads/research/promedas-cardinality32; its byte count, digest and exact delivery tip are in the separate delivery identity. No publication is authorized by these files.

## Restore and verify

Import the incremental bundle into an isolated checkout containing the exact prerequisite. Use `git bundle verify` and `git bundle list-heads`, verify the advertised tip and prerequisite, then create an isolated local branch. Verify `TIP:src` equals 1c4ee1b3773b9d34d0613b48a45c186eecf117a0 and that changes from base are restricted to research/promedas32, documentation/promedas32 and tests/test_promedas32_three.py. Do not reset a remote branch or main.

The original archive is [PROMEDAS_R31_EVIDENCE.tar.xz](https://chatgpt.com/library?file_id=libfile_fde3_f-6673715dd97c8191bb975b5118df5bca_bbb2ea79caf88191a80b78b93d03e4c5&account_id=personal), 9,591,624 bytes, SHA-256 906c3c9ff8cdef3e0ed2d94670ed9cbb876e7b5336b545d3a9226389b02b2268. It is a required independent input/reference prerequisite, not duplicated in the FM32 archive. Preserve CHOICES.csv CRLF bytes; its SHA-256 is 73d5f9c361459064b853e7d367f8e33617b69c767eba2292df5c4bd09273dfda.

The new evidence archive contains MANIFEST.json, frozen relocated inventories, four small generality and two relabeled models/references, unchanged observer binary with FM32 allowlist, both target attempts, raw supervisor/VM/result/audit records, all qualification logs, admission/source/environment identities and read-only closeout scripts. MANIFEST.json binds every included file's relative path, byte count and SHA-256; source/run/reference bindings remain in each FREEZE.json and RESULTS.json. The manifest does not hash itself. Archive identity and durable link are in EVIDENCE.json.

First verify every manifest entry's exact bytes and SHA-256. Old receipt paths record the historical location; never rewrite them. To replay readers on another host, create explicit path mappings from /workspace/scratch/582cea4d7ad0 to the FM32 extraction root and from its evidence31 subdirectory to the original archive extraction. The generic original source relocation is described in Round31 REPRODUCTION.md. Frozen new launch inventories can be reproduced with:

    export PYTHONPATH="$REPO/src:$REPO"
    python -m research.promedas32.prepare "$R31_EVIDENCE" "$NEW_INPUTS"

This writes fresh launch inventories with original hashes, controls and references. Absolute-path JSON hashes differ by relocation; model/evidence and query/reference contents must retain their bindings. The original archived records remain authoritative for this run.

## Reproduce the bounded result

The recorded initial target evaluation was:

    python -m research.promedas32.campaign --root "$REPO" --previous "$INPUTS/TARGETS.json" --meter "$INPUTS/meter" --out "$NEW_RUNS/initial"

Run only at the initial freeze if intentionally reproducing it. It stopped after six requests at the 64-singleton counted deadline/parity mismatch; it did not silently finish the remaining schedule.

The final repaired evaluation was:

    python -m research.promedas32.campaign --root "$REPO" --previous "$INPUTS/TARGETS.json" --meter "$INPUTS/meter" --out "$NEW_RUNS/repaired" --variant counted

It executed four requests and returned three COMPLETE plus one DEADLINE. The same 120/122 s, 2 GiB planned/3 GiB sampled caps and p/epsilon/delta remain in force. Timings are host observations, not portable promises. This closed the commissioned numerical exploration. A reproduction is not authorization for further task expansion or publication.

The final automatic 80-question paired campaign, twelve controls and twelve forced new-arm requests were not run after this stop. Their inputs/commands are frozen in PROTOCOL.md, but do not label their absence PASS or reuse old results as new qualification. The stock audit module is intended for a completed paired/forced campaign; the evidence's read-only `audit_fm32_targets.py` audits the partial/exploratory raw receipts without requiring their inference outcomes or parity to pass. It performs no inference. On a new host run `FM32_EVIDENCE_ROOT="$EXTRACTED_FM32" FM32_R31_ROOT="$EXTRACTED_R31" PYTHONPATH="$REPO/src:$REPO" python "$EXTRACTED_FM32/audit_fm32_targets.py"`. This applies read-only path relocation while leaving archived receipts untouched.

## Qualification and environment

Python 3.12.16; gmpy2 2.3.2; exact package inventory, platform, observer source/binary hashes and command receipts are in receipts/ENVIRONMENT.json and fm32-frozen/meter/BUILD.json. The observer binary SHA-256 remains 05add6572a3db780100b75eca3d640e3e62fc360d0e58934727b3186c66c7dae. Only its entry allowlist includes research.promedas32.run. VM phase attribution remains inherited; use whole-process totals.

    python -m pytest tests/test_promedas32_three.py -q
    python -m pytest tests/test_promedas32_three.py tests/test_promedas30_rare_causes.py tests/test_promedas31_bounded_plan.py -q
    python -m pytest -q

Focused results: 97 passed; combined relevant results: 298 passed. The full run was executed once on the final implementation and returned failures/skips; exact counts, classification and any limited base comparison are in QUALIFICATION.json. Missing clang++ and the archived qualified compiler path are explicit environment limitations. Never substitute GCC silently: the old native sampler uses Clang-specific strict floating-point flags. Native setup is a separate requirement for those existing tests. Private historical controls, wheel and libDAI campaigns were not rerun.

The original current-host paths in commands/receipts are observations, not dependencies on a model's filename inside the inference algorithm. Runtime admission and certificates use checked source structure and probabilities only.
