# Default PAC partial-retirement arithmetic

Choose `vectorized` as the general partial-retirement update default, preserving
explicit `masked` selection for controlled comparison. This is a one-parameter
default change after the independent fixed-prefix diagnostic; there is no model,
layout, live-fraction or size threshold.

Before round14, certificate matrix arithmetic used ordinary full-width NumPy
operations. Round14's first retirement implementation masked the B-by-K ufuncs
to skip scalar arithmetic for stopped coordinates. The vectorized path restores
the original unmasked matrix operations and reduction layout while committing
only live K-sized histories. It does **not** restore unnecessary responses or
ongoing histories for accepted coordinates: whole-block response skips,
all-stopped global-only updates, immutable first intervals and original K/risk
remain. Actual arithmetic counters continue to report all vectorized work.

The initial round14 BN12 diagnosis lost 6, 16, 2 coordinates across its three
paired repeats and completed 691200, 710656, 717824 draws versus round13's
777216, 811008, 758784. Those losses remain evidence; this decision does not mark
them fixed. They motivated a controlled update-kernel hypothesis, not a proven
attribution of the full runtime difference.

The frozen `pac-update-initial` diagnostic completed all 84 cells under source
`39449b8a122240af234f1ae9c13e1f7386fdf6da`, charged 34.967772191987024 seconds, and
reported no validity issues. All 42 paired live/global/frozen-history bit checks
passed against the independent original recurrence. The 32 measured updates
per cell used B = 1024, K = 16/64/256, fixed synthetic stop masks and three rotated
repeats. These were update microbenchmarks, not inference publications.

| Partial-retirement layout | Vectorized update wins | Vectorized update losses |
|---|---:|---:|
| Interleaved | 18/18 | 0/18 |
| Contiguous prefix | 12/18 | 6/18 |

The masked/vectorized update-time ratio on interleaved pairs ranged from 1.41
to 3.32. Preserve the six contiguous-prefix losses explicitly:

| K / live / repeat | Vectorized divided by masked update time |
|---|---:|
| 256 / 192 / 1 | 1.0945 |
| 256 / 64 / 1 | 1.1885 |
| 64 / 16 / 1 | 1.0064 |
| 16 / 4 / 2 | 1.1523 |
| 256 / 64 / 2 | 1.2323 |
| 256 / 64 / 3 | 1.0620 |

In particular, K = 256 with a contiguous 25% live prefix was slower for vectorized
in all three repeats. The all-live and all-stopped controls share the same code
between selections yet also show elapsed-time variation, including one large
all-stopped relative outlier at millisecond scale. Full-child timing includes
setup, reference computation and observation and is distinct from update-call
timing. There is no claim of dominance across layouts, total runtime or inference
coverage.

The minimal repair is to avoid the new B-by-K masking cost by default, using the
established full-width arithmetic path with the already qualified logical
retirement mechanism. A layout threshold would be a separate unqualified
scheduling rule and is not introduced. Final unit/qualification and unchanged
inference comparisons must still show whether the default recovers BN12 work
without creating other losses.

Evidence bindings:

- `FREEZE.json`: `b32adcf2d495e705ac6154672498ae05fd028f3bd35e9a683cc84cdbbdaaf5e9`
- `JOBS.json`: `96a690b4b2eb1947c204df50204636381176257c1024c2c6135a754b90ccb00c`
- `ANALYSIS.json`: `a79acc8a82058096c93a8f07f2b29bb539ee39a53ebd868863770f8726a42eb0`
- `REPORT.md`: `c7a206dc1ed421dda178f8a8611df99b0d743a436ba1986136a6f64a9dbbe043`
