# Query projection mechanism audit

Audit: PASS; 4 target/repeat comparisons.

| Task | Repeat | Baseline | Projected | Unprojected | Projected wall |
|---|---:|---|---|---|---:|
|DBN_16--single8|1|DEADLINE|COMPLETE|DEADLINE|5.195 s|
|DBN_16--single8|2|DEADLINE|COMPLETE|DEADLINE|5.652 s|
|DBN_16--single8_deterministic|1|DEADLINE|COMPLETE|DEADLINE|5.292 s|
|DBN_16--single8_deterministic|2|DEADLINE|COMPLETE|DEADLINE|5.277 s|

The selected stream executes 1,134,560,402 add/multiply calls versus 1,547,699,346 in the full stream, saving 26.69%. Both retain 4,194,304 configurations, the same positive scaled-component normalizer and exponent, source checks, and tree updates. Requested endpoints, points, guarantee labels, and numerator error exponents match the full stream.

The unchanged rate prices 184,549,376 legacy units versus 135,286,233 query-projected units. This is a scheduling heuristic; it is not a runtime bound. The new-completion contrast jointly changes pricing/admission and numerator execution, so it does not isolate either contribution or prove the full stream could not fit an 8-second forced run.

Limitations:

- The exposed target is a diagnostic anchor, not a new model or independent generalization result.
- UNPROJECTED jointly disables query-conditioned stream pricing/admission and numerator projection. A new completion therefore supports the joint policy-plus-kernel change; it does not show that a forced legacy full-numerator stream could not finish the 8-second contract.
- Same-round all-marginal execution provides a same-input normalizer and arithmetic reference even when the query ablation chooses another algorithm. Its timing is descriptive under a 20-second contract, not an equal-8-second forced-stream control.
- Arithmetic counts omit preparation, allocation, branches and clock checks. Their scheduling-unit ratio is an unfitted heuristic, not a runtime guarantee.
- The recorded binary64 normalizer is for the scaled component model and is not the original partition function Z exposed through the public API.
- No new accuracy or probability-of-failure allowance is introduced.
