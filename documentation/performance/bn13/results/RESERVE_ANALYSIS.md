# BN_13 reserve diagnostic

Once-frozen diagnostic of earlier engine stop; no production change, no historical-gate waiver and no claim that0.25s is a universal or optimal reserve.

| Cell | Outcome | Valid delivered coordinates | CLI wall s | Shared states match | Construction metadata match |
|---|---|---:|---:|---|---|
| reserve_baseline_automatic_s1_r1_20s | PARTIAL | 166/232 | 19.3824 | True | True |
| reserve_candidate_automatic_s1_r1_20s | PARTIAL | 166/232 | 19.3836 | True | True |
| reserve_candidate_automatic_s2_r1_20s | PARTIAL | 166/232 | 19.3838 | True | True |
| reserve_baseline_automatic_s2_r1_20s | PARTIAL | 160/232 | 19.3984 | True | True |

Valid partial coordinate instances: 658. All four outputs valid: True. Integrity issues: 0.

Observed timing (instrumented; different restored host):

| Cell | CPU/wall | Draws/stream s | Recorded prep phase sum s |
|---|---:|---:|---:|
| observed_baseline_automatic_s1_r1_20s | 0.9971 | 64740.1 | 2.2013 |
| observed_candidate_automatic_s1_r1_20s | 0.9977 | 68124.4 | 1.9576 |
| observed_candidate_automatic_s2_r1_20s | 0.9968 | 67538.4 | 1.8570 |
| observed_baseline_automatic_s2_r1_20s | 0.9985 | 63976.4 | 1.8293 |
| observed_candidate_automatic_s1_r1_30s | 0.9988 | 66281.7 | 1.9099 |
| observed_baseline_automatic_s1_r1_30s | 0.9979 | 63568.7 | 1.8491 |
| observed_baseline_automatic_s2_r1_30s | 0.9982 | 64154.6 | 2.0796 |
| observed_candidate_automatic_s2_r1_30s | 0.9984 | 60538.3 | 1.9850 |

Prior completed-cell stream rates:
- Round2: 72875.1–75674.2 draws/s (8 completed cells).
- Round3: 73181.6–75089.0 draws/s (4 completed cells).

Qualifications:

- The0.25-second value was selected once for a causal diagnostic and was not retuned; it is not a production optimum.
- Advancing the half-budget construction cutoff by0.125seconds is an intervention too; construction metadata and fixed-draw hashes are checked explicitly.
- Valid partial coordinates are the endpoint; no new completion or historical-preservation pass is claimed.
- Observer cost remains in every observed/reserve request. The original732 scored cells remain unchanged.
