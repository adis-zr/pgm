# BN_13: retained evidence and release consequence

The frozen historical preservation gate fails, so release remains **HOLD**. This diagnosis does not waive or reinterpret that gate.

In the current campaign, all four PGM arms fail repeat 1 with zero published coordinates and complete repeat 2. The failing block workers are stopped at their work deadline with clean ownership receipts. They do not return mechanism/draw/certificate checkpoints, so the precise cause of the missed completion is not observable.

| Current arm | Repeat1 | Wall (s) | Repeat2 | Wall (s) | Repeat2 draws |
|---|---|---:|---|---:|---:|
| BASE_ACCEPTED | DEADLINE, 0/232 | 19.4330 | COMPLETE, 232/232 | 18.7913 | 1,186,816 |
| PGM_ACCEPTED | DEADLINE, 0/232 | 19.4304 | COMPLETE, 232/232 | 18.1961 | 1,180,672 |
| BASE_AUTOMATIC | DEADLINE, 0/232 | 19.4269 | COMPLETE, 232/232 | 18.7357 | 1,213,440 |
| PGM_AUTOMATIC | DEADLINE, 0/232 | 19.4294 | COMPLETE, 232/232 | 19.2929 | 1,235,968 |

Automatic repeat 1 has practically identical admitted work time: 19.334849s baseline versus19.334699s candidate. Successful repeat 2 cells use block PAC with the existing proposal, schedule and risk allocation. Candidate and baseline source differ only in dense structural-kernel integer addressing.

Prior round2 automatic completed both repeats at 18.8129s and19.3474s, with 1,227,776 and1,220,608 draws. Current successful automatic repeat 2 cells use 1,213,440 baseline and1,235,968 candidate draws. These observations show varying completion outcomes near the deadline. Retained evidence does not identify the failed cells’ draw deficit or the cause.

The shared failure is not evidence of a candidate-specific regression. It is still the missing historical completion required by the predeclared gate. linkage_13 is a new current completion; it cannot offset BN_13 for preservation.

No inference was rerun and no engine or frozen result was changed for this diagnosis. Full numerical records are in BN13_DIAGNOSIS.json.
