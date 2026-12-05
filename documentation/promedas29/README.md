# Promedas external work baseline

This extends the frozen Round28 curves with independently observed libDAI 0.3.2
junction-tree and belief-propagation arms. It changes benchmark tooling only.
The supported inference package and its algorithms are unchanged.

## What is counted

`benchmarks.work.external.build` emits optimized LLVM IR, inserts optional
counters into executed instruction segments, and builds a paired uncounted
binary from the same original IR. `counter.cpp` is never instrumented. The
observer is outside the wheel and outside all numerical certificates.

The units are deliberately explicit:

| Quantity | PGM Round28 | libDAI Round29 |
|---|---|---|
| Control and implementation work | CPython VM instructions, by phase | Optimized LLVM IR instructions, by phase |
| Arithmetic | Exact rational calls and operand widths | Scalar floating operations, by kind; binary64 inference, binary32 hash bookkeeping |
| Native numerical component | Existing executed contraction add/multiply counters | All instrumented C++ arithmetic, with inference separated |
| Opaque implementation | C-call boundaries and available input extents | Named external-call boundaries and bulk-memory byte extents |
| Completion | Owned-process closure and every terminal observer record | Owned-process closure, matching solver PID, terminal record, no overflow |

Neither instruction total includes the interiors of opaque external libraries.
The instruction columns are different abstract-machine units, not retired CPU
instructions. Do not divide them to claim a speedup. Arithmetic counts also
need their precision: an exact rational multiplication can involve thousands
of bits. Within-engine growth ratios can share a graph.

For a completed call, each original instruction belongs to exactly one counted
segment on its executed path. Calls and terminators end a segment. A throw does
not charge an unexecuted suffix. PHIs count on entry to their block. Arithmetic
SIMD lanes, if emitted despite the disabled-vectorization flags, count separately
from vector instructions. The compiler verifies every transformed module.
Known-count controls cover loops, branches, PHIs, exceptions, nonreturning calls,
dynamic memory-copy volume, missing terminal records, and interrupted counter
transactions. A killed process has provisional spent-work counters, not a total
work claim; a partial counter update is explicitly marked inconsistent.

## Reproduction

Use the same Clang 21.1.5/Linux observer environment and pinned libDAI 0.3.2 and
Boost 1.83 headers recorded in `benchmarks/external/provenance/LIBDAI_BUILD.json`.
GMP/GMPXX headers and libraries are needed. Explicitly set `CXX` to Clang 21.1.5.
All output directories must be new. The examples assume `$ROUND28` points to
the restored Round28 evidence and `$ROUND29` is a new scratch directory.

```bash
python -m benchmarks.work.external.build \
  --source /path/to/libDAI-0.3.2 --boost /path/to/boost_1_83_0 \
  --out "$ROUND29/libdai-ir"
PGM_LIBDAI="$ROUND29/libdai-ir/libdai_plain" python \
  benchmarks/external/comparators/libdai/qualify.py "$ROUND29/qualification/plain"
PGM_LIBDAI="$ROUND29/libdai-ir/libdai_counted" python \
  benchmarks/external/comparators/libdai/qualify.py "$ROUND29/qualification/counted"
PGM_EXTERNAL_IR_BUILD="$ROUND29/libdai-ir" python -m pytest tests/work -q
python -m benchmarks.work.external.run \
  --build "$ROUND29/libdai-ir" --qualification "$ROUND29/qualification" \
  --inventory "$ROUND28/panel/INVENTORY.json" \
  --inventory "$ROUND28/derived/INVENTORY.json" \
  --reference "$ROUND28/baseline-work" --reference "$ROUND28/derived-work" \
  --out "$ROUND29/external-work"
python -m benchmarks.work.external.audit \
  --build "$ROUND29/libdai-ir" --directory "$ROUND29/external-work" \
  --reference "$ROUND28/baseline-work" --reference "$ROUND28/derived-work" \
  --out "$ROUND29/AUDIT.json"
python -m benchmarks.work.external.plots \
  --pgm "$ROUND28/baseline-work" --derived "$ROUND28/derived-work" \
  --external "$ROUND29/external-work" --out "$ROUND29/plots"
```

The archived inputs retain original source hashes. When restoring to another
directory, relocate path fields with the Round28 relocation helper and preserve
the original archives; hashes of source model/evidence bytes must not change.
The frozen archive records exact original paths, commands, compiler identity,
IR, binaries, counter catalog, queries, observations, and source commits.
Source paths and compiler versions are part of the instruction-count context;
cross-host wall-time equality is neither expected nor an acceptance gate.

For an **offline audit of the archived observations**, do not rewrite its JSON
files. Extract the evidence and pass `--relocate OLD_ROOT=EXTRACTED_ROOT` to the
auditor; the frozen original root is recorded in the archive's reproduction
note. This changes only filesystem resolution. Original inventory, query,
answer, binary and receipt bytes retain their hashes. Use the restored
`flow29/external-work`, `flow29/libdai-ir-v1`, `flow28/baseline-work` and
`flow28/derived-work` paths for the auditor's directory arguments.

## Reading the plots

Complete libDAI output is classified against certified PGM intervals for exactly
the same original coordinates. `WITHIN`, `OUTSIDE`, and `UNRESOLVED` describe
numerical error on this panel. They confer no certificate on libDAI. The exact
arm is exact elimination in binary64; BP remains an uncertified approximation.

The query adapter extracts only requested coordinates. It does not make either
libDAI inference algorithm query-adaptive. It keeps the earlier driver's logZ
diagnostic and charges it separately. Rational-token inputs in the controlled
panel are rounded to nearest binary64 inside the counted parse phase; the
comparison includes the resulting input-rounding error.

The PGM automatic curves are the already-frozen observed Round28 curves. That
observer changed 49/279 production route choices. The fixed signed curves are
the stable primary reference; automatic curves must not be presented as
unperturbed production decisions. This round pairs every external observation
with a plain build to test its own observation effect explicitly.

Next work: improve these frozen curves through general, bounded computation
choices. This baseline adds no new adaptive inference method and proves no
cross-method regret or broad smoothsort theorem.
