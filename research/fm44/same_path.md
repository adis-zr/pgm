# Conditional bounds on the same trajectory

This diagnostic follows the score freeze. It changes no campaign verdict or timing. It asks how much the interval construction itself contributed once the FM44 representation, proved gap, trajectory and sample counts were held fixed. The four observations are the ALL requests from repetition zero.

| Case | Visits per site | FM44 | DGP10 summable | DGP10 uniform | DGP10 uniform with full post-burn risk |
|---|---:|---:|---:|---:|---:|
| C64 | 236,196 | 0.004785 | 0.008226 | 0.007859 | 0.007701 |
| E64 | 354,294 | 0.004351 | 0.006705 | 0.006380 | 0.006259 |
| FC64 | 236,196 | 0.004731 | 0.008022 | 0.007659 | 0.007511 |
| FE64 | 354,294 | 0.004752 | 0.007578 | 0.007213 | 0.007077 |

Values are maximum coordinate half-widths. FM44 was 30.5–37.9% narrower than the last column. Even assigning DGP10's entire unused raw-occupation allowance to its two response tests left every response half-width above 0.005 at these stopping counts. This isolates a contribution from the interval construction on these four paths. The stopping counts were selected by FM44. This comparison cannot estimate relative time to completion, benefit across all times or behavior on new inputs.

## Reconstruction

The script builds an instrumented private copy of the frozen kernel, reads the original UAI and evidence and validates each recorded input, result and Gram hash. The independent PAC checker first verifies the FM44 algebra. Each original seed, burn and recording length is then replayed once. Each of the four replays matched 64/64 local counts and 3,328/3,328 recorded accumulator entries, including each original Q32 first sum and all twelve harmonic sums per coordinate.

For one conditional observation with stored integer floor r on scale Q = 2^32, the numerical envelope is narrower than one Q32 tick. Use [r−1,r+2] ticks, with endpoints clamped to the support, and center C = Q/4. Add min(|r−C|+2,3C)² in two integer limbs at each visit. The resulting first-moment enclosures and upper second moments are conservative. The extra half-width from first-moment arithmetic is 3/(2Q). All returned DGP10 mean intervals are strictly internal to [0,1]. The comparison uses the accepted response_certificate.py functions response_intervals and certify_group with center 1/4, B = 9/16, grouping by visit count, the original tilt grid and the accepted exact scalar checker.

## Risk and scope

All variants retain half of δ = 10⁻⁶ for burn and use the same proved selected-site gap. Every DGP10 comparison substitutes FM44's 24 fixed checkpoint counts. The one-based checkpoint index j is 11 for the cliques and 12 for the ER graphs. The historical DGP10 spacing is different. The three variants use these moment and mean allowances before division by 64 variables and 256 coordinates respectively.

- Summable assigns each family δ/[8j(j+1)], retaining DGP10's original weights and family shares.
- Uniform assigns each family δ/(8 × 24).
- Uniform with full post-burn risk assigns each family δ/(4 × 24). This matches FM44's total observation risk and checkpoint weights.

The response-only comparison omits DGP10's raw-occupation intersection, planner, rate estimates and publication policy. No simultaneous probability claim is made across these descriptive variants. The original accepted-method comparisons remain separate.

## Reproduction

Run from the repository root on Linux with Python 3.12, project dependencies, g++ and the original evidence directory. Use an absent destination. Compiled diagnostic files live in a temporary directory.

```sh
timeout 150s python research/fm44/same_path.py ../evidence ../same_path_rerun
```

The original run used one core and 11.95 seconds including setup. The summary records exact source hashes, compilation, timing, data identities, checkpoint counts and widths. The four case files retain every additional snapshot and the checked scalar certificates. Input files and original logs remain unchanged.
