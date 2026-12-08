# Reviewing FM37

Use a checkout containing the real prerequisite `a5323f9ae2763048e23d1f059691c012c6c7f169`. The incremental bundle contains only the new research and documentation history. To review in isolation, verify the bundle and create a detached worktree. Set BUNDLE to the absolute path of pgm-fm37.bundle and REVIEW to a new directory.

```sh
base=a5323f9ae2763048e23d1f059691c012c6c7f169
git bundle verify "$BUNDLE"
git fetch "$BUNDLE" refs/heads/research/fm37-finite-precision-closeout
git worktree add --detach "$REVIEW" FETCH_HEAD
cd "$REVIEW"
git rev-parse HEAD HEAD^{tree} HEAD:src HEAD:tests
git diff --name-status "$base" HEAD
git diff --exit-code "$base" HEAD -- src tests
sha256sum -c documentation/promedas37/FREEZE.sha256
sha256sum -c documentation/promedas37/AMENDMENT_1.sha256
```

Compare against the external identity JSON, which avoids embedding the hash of a commit in itself. All additions must live in documentation/promedas37 or research/promedas37. The two freeze lists deliberately exclude the final documents and new receipts. Their final identities are bound by Git and the delivery manifest.

## Evidence without rerunning

The archive contains the local bundle, delivery identity, verification record, the cumulative reading edition and exact repository paths for the FM37 records, the frozen source subset and historical inputs to the arithmetic check. Its internal SHA256SUMS covers every other regular member. The external manifest hashes the compressed archive and all members, including SHA256SUMS. Compare the compressed SHA-256 before extraction. In the extracted FM37 directory run `sha256sum -c SHA256SUMS`. The designated prerequisite repository supplies the remaining baseline files.

Read the original reservation and terminal receipt in receipts/01-contexts. Read AMENDMENT_1.md before receipts_v2. Each numbered folder has a prospective reservation, an exit/closure record, raw output and error stream, and a spawn record if Popen returned a worker. Output hashes in TERMINAL.json bind the reservation, spawn if any, and both streams. The environment identity is in receipts_v2/02-contexts-retry/stdout.log. Job 03 records actual and upper constants, 04 the recurrence tests, 05 and 06 the exact controls, and 07 the inventory. In 07 use price_fields as the ordered column keys for price_rows. Counts headed if_finished are analytical full-loop counts. They confer no measured work on censored cases.

## Optional independent diagnostic replay

Use Linux x86-64, CPython 3.12.16 with assertions enabled, normal default limits, psutil 7.2.2 and the gmpy2 2.3.2 wheel with MPFR 4.2.2. Compare the binary hashes to provenance/START.txt when claiming a matched environment. No build or install of the inference project is required. Use a new directory outside the worktree.

```sh
python -m pip install --target ../deps-fm37 gmpy2==2.3.2 psutil==7.2.2
PYTHONPATH=../deps-fm37 python -B research/promedas37/own_v2.py ../fresh-fm37-receipts
```

The amended controller reads the original blocked receipt and carries its debit. Do not rerun the obsolete controller. Verify that 02 through 07 exist with PASS, exit zero and closure true. Check terminal records even if the owner exits zero, since it deliberately stops after a recorded failure. Compare mathematical fields and assertions, allowing host paths, process IDs, timings, RSS and logs containing those values to differ. For comparison with a new independent review budget, separate the two seconds carried from the blocked attempt. No worker launches a public campaign. This replay does not authorize replacing a historical result.

The gmpy2 source distribution used for the binding audit is at [the versioned release](https://pypi.org/project/gmpy2/2.3.2/#files). Use its recorded SHA-256. It is separate from the installed wheel. The cited external implementation and manuals are dependencies of the reasoning, with no redistribution of those sources in this delivery.
