# Fixed-prefix PAC update diagnostic

Freeze this protocol and its harness before execution. Both optional kernels use
one explicit clean source commit. Production dispatch and the default masked
kernel remain unchanged. This is a synthetic mechanism diagnostic, not inference
coverage, a new test set, or a claim of timing dominance.

The matrix has 84 fresh-process cells: B=1024, K=16/64/256, live fractions 1/4
and 3/4, prefix and interleaved layouts, masked/vectorized kernels, three repeats
(72 cells), plus K=64 all-live/all-retired, both kernels, three repeats (12).
Interleaving retains every fourth coordinate for 1/4 live and all except every
fourth for 3/4 live. Kernel order alternates by case and repeat. The frozen
SHA256-derived seed is shared by each pair; no outcome changes the schedule.

Each cell generates the same 33 full-width float64 batches using the declared
PCG64 law. One completed batch warms the certificate, then the fixed complement
of the live layout is retired. The next 32 completed update calls are measured.
The full B×K C-contiguous response layout, weight sequence, global denominator
updates, alpha, targeted schedule and numerical allowances are unchanged.

A separate implementation of the pre-retirement recurrence initializes its own
state and does not call Certificate helpers. It produces expected live moment
bits and global t/SB/SXX bits at every completed prefix. Each candidate prefix
must match. Every stopped moment must retain its warm-prefix bits and stopping
prefix. Every prefix is recorded; all first failures, partial logs, nonzero exits,
timeouts and memory kills remain in the result inventory and cost accounting.
This checks implementation identity, not independent mathematical coverage.

Report logical committed/frozen coordinate histories separately from actual
elementwise array-entry work. Seven B×K elementwise operations are counted:
masked partial retirement evaluates only live entries, vectorized partial
retirement evaluates all entries, and all-retired evaluates none. Both retain
six full-width reductions whenever any coordinate remains live. Counters exclude
allocation/zeroing, K-vector work, reductions from the elementwise count, and CPU
instruction costs. They cannot substitute for elapsed-time observations.

Each serial child has a 5-second outer timeout and 3 GiB memory limit. The
prospective phase ceiling is 600 seconds, charging supplied closed same-phase
prior ledgers (receipt scopes beginning `pac_update14`) plus actual child receipt wall. Admission requires remaining
allowance for the next 5-second child and 2-second cleanup reserve. The full
84-cell reservation is 588 seconds before prior charges. Setup, source checking
and analysis are metadata-only; no native build is required. Update wall is the
sum of 32 call intervals; generation, reference calculations, hashing and prefix
logging are excluded from it but included in full child receipt cost. Report all
three repeats and both costs; ratios require a successful, bit-identical pair.

`freeze`, `run`, `verify` and `analyze` operate under the existing exclusive run
lock. Continuation requires an explicit flag and a fully recorded serial prefix;
an attempted cell is never silently retried or replaced. Source and runtime
artifacts, input law, job matrix, commands, environment, raw files, receipts and
resource contracts are bound. Replay checks Git blobs and copied raw evidence,
not original checkout paths. Missing state is unknown, not zero.
