# Round7 all-marginal regression audit

**The HOLD is correct.** Full completions remain52/61 in both arms, but six matched task/repeat pairs across four models lose55 coordinate-instances and14 complete-variable-instances. Two coordinates—and therefore two full distributions—are lost in both repeats on ObjectDetection_24. The analyzer agrees with the raw answer sets.

| Task/repeat | Baseline → candidate coordinates | Missing coordinates | Missing full variables |
|---|---:|---:|---|
|1jer r2|298 → 282|16|none|
|1qt9 r1|31 → 15|16|none|
|BN_13 r1|172 → 164|8|18, 67, 77, 93|
|BN_13 r2|182 → 172|10|23, 27, 29, 49, 91|
|ObjectDetection_24 r1|1246 → 1243|3|14, 39, 46|
|ObjectDetection_24 r2|1246 → 1244|2|14, 46|

## What is observed

**1jer.** Both arms use the unchanged conditional-bounds producer after the same NUMERIC_RANGE_REFUSED primary. In r2 both spend a 2.0s conditional allowance; baseline finishes77 initial variables/298 coordinates, candidate76/282. Neither completes a propagation pass. The16 missing rows are onvariable72. R1 publishes298 in both arms.

Interpretation: A local construction deadline cuts the initial envelope at different completed prefixes. The recorded route/source change does not explain this; host throughput/cost cause remains unidentified.

**1qt9.** The unchanged0.5s support-closure construction applies on baseline r1 at0.49024s and candidate r2 at0.49614s; the opposite cells skip at0.50004s/0.50134s. Applied closure removes16 states and gives31 published rows versus15. The representation differs (elim_work20284161 vs13697403; mini-bucket splits10 vs12), reversing identically between repeats.

Interpretation: This is a timed construction branch boundary, not merely fewer samples of one common proposal. Runtime sensitivity is directly documented; a lasting candidate-specific causal regression is not established.

**BN_13.** The same PAC route, proposal, Kq232, recovery72, elimination work3108632, cap and split16 appear in both arms/repeats. Candidate completes fewer draws:1048576 vs1127424 inr1,1133568 vs1162240 inr2; publications164 vs172 and172 vs182. Block allowances differ by less than0.0004s. All affected variables differ between repeats.

Interpretation: Smaller completed sampling/certificate prefixes explain the recorded loss pattern. Why throughput is lower in both candidate runs is not identified; identical source is not proof of timing noise.

**ObjectDetection_24.** Same PAC route, proposal, Kq1260, recovery24, elimination work10677933, mini-bucket cap/splits6. Candidate receives more block allowance (18.3403 vs18.2699s;r2 18.3884 vs18.2813s), but executes334848 vs350208 and336896 vs351232 draws. Candidate draws/s are24242.7 vs25161.4 and24549.3 vs25379.9. Baseline publishes1246 both; candidate1243/1244.14:2 and46:1 and thus complete variables14,46 are lost in both repeats.

Interpretation: The observed loss is tied to a smaller PAC prefix under the unchanged route, not reduced allowance, query-mask insertion or altered cap. It is a confirmed measured regression under the frozen gate; its cause is not yet demonstrated to be host noise.

## Is projection accidentally running?

All affected raw results record explicit_subset=false and no stream_query_forecast or projected execution/configuration. The switchboard passes query_variables only for an explicit non-exact subset. All four affected models leave _structure before the new binary query-mask section (nonpairwise or nonbinary). automatic.candidates adds a metadata lookup/false branch but chooses the recorded unchanged dispatch. Candidate block allowances are equal or greater on all PAC loss cells.

No evidence that query-projection computation or extra query metadata is running on these full-marginal cells. Tiny elapsed-time differences can alter bounded closure decisions, initial-envelope prefixes, completed batches and certificate checks. Causal attribution to timing noise remains unproven.

Frozen source hashes match for all seven block-engine files, the block adapter, runtime, switchboard, and publication boundary. This narrows the investigation; it does not prove the repeated throughput loss is random noise.

## Next diagnostic, not executed

Serial, counterbalanced same-source A/A and baseline/candidate checks with identical seed, host/native/runtime identities and physical construction signature recorded. Compare completed batches, samples, certificate-check locations/costs and time in sampler, response and certificate phases. Preserve all outcomes, including failures.

If work prefixes differ, run a non-scored fixed-draw diagnostic at common completed sample counts with the same construction and seed, recording numerical accumulator and certificate state. Compare baseline/candidate at identical work to distinguish arithmetic/trajectory divergence from throughput and check-scheduling effects. Do not relax the public deadline or use this diagnostic as a successful wall-contract answer.

Keep HOLD. A/A variation or equal-work agreement could support a timing explanation but cannot rewrite the original repeated loss or turn this campaign into a no-regression pass.

The JSON sidecar records every affected pair, exact missing coordinates and baseline bounds, attempt timing and construction/sample statistics, source hashes, and evidence paths. No frozen verdict or artifact was modified.
