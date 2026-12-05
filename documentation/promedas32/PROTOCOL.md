# FM32 frozen protocol

Base f9bf0cddfa9a3512b75fc437bb640338a11ec925; accepted main 46379545caa7bcb6cd6fbff7fbb8b220008ea538; src tree 1c4ee1b3773b9d34d0613b48a45c186eecf117a0. Only research/promedas32, documentation/promedas32 and focused new tests may change. No push, PR, merge or production integration.

One mechanism: global three-active-random-cause retained summation, generic positive five-bin prior tail, indexed shared prefix recovery. Preserve old action reservations and first publications. No cutoff four, conditioning implementation, learned/fitted constants, source-specific route or tolerance/budget changes.

## Inputs frozen before evaluation

All 80 questions are the exact model/evidence/query inventories from the archived Round31 automatic FREEZE.json. Raw archive 9,591,624 bytes, SHA-256 906c3c9ff8cdef3e0ed2d94670ed9cbb876e7b5336b545d3a9226389b02b2268. Original CHOICES.csv is 18,689 bytes, SHA-256 73d5f9c361459064b853e7d367f8e33617b69c767eba2292df5c4bd09273dfda, preserving CRLF. All 5,196 archive manifest files verified. Relocation creates a new inventory and records the original hash; old receipts are never rewritten.

`research.promedas32.prepare` makes PANEL.json, TARGETS.json, controls/FREEZE.json, FORCED.json, meter and IDENTITIES.json. Every input and reference has byte/hash binding in the frozen identities copied beside this protocol. Controls are R=6,8, h=1/16, other priors 1/(4R), ordinary inhibition exactly the unchanged Round30 hash-defined quarters, broad inhibition 1/(16R), leak 3/4, broad cause first/last. Both singleton (original variable 0, states 0/1) and full unobserved coordinates are used: eight questions, four original-source models. The independent exact signed source solver computes full references without using FM32 truncation/tail/recovery. The two large targets are additionally relabeled by v -> (v+1) mod n with all factor scopes/evidence/queries/reference coordinates transformed: four questions. These are mechanism controls, not a blind cohort.

## Fixed contract and gates

s=source entries+scope references+requested coordinates+1; B=4096+256s+256s² directed MPFR endpoints for the entire numerical path; p=256+2 bit_length(S+2n+1), existing scalar-width domain. epsilon=1/200, delta=0. Each request: 120 s internal, 122 s owned outer, 2 GiB planned workspace and sampled 3 GiB process-tree cap. Source recognition, planning, earlier failed work, recovery, checking and publication are measured. Python VM, MPFR, native and LLVM units stay separate.

1. Original-model enumeration and independent recurrence/mass checks, forged/self-hashed plans, observed/fixed/repeated roots, hard zeros, no powerful cause, four mandatory causes, internal prefixes, empty queries, numeric range/cancellation, memory/deadline and first-publication preservation.
2. Target the four unresolved questions first. All four must complete before a positive full-panel claim. Each owned exploratory run counts toward the cap of 12 large-target requests.
3. One controls evaluation: eight small positives plus four relabelings, both scopes, independent references. All must complete for a positive verdict.
4. One 80-question automatic plain/count paired campaign, alternating order; require 80/80, zero loss of previous 76, valid original-coordinate certificates, plan/action/arithmetic/answer parity, complete ledgers and process closure. Stop on correctness failure.
5. Twelve forced new-arm requests: four targets plus eight small positives. Admission remains binding. Reuse all unchanged old-arm results; no new libDAI campaign.
6. Focused new tests, relevant Round30/31 tests, and full repository pytest suite once on final code. Do not rerun private historical/wheel/external campaigns with frozen src/packaging unchanged. Any missing dependency/check is BLOCKED, not PASS.

Stop at an unfunded price; at correctness failure; after at most two hours active implementation/diagnosis (fixed validation calls excluded); or after initial candidate plus one repair if targets still fail. At most two implementation freezes. A repair gets affected reruns and at most one replacement final campaign; preserve both identities. No tuning from failed panel rows. Negative/partial is a complete task outcome and does not prove a universal lower bound.

## Commands

Set REPO, EVIDENCE, INPUTS and RUNS to absolute paths. Use PYTHONPATH="$REPO/src:$REPO".

    python -m research.promedas32.prepare "$EVIDENCE" "$INPUTS"
    python -m pytest tests/test_promedas32_three.py -q
    python -m research.promedas32.campaign --root "$REPO" --previous "$INPUTS/TARGETS.json" --meter "$INPUTS/meter" --out "$RUNS/targets"
    python -m research.promedas32.campaign --root "$REPO" --previous "$INPUTS/PANEL.json" --meter "$INPUTS/meter" --out "$RUNS/automatic"
    python -m research.promedas32.campaign --root "$REPO" --previous "$INPUTS/controls/FREEZE.json" --meter "$INPUTS/meter" --out "$RUNS/controls"
    python -m research.promedas32.campaign --root "$REPO" --previous "$INPUTS/FORCED.json" --meter "$INPUTS/meter" --out "$RUNS/forced" --force three
    python -m research.promedas32.audit "$RUNS/automatic" "$RUNS/automatic-audit.json"
    python -m pytest tests/test_promedas32_three.py tests/test_promedas30_rare_causes.py tests/test_promedas31_bounded_plan.py -q
    python -m pytest -q

The exploratory target campaign is paired (8 large requests), leaving at most four exploratory large requests for a repair. The fixed final automatic/controls/forced campaigns do not consume the exploratory allowance. Do not run a replacement merely for a different measured time. Archive failures and interrupted checkpoints. Candidate code/protocol commit precedes the first evaluation. Observer entry allowlist adds only research.promedas32.run; counter binary and observer source are retained. Acceptance does not require identical wall time or an oracle-choice threshold.

Permitted repair execution detail: after six initial exploratory requests the first campaign stopped at a deadline-caused parity mismatch. The final exploratory rerun is TARGETS.json with `--variant counted`, four requests at unchanged limits. This uses ten exploratory requests total; it does not relax the final plain/count parity gate. REPAIR.md records the measured cause and the one repair. No failed-row tuning of inputs, numerical contract, costs or acceptance rules is allowed.
