# Round 9 final independent audit

**Decision: the frozen statistical PASS is supported. No new blocker was found in the final performance decision. This does not authorize production promotion.**

This was a read-only audit of the final frozen report, paired observations, selected analysis fields, protocol, and relevant harness code. I did not rerun inference, modify the frozen repository, or rerun its analyzer. The numerical check below independently reconstructed the ten statistical comparisons from `PAIRS.csv`; it did not import the frozen statistical module. This audit is not a second exhaustive raw-certificate checker or Mac qualification.

## Identity and completeness

- Main: `b26959890dcf75c1fa72f822d31482655d4dad39`.
- Candidate: `00e3c24e82e0f2aded73a0cdc6550bf9435c6067`.
- Frozen harness: `62edbc7efd613e87ba41ebbb71d51be6b01e697f`.
- Round 8's allocation change is excluded. No production implementation change is part of this experiment.
- The analysis reports 2,748 planned cells, 2,748 recorded cells, and 2,748 terminal receipts, with no missing, extra, duplicate-inventory, or validation issues. Artifact faults are empty. All three Git source closures are checked.
- The frozen checker reports 1,403,903 published coordinate instances and 826,420 comparisons against numerical JT, with zero JT disagreements. Those are checker results, not a new independent proof of every coordinate by this audit.
- Scored charge is 10,037.327893687014 seconds. Frozen pre-scoring charge is 21.128453116001083 seconds over 20 receipts. The analysis total is approximately 10,058.456347 seconds, below the 24,000-second ceiling. Later analysis and packaging belong in the separate delivery sidecar.

## Statistical decision

All eight noninferiority lower bounds exceed their prospectively frozen margins. The narrowest coverage case is all-marginal complete-variable coverage: lower bound approximately -0.017140 against a -0.02 margin. Both time-utility comparisons pass their -0.05 margin. No primary noninferiority interval establishes degradation beyond its margin.

The strict-subset panel contains 50 actual contracts and 400 paired observations. Its completion improvement is **0.08**, with one-sided lower bound approximately **0.020547**. This clears the frozen completion-benefit rule. Its time-utility improvement is approximately 0.028568, with lower bound approximately -0.015431; that separate benefit rule does **not** pass. The completion alternative suffices under the frozen protocol.

Independent binary64 KL inversion and exact-fraction accumulation from the paired CSV agree with all ten recorded comparisons to a maximum endpoint difference of `1.960237527853792e-16`. The audit comparison tolerance was `1e-12`; this was only a cross-implementation numerical check, not a new acceptance tolerance. Frozen decision boundaries were applied literally. Details are in `FINAL_AUDIT_NUMERIC.json`.

## What improved, and what did not

All-marginal completion is unchanged: both engines complete the same 52 of 61 contracts in every repetition, totaling 416 of 488 cells each. Query completion increases from 330/480 to 362/480.

The robust query gains are four contracts on **one exposed model, DBN_16**: `single8`, `small8`, `single8_loose`, and `single8_deterministic`. Each gains eight completions in eight paired repetitions. These are not four newly solved models.

There are still two query completion-loss cells: one on `Grids_11--single2` and one on `blockmap_10_01-0009--single2`. Grids also has two completion gains. Consequently the candidate completes 44 query contracts in every repetition versus 41 for main; it does not preserve every individual timed completion. The ten former holdouts remain 7/10 complete in every repetition and are now exposed descriptive checks.

Individual partial losses also remain: 143 coordinate and 18 complete-variable instances in all-marginal pairs, and 58 coordinate and 13 complete-variable instances in query pairs. Their visibility is required even though the aggregate margins pass. The result establishes aggregate noninferiority within declared margins, not zero regression on every instance or coordinate. No broad libDAI speed-dominance claim follows from these gates. BP outputs remain uncertified points, and comparator timing comparisons must use the actually matched repetitions 1 and 5.

## A/A and uncertainty

The identical-main A/A controls have no completion differences, but do have 43 coordinate-loss and nine complete-variable-loss instances, as well as gains. This directly shows that individual partial outputs can differ between same-code, same-seed runs under a deadline. It does not establish that every candidate loss is ordinary timing variation. The A/A tasks are a different subset, occur before the primary run, and cannot be subtracted from the candidate's loss counts or used to waive a gate.

The confidence calculation remains conditional on independent paired observations under the declared execution regime. Independent seeds, adjacent pairs, and balanced arm order mitigate confounding; they do not prove independence of host noise. The result concerns the fixed exposed panel on this host/build, not unseen-model or cross-platform generalization. Eight repetitions do not establish per-task noninferiority.

## Integration status

The new prospective performance decision is PASS. The earlier frozen HOLD decisions remain unchanged, and the unresolved Mac qualification is neither repaired nor waived. A future integration decision must explicitly resolve the applicable platform qualification and review requirements. This packet is suitable for review, not an automatic merge instruction.
