# Cross-check of common work for slots 00 and 01

Both receipts concern n = 32, key A, strength 75 and SINGLE. I compared the frozen common ledger with the two existing answer records and the pinned sources. This supplement clarifies the scope of several counters. It changes no frozen definition, outcome, grade, time or admission.

| Receipt check | 00 current | 01 preceding |
|---|---:|---:|
| Owned wall, seconds | 1.245751427 | 19.358558771 |
| Wall outside five controller spans, seconds | 0.000810740 | 0.001096351 |
| Attempt span outside attempt records, seconds | 0.000052500 | 0.000283456 |
| Attempt records | 1 | 4 |
| Workers known to complete parse | 1 | 3 |
| Model and evidence bytes read and hashed by controller plus workers | 284,196 | 568,392–710,490 |
| Worker factor entries parsed as rationals | 8,064 | 24,192–32,256 |
| Descriptor charge per completed compilation, bytes | 228,764 | 228,764 |
| Controller instruction-body SHA-256 input, bytes | 10,487 | 9,625 |

The second residual is inside the attempts span. All five attempted packet bodies reconstructed from the respective records matched their fingerprints. Receipt 01's structural attempt took 0.044434356 s with no worker clock. Its parse, plan consumption and numerical progress remain unknown. The quotient report gives an entry deadline, three polls and zero native attempts. The response report's integer preflight peak of 8,950,312 bytes matches the ledger. The log cache has 7,748 misses and 316 hits. The proposal width of 2.854329413 cut off proof before any Cholesky call.

For slot 00 the opening estimate of 1.000605312 s, 9,568,256 first-look products and 251,821,468 workspace bytes agree with the planner. The model and evidence sizes are separately 142,095 and 3 bytes. Combined charge is 251,821,468 + 1,559,040 + 12 × 142,098 = 255,085,684 bytes. Available forecast time is 17.384141234 s. The actual attempt allowance is 17.383152021 s. The same arithmetic in slot 01's formula-only fields has no selection meaning.

## Supplemental counts and scope corrections

* The frozen support-mask shift count covers only observation. [Initialization](../../src/pgm/planning/features.py#L201) also creates one full mask per free axis and advances its stride. Add A left shifts, A integer subtractions and A stride products per full support pass, separately from observation. Here the two mask phases total 8,560 + 1,024 = 9,584 left shifts per controller.
* The [block forward tape](../../src/pgm/algorithms/block/integrated.py#L1937) reports 187,345,576 actual bytes in slot 01's final stage. This counts the retained sum-group outputs in mbp.fwd. The 310,378,504 planned bytes count **all** group outputs, including max groups. Use the latter for total arithmetic on the completed construction. Q = 38,797,313 and P = 495,043,664 give 3P + 15Q = 2,067,090,687 traffic entries. The difference between the byte counters does not measure spare memory. The reported effective budget of 2,140,521,168 bytes equals 2,560 MiB less the 543,833,392-byte suspended incumbent.
* Across the seven stages of slot 01 the committed draws sum to 1,251,328. The final stage alone has 1,245,184. The total commits imply 40,042,496 binary64 uniforms and 660,701,184 block weight lookups. A uniform here is the output of the NumPy generator. It does not measure field entropy consumption.
* Within [native moments](../../src/pgm/algorithms/block/sampler_kernel.cpp#L132) each row and coordinate has five products, one subtraction, **one absolute value** and six accumulation additions. The frozen moment columns omit the absolute value and the once-per-row centering subtraction. For b rows at width K add bK absolute values and b subtractions. The seven elementwise entries per cell in the retirement receipt include the absolute value and exclude the six reductions. The ledger's seven additions/subtractions per cell include those reductions. They coincide numerically but cover different work. For the final stage bK = 4,980,736, matching 34,865,152 elementwise entries and 29,884,416 reduction entries.
* [The surrounding update](../../src/pgm/algorithms/block/integrated.py#L827) also centers b weights a second time, squares two b-vectors and sums three b-vectors. For each unretired batch these add b subtractions, 2b products and 3(b−1) mathematical additions. There are K+2 center divisions and, for the history writes, 8K products, 11K additions and two scalar additions, exclusive of schedule, variance, coefficient and checker work. Slot 01's final stage reports 1,216 batches with zero retirements, 35 checks and 140 coordinate inversions. No published coordinate resulted. The observed counters cannot resolve the exact number of transcendental instructions, memory transactions or conditional rows materialized.
