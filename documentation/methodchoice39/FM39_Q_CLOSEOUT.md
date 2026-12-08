# FM39-Q test-only release closeout

8 December 2026 · Executor recommendation awaiting Field Marshal review

**Recommend clearing the two startup-test blockers.** All 99 checks passed in the single authorized invocation. The reviewed production tree is unchanged. Publication and acceptance remain with the Field Marshal.

## What changed

Repair `7d03cc9b13574b6494f8a3c9ba3748713910094a` adds `query_transport_s` to the two exact expected key sets in `tests/test_runtime_startup.py`. The worker already records that phase. The success and typed-refusal cases still require exact set equality, nonnegative values, K = 2, the expected outcome and the exact published count. Reversing just the two insertions recovers the reviewed file byte for byte. No other test changed.

## Results by exact JUnit identity

| Four-file group | Reviewer passed | Reviewer failed | FM39-Q passed | FM39-Q failed |
| --- | ---: | ---: | ---: | ---: |
| Runtime startup | 2 | 2 | 4 | 0 |
| Query-file transport | 34 | 0 | 34 | 0 |
| Method choice | 28 | 0 | 28 | 0 |
| Query projection | 33 | 0 | 33 | 0 |
| **Total** | **97** | **2** | **99** | **0** |

Joining JUnit class and full parameterized test name found identical 99-node sets, zero new nodes and 97 repeated passes. Only `test_worker_timings_survive_success_and_typed_refusal[False]` and `[True]` changed from failure to pass. No test was skipped, xfailed or deselected in the supplement.

**Combined qualification across recorded revisions** now has **4,649 distinct passing nodes and zero remaining failures**, up from 4,647 passes and two failures. The 47 passing subtests and ten documented optional exclusions are carried forward separately. No fresh full-suite run took place. The original nonzero test exits, reports and all 84 evaluation observations remain intact.

## Ownership and preservation

The unchanged FM39 owner reserved 122 seconds before launching one serial pytest command in the verified test environment, with a 118-second internal cutoff and 3,072 MiB cap. Pytest reported 2.16 seconds and exited 0. The owned clock through terminal persistence was 2.553 seconds, charged as four seconds in a separate ledger. The leader and seven registered worker groups closed without forced termination or survivors. Peak sampled RSS was 96,669,696 bytes for the process tree and 119,242,752 including the owner. Sampling can miss spikes or count shared pages twice. No retry was used.

Before and after the run, all 1,674 original evidence files matched the reviewed archive and manifest byte for byte. The original ledger, failure receipts, protocol, coefficients, source, native artifacts and inputs were preserved. All 519 recorded dependency checks matched. No calibration, benchmark or timing observation was rerun or replaced.

| Boundary | Git identity |
| --- | --- |
| Published prerequisite verified at startup | `9f300c188aa3d9557f53491803df107b65785a67` |
| Reviewed FM39 delivery | `e348adaad7bc9d4e28d188277f7897e856797fb7` |
| Unchanged production tree | `3fcca0a90d151b2f0d6d058199a40aa63c817007` |
| Reviewed tests tree | `be8ab1ad2c6ae51eb16d7d7a4d1b38ed724e43f3` |
| Repaired tests tree | `8e217320b5cfd9ab85fdcc9f75d1af1f0ddba281` |

The companion identity file records the enclosing documentation commit, incremental bundle, changed paths and clean restore. The supporting archive includes the original FM39 archive and manifest, reviewer JUnit evidence, closeout ledger, logs and exact node comparison. Run `python -B reconcile.py` from its extracted `fm39q` directory to audit the receipts offline.

**Stop.** This local delivery is ready for review. No push, merge or successor was initiated. Broader family coverage and harder dense cases follow reviewed publication. Learned construction and unification come later. The two B32 reference obligations remain separate.
