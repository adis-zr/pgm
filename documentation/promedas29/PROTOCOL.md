# Round 29 — external work baseline, frozen before measurement

Parent: 1cd14ff55e54b3137711bd7a76b85f8cf2858d39. Preserve all Round28 curves.
Use the same 279 original nested questions and 88 controlled tasks, fixed inputs/evidence and requested accuracy/confidence. JTREE and BP remain separate fixed libDAI arms; no model-name selection or numerical method changes.
Count executed compiler-IR instructions and scalar arithmetic in libDAI source and its driver, with opaque external calls and bulk memory volume kept separate. Instruction counts from different abstract machines must not be divided as equivalent work. Common native arithmetic comparisons and each engine's normalized growth are permitted with precision and coverage stated.
PGM signed exact arithmetic and numerical width remain separately labelled; a rational operation is not priced as a binary64 operation. No fitted conversion to one invented cost score.
Use one fixed compiler, counter definition and binary identity. Independent count controls precede runs. Counter/plain numerical outputs and iteration schedules are compared. Keep all failed/refused/censored outcomes and spent work. A process without a terminal receipt cannot provide a total-work success.
Use a 60-second diagnostic allowance and 62-second outer cap with 3 GiB. Retain the existing 8-second unmetered production comparison; do not present counted time as solver performance.
Publish only requested rows and charge actual extraction/publication. libDAI's inference may still compute all messages; do not infer query adaptivity it lacks.
Classify numerical success independently against existing certified PGM intervals: provably within tolerance, provably outside, or unresolved. BP convergence alone is not an accuracy certificate. libDAI does not acquire PAC or deterministic certificates from an empirical comparison.
Close when counted external curves, complete schedules/receipts, independent meter controls and source/output parity are available, with the operation-unit limits explicit. Runtime inference source remains unchanged in this round.

## Measurement definition frozen before panel execution

Compile libDAI 0.3.2 and the query adapter with Clang 21.1.5, -O2,
-ffp-contract=off, -fno-vectorize, -fno-slp-vectorize; emit LLVM IR.
Compile both original and instrumented optimized IR with the same -O0 backend.
Only BP and JTREE are enabled. These are measurement builds, not a claim about
the speed of the previously qualified -O3 production comparator.
Record executed IR instruction types; scalar floating add/subtract/multiply/
divide/remainder/negation/comparison; named opaque calls; math-call boundaries;
and bulk-memory byte extents. Shared libc/libstdc++/GMP internals are opaque,
just as CPython and native-library internals are outside the Python VM ledger.
No whole-machine operation-count claim is made for either engine.

The original models retain their decimal tokens. Derived models have rational
tokens: the adapter parses each rational exactly with GMP and rounds to nearest
binary64 (ties to even), charging the conversion boundaries within parse work.
Comparison remains against PGM's certified intervals for the original rational
model, so input rounding is included in observed numerical error. Query output
has 17 significant digits and original coordinates. Every requested coordinate
must appear exactly once. The fixed random seed is libDAI's default 42.

Plain and counted builds run every task separately with alternating order.
Both keep the fixed BP convergence tolerance 1e-9 and limit 10000 iterations;
the diagnostic BP allowance is 60 s and the whole-process outer cap 62 s.
Contract demand changes do not retune libDAI. Its contract curves are fixed-arm
baselines, not claims that either comparator implements PGM's confidence API.
For exact-mode questions the numerical comparison target is zero error.

Arithmetic-call plots may show rational operations and binary64 operations
together only with explicit precision labels; their ratio is not a runtime or
bit-complexity speedup. PGM native contraction add/multiply counts are a
separately labelled component. Total Python VM and C++ IR counts have separate
axes; dimensionless singleton-normalized growth may share one axis.

Compiler identity clarification: the actual frozen BUILD.json records Clang 21.1.5,
compiler SHA256 24779bf87d4a665b6d77d29e0a59fbdce7e60b929a06c890df109244883dc24c.
The preliminary prose named Clang23 incorrectly; no compiler or binary changed.
Static IR inspection also finds four binary32 arithmetic sites in standard-library
hash-table bookkeeping. Inference uses binary64. The pooled floating-operation
column includes both; its plots are labelled floating operations, not exclusively
binary64 operations. No operation count or algorithm was changed by this clarification.
