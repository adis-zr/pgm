# Structural DAG classification audit

Positive normalization error occurs in six producing cells: BASE_AUTOMATIC on ALARM, INSURANCE and MUNIN1, in both repeats. The normalized DAG is computed exactly; its original-source-model marginals are enclosed using a model-perturbation allowance. Existing public deterministic guarantees remain valid.

The frozen plan explicitly included “model-normalization enclosures” in its exact-algorithm cohort. Its original result is preserved. The stricter screen below excludes positive-delta structural-DAG routes; this is a separate scientific classification, not a retroactive release-gate change. It does not independently requalify every other route.

| Arm | Frozen cohort | Excluded tasks | Screened cohort | Frozen median PGM/JT, r1 / r2 | Screened median PGM/JT, r1 / r2 |
|---|---:|---|---:|---|---|
| BASE_ACCEPTED | 26 | None | 26 | 12.264609751 / 12.111557375 | 12.264609751 / 12.111557375 |
| PGM_ACCEPTED | 26 | None | 26 | 11.990258050 / 12.893211868 | 11.990258050 / 12.893211868 |
| BASE_AUTOMATIC | 33 | ALARM, INSURANCE | 31 | 2.961025978 / 3.174468156 | 2.057795153 / 2.702901951 |
| PGM_AUTOMATIC | 33 | None | 33 | 1.901013113 / 2.319780144 | 1.901013113 / 2.319780144 |

All six delta fields are at `$.attempts[0].mechanism.stats.components[0].certificate.delta`; corresponding `L` and `U` fields are in the same certificate. Exact rational arithmetic verifies delta = (U − L)/(U + L) in every cell.

| Task | Arm | Repeats | Delta (decimal) | JT-cohort consequence |
|---|---|---|---:|---|
| ALARM | BASE_AUTOMATIC | 1, 2 | 1.00000005e-07 | Exclude |
| INSURANCE | BASE_AUTOMATIC | 1, 2 | 3.75000000140625e-10 | Exclude |
| MUNIN1 | BASE_AUTOMATIC | 1, 2 | 5.046599999708433e-07 | Outside mutual JT cohort already |

Exact rational deltas (same fraction in each repeat):

- **ALARM:** `19999999/199999980000001`
- **INSURANCE:** `3/7999999997`
- **MUNIN1:** `37094553906064746119919273187182628545582917014775622916969197599954535694284708225360698447585439210353682489632550817737210090325575451218038750176398073142885385200850136423070069157931351229/73504050069765556979748472912415131376593163228164208414408198882878680499802020391101012749624355218400635556404251334518965986869658400852673781961249823601926857114614799149863576929930842068648771`

The JSON artifact includes all six raw-result paths and hashes, exact certificate JSON paths, exact deltas, public labels, frozen and screened cohort task IDs, and per-repeat medians.

Analysis input: `/workspace/scratch/226d1e4428b0/switchboard-repair/primary/ANALYSIS.json`; SHA-256 `d33a401234eb7ecbe9e2d0b5df7b06a2f53e733348ac395b5ed563483d704993`.

Method: source and raw JSON reading, small exact-rational checks, and timing-summary calculations only. No inference, tests, builds, source changes or raw-output changes. These two files are the only written artifacts.
