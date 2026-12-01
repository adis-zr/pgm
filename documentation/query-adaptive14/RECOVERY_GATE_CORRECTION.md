# Supplemental last-variable recovery gate correction

The frozen 36-cell binary recovery comparison remains immutable. Its original
validity and completeness passed, while its intended-execution gate reported
`NOT_ESTABLISHED`. Twelve cells request only the final chain variable. The old
gate required positive `query_work`; that counter counts later replay
eliminations, and there are none after the last variable. It does not count the
final dense table construction, alignment, or publication.

The existing positive-work branch remains unchanged. The added zero-replay
branch applies only to the exact, source-verified binary core28/chain16 or
chain128 `last_interior` contract, with no evidence, the original two requested
states, matching raw source hashes and query binding. It requires actual PAC
draws, one completed dense target with two columns, no shared/on-demand or
conditional recovery, no retained shared program, and exactly 32 retained table
bytes. The candidate must additionally record one completed incumbent aligned
construction and its separately charged 65,536 diagnostic bytes. Exact incumbent
pricing must be completed: zero later eliminations, one requested variable, four
output writes, primary counts `(mul=12, reduction_add=0, div=0, ldexp=2)`, cost 14.
Missing values, Boolean/float stand-ins, partial tables, proposals, and lower-bound
records alone cannot establish this execution. Independent fixture verification
is mandatory before enabling this branch.

The `review-correction` command is a separate supplemental review. It requires an
explicit SHA256 of the original `ANALYSIS.json` and a fresh output directory
outside the original run tree. It authenticates original source Git blobs,
protected source closure, native artifacts, inputs, receipts, public raw records,
and recorded cells. Only this harness file may differ from the original frozen
analyzer dependencies; the original harness identity and the new reviewer
identity are both retained. The original diagnostic rule is reproduced with the
correction disabled before the new rule is evaluated. Exactly the twelve planned
last-variable cells must account for the changes.

The review parses and verifies the serialized fixture identities, but does not
rerun a solver, the exact marginal oracle, or timing measurements. The original
zero-oracle-error verdict is explicitly inherited from the hash-bound analysis.
It writes only `CORRECTION.json` and `CORRECTION.md` in the fresh sibling directory,
including a before/after-stable original evidence hash inventory (excluding the
runner lock and regenerable native caches, with executed native archives checked
separately) and both sets of
diagnostics. It never rewrites the old `ANALYSIS.json`, `REPORT.md`, source roots,
or raw evidence, and never describes the original gate as having passed.

Example (substitute the separately recorded original analysis digest):

```sh
python benchmarks/external/query_recovery14.py review-correction \
  --run-dir /path/to/recovery-full-binary-f \
  --original-analysis-sha256 ORIGINAL_ANALYSIS_SHA256 \
  --review-dir /path/to/recovery-full-binary-f-gate-correction
```

This changes a checker interpretation, not the frozen experiment, its admission
contracts, numerical results, or performance conclusions. No external or dense
campaign harness is changed.
