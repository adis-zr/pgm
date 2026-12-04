# Controller-only profile of the largest remaining non-arithmetic gap

Registered after the fixed arithmetic audit, before these requests run.
P25/all's scored controller attempt CPU is 187.03 ms against 34.19 ms in the
forced call; its arithmetic replay has matching nonzero operand hashes. The
common run_attempt loop repeatedly invokes psutil children(recursive=True).
Hypothesis: process-tree enumeration or another repeated controller operation
dominates this residual, rather than additional inference work.

Run exactly two alternating automatic/forced-block pairs of P25/all, original
request/seed/8-second allowance, with cProfile enabled in the controller only.
Match the module position in sys.orig_argv, not its nested argument contents.
Neither worker nor supervisor is profiled. Assert a nonempty profile containing
the controller run_attempt function and verify the actual result against the
frozen task contract. All four observations, even refusals, are retained.

Report operation counts and cumulative profile spans for process enumeration,
output parsing and parent validation. Profiler times are diagnostic only and
are not substituted into the scored benchmark. A hot function in these replays
does not prove it was hot in the unprofiled historical spike. No source change,
affinity tuning, method order or threshold change is authorized by the profile
alone; any repair still requires a discriminating control.
