# What this round removes, and what it does not prove

Let V validate a backend result against the original inventory, including every
returned unrequested row, the interval simplex, tolerance and global positive
mass. Let Q be its already-checked projection to the requested coordinates.
The worker's first checkpoint formerly computed V once to obtain Q and again
on Q before writing it. If the incumbent published-row map is empty, the
checkpoint contains exactly Q. There is no second batch with which it can
conflict. Transporting that checked value preserves the same rows, guarantee
labels, positive-mass obligation and query projection without the second V.

This claim applies whenever the incumbent row map is empty, including after a
mass-only checkpoint. A later checkpoint with existing rows still checks every
new backend row, detects conflicting overlaps, preserves the first published
row, and validates the assembled box. Separately valid batches need not be
jointly feasible, so the union validation remains mandatory. The parent still
performs its independent source, contract, geometry, timing and ownership checks.
Post-write acknowledgement and the alternating checkpoint slots are unchanged.

The proven work saving is one full-inventory normalization per first nonempty
checkpoint, not a factor-of-two bound for an inference request. The empirical
time saving must include encoding, writes, planning, startup and cleanup in the
ordinary end-to-end campaign. No tighter wall-time bound follows on an arbitrary
shared host. No statistical confidence allocation or certificate is changed.

Adapter dispatch now resolves only the selected registry entry. Imports of
unselected adapters are absent from worker startup; choosing a backend still
uses the same common plan. This is a work-count and dependency statement. The
import experiment must be reported even if it finds no elapsed-time improvement.

Optional observations do not participate in either proof. They use separate
performance-clock/resource readings and diagnostic sidecars. They neither
authorize publication nor extend a deadline. Their cost is included whenever
enabled; ordinary scored performance runs disable them. Process exit is bounded
by observation, not claimed to occur at an atexit callback or a pre-write stamp.
The injected-delay controls distinguish stages but cannot identify a cause for
an old event whose necessary observations were never recorded.
