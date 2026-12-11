# Automatic public preservation

The historical controls test the installed public entry point against main `65fb22985d6adbca9393b437beb84330742b20db`. Every pair retains the same request, seed, 3072 MiB limit and original query spelling. The input packet includes the model, its adjacent evidence sidecar, independent references where available, the original inventories, the selected requests and origin hashes. The canonical `requests.json` SHA-256 is `99ae4f87010d53b2f20660ca3ca82a613ebe68eff34e8b22ae5eeb013b33edca`.

| Serial panel | Paired requests | Public contract | Source and purpose |
|---|---:|---|---|
| FM35 | 192 | CLI 7.5 s, outer 8 s | Both 96-question repetitions from FM35, alternating arm order and original seeds. Includes implicit full, single, eight, exact, tight deterministic and loose auto. |
| FM35 | 80 | API 120 s, outer 122 s | Explicit full and scoped FM33 questions, 67,662 coordinates. Original deterministic epsilon 1/200 and zero delta. Includes rare to three continuation. |
| Anchors | 8 | API 120/122 s for Promedas, 20/22 s otherwise | All eight ordinary FM41 preservation anchors from the [inventory](../../documentation/difficulty41/INVENTORY.json). Includes A128 full recovery, B064 and C096 continuation, grid cuts and bipartite sentinels. |
| Anchors | 2 | API 20 s, outer 22 s | The [FM42](../../documentation/confirmation42/INVENTORY.json) B22-P3-K8 ALL and FOCUSED ordinary requests. Each distinct contract is tested once. |
| Continuation | 20 | CLI 1.5 s, outer 2 s | Every Round 22 single2 control, both repetitions, including ObjectDetection_56. |
| Continuation | 6 | CLI 19.5 s, outer 20 s | Both repetitions of 1aie, 1jer and 1npl. The [closeout](../../documentation/merge-closeout22/REPORT.md) reports partial publications whose sets can depend on the time left. |

These 308 pairs are a public regression panel. The historical FM34 private same-plan probes, counted numerical replays, FM42 pricing repetitions and forced arms are outside its scope. It does not rerun the older 121-task libDAI campaign. FM35 and Round 22 use their original relative order after filtering. Alternating arm order on the ten later anchors starts with base. FM35 retains the 5,400 s cumulative owner allowance and reserves the full next outer limit.

A serial launch has one job at a time. The optional Linux CPU list runs the three panels concurrently, with one core affinity per panel and one request at a time on each. Each pair runs back to back on the same logical CPU. Cross-panel wall order is unspecified. This measures same-host preservation under that load. Clocks, contention and startup can differ from the original campaigns. No retries or outcome-based substitutions.

## Reproduction

Run from any directory outside the checkout using an ordinary Python 3.12 interpreter. Supply separate installed base and candidate virtual environments and the same prebuilt `PGM_NATIVE_CACHE` throughout. `ROOT` is the clean candidate Git checkout. `INPUTS` is the extracted `preservation_inputs` directory from the evidence. To reconstruct the inputs directly, put the four exact archives listed in `ARCHIVES` beside each other and invoke `python "$P" prepare --archives "$ARCHIVES" --inputs "$INPUTS"` with a nonexistent destination.

```sh
P="$ROOT/benchmarks/certified_fields/preservation.py"
python "$P" freeze --inputs "$INPUTS" --out "$OUT" --base "$BASE/bin/python" --candidate "$CANDIDATE/bin/python"
python "$P" run --out "$OUT"
python "$P" score --out "$OUT" --inputs "$INPUTS"
```

For a Linux concurrent-panel run append `--cpus 1,2,3` to the freeze command with the desired three available IDs. Omit this argument on macOS. The score step also works on relocated evidence without invoking the solvers. Save fresh scoring in a copy of the evidence directory to retain the original external-check times.

## Scoring

Freeze binds the harness and protocol, exact inputs and schedule, installed sources against the Git blobs, interpreter identities, native cache and relevant environment. The public API and CLI run in fresh isolated processes with the checkout off the search path. The installed supervisor sets zero grace and checks group and descendant closure. FM35 uses a 20 ms recursive RSS sample interval and the additional panels 10 ms. These samples can miss peaks and double-count shared pages. Exceeding 3 GiB or the original outer clock invalidates a publication. The invocation clock spans supervisor start through closure. The owned clock additionally includes supervisor process startup and exit. Phase observations, child CPU and work counters are nested diagnostics. External validation is timed separately.

Check original requested inventory including unpublished coordinates, source binding, plan and worker ties, deadline, mode, risk, guarantee, positive mass and exact fraction endpoint geometry. For original interval references require overlap and worst-case point error within epsilon. Count whole reference containment separately. Integer references use exact numerator/partition ratios. The Round 22 controls have no independent truth supplied and are checked for contract and preservation only. Neither historical times nor historical partial counts replace the contemporaneous base.

Require all FM35 and anchor calls to complete. On every pair retain every valid base coordinate, with equal or stronger guarantee (exact, deterministic, PAC in decreasing order), and every base completion. A partial answer is compared coordinate by coordinate. Invalid records, missing jobs or a changed schedule prevent a pass. Keep every refusal. Ratios are defined only for matched successes. Flag a slowdown on any of the three clocks exceeding both 1.25 times base and 0.1 s added. Report path and available work comparisons, measured phase differences and CPU deltas. A phase difference alone cannot prove a timing cause. Read `SUMMARY.json`, `PAIRS.json` and `RESULTS.json` alongside the per-launch raw records. A zero process exit means the harness ran, and the score file gives the actual decision.
