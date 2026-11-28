# Performance round 3

**Release HOLD.** Read [SUMMARY.md](SUMMARY.md) first. It separates the measured improvement, current-run preservation and unresolved historical BN_13 gate.

- [Frozen results](results/REPORT.md), [machine analysis](results/ANALYSIS.json), [paired timings](results/PAIRS.csv), [freeze](results/FREEZE.json).
- [Independent audit](review/independent_audit.md) and [qualification](qualification/QUALIFICATION.json).
- [Construction proof](dense_cursor_proof_and_changes.md) and [prospective development plan](DEVELOPMENT_PLAN.json).
- `archive/PRIMARY_RUN.zip`: complete 732-cell raw packet, inputs bound by hash, receipts, active native artifacts and setup records.
- `archive/DEVELOPMENT_RUN.zip`: the predeclared 32-cell external development pass.
- `archive/QUALIFICATION_EVIDENCE.zip`: before/after launch disclosures, all qualification logs, ownership receipts and native control evidence. Environments and dependencies are not embedded.
- Archive hashes are in `archive/IDENTITY.json`.

Replaying this valid HOLD returns exit 1 with `replay_ok: true`; exit 2 means a replay/provenance failure. Do not mistake a faithfully reproduced HOLD for a failed replay.

- [Independent final review](review/independent_final_review.md) and [BN_13 diagnosis](review/BN13_DIAGNOSIS.md).
- [Full comparison figure](performance_round3_summary.png).

- [Restore test](restore_test/RESTORE_TEST.json) and [analysis replay](restore_test/REPLAY_RECEIPT.json): fresh bundle import, original roots unavailable, byte-identical reports and the unchanged HOLD. Final delivery adds only this evidence and documentation to the restored record commit.
