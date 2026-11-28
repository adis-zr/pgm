# Independent raw-artifact audit of round 4

Checked 732 cells / 732 receipts; 3328.402574 charged seconds.

Independent artifacts/geometry/source/commitment/CLI-summary faults: 0/0/0/0/0.
Exact-rational simplex checks: 211112 variable boxes, including 325 partially published boxes. Deterministic conflicts: 0. Same-repeat JT diagnostic exclusions after 5e-10: 0 / 179272 comparisons.

All 34 frozen validation issues are explained by absent optional checkpoint fields; unexplained issues: 0. The candidate missing-source cohort hole and CLI stale-summary boundary did not occur in these artifacts.

| Arm | Both-repeat completions |
|---|---:|
| BASE_ACCEPTED | 45 |
| PGM_ACCEPTED | 45 |
| BASE_AUTOMATIC | 54 |
| PGM_AUTOMATIC | 53 |
| LIBDAI_JT | 34 |
| LIBDAI_BP | 61 |

HOLD remains after correcting optional-checkpoint analysis: MUNIN1 completion loss and nine confirmed automatic overheads. No scoring rerun or source modification performed.

- PGM_ACCEPTED: completion losses []; cost flags []; material gains []; partial losses/gains 0/1752; confirmed mutually-incomplete coordinate losses [].
- PGM_AUTOMATIC: completion losses ['MUNIN1']; cost flags ['BN_31', 'Segmentation_11', 'Segmentation_12', 'Segmentation_13', 'Segmentation_16', 'blockmap_10_01-0009', 'mastermind_03_08_04-0003', 'mastermind_03_08_05-0003', 'mastermind_05_08_03-0002']; material gains ['ANDES', 'Alchemy_11', 'BARLEY', 'DIABETES', 'MILDEW', 'Pedigree_13']; partial losses/gains 312/62; confirmed mutually-incomplete coordinate losses [].

JT cohort counts and timing reproduce the frozen analyzer's declared classification, which explicitly includes model-normalization enclosures. This is not an endorsement of calling a nonzero model-perturbation bound exact inference on the original model; the separate DAG classification audit reports the stricter original-model cohort.
- PGM_AUTOMATIC: exact cohort 33/34; repeat medians candidate/JT {'1': 1.9010131126907417, '2': 2.31978014441297}; excluded [{'task': 'CSP_13', 'classes': ['PAC', 'PAC']}].
- PGM_ACCEPTED: exact cohort 26/27; repeat medians candidate/JT {'1': 11.990258050001387, '2': 12.893211867720765}; excluded [{'task': 'CSP_13', 'classes': ['PAC', 'PAC']}].
- BASE_AUTOMATIC: exact cohort 33/34; repeat medians candidate/JT {'1': 2.961025977575613, '2': 3.1744681557126455}; excluded [{'task': 'CSP_13', 'classes': ['PAC', 'PAC']}].
- BASE_ACCEPTED: exact cohort 26/27; repeat medians candidate/JT {'1': 12.264609750691907, '2': 12.111557375143516}; excluded [{'task': 'CSP_13', 'classes': ['PAC', 'PAC']}].

BN_13 completes with 232 coordinates in all four candidate cells; this establishes delivery but not a new completion against the same-host baseline, which also completes it.
MUNIN1 loses 156 coordinates in each automatic repeat against a complete baseline. The mutually-incomplete partial gate properly does not count that loss: the completion-preservation gate catches it.
Do not call the repair releasable after correcting the false checkpoint faults. Preserve the frozen FAIL/HOLD analysis and publish any corrected analyzer outputs separately.
JT points provide numerical agreement, not certified truth. Exact-algorithm enclosures are distinct from strict exact arithmetic; both-repeat exposed regression data provide no unseen or scaling claim.

Subsequent semantic review found nonzero structural-DAG normalization error only in BASE_AUTOMATIC on ALARM, INSURANCE and MUNIN1. Only ALARM and INSURANCE belong to its JT mutual cohort. Excluding them changes BASE_AUTOMATIC's original-model-exact cohort from 33 to 31 tasks and its repeat medians to 2.057795 / 2.702902. Candidate PGM_AUTOMATIC's 33-task cohort and 1.901013 / 2.319780 medians are unchanged. The frozen plan's broader declared cohort remains preserved above; this stricter classification is a separately reported scientific correction, not a release-gate change.
