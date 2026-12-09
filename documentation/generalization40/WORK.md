# FM40 work accounting

The owner reads raw UAI scopes, evidence, submitted coordinates, the public planning record and each returned attempt. [work.py](../../research/generalization40/work.py) imports no engine code. It uses scopes alone to reconstruct schedules. The separate truth calculation uses factor values. An attempt carries the dispatched instruction, the route the worker reports, fingerprints, worker timing and any launch admission. Typed refusals and other methods retain available statistics without charging an entire hypothetical schedule as executed. The public JSON preserves the full decision and any fallback attempts.

## Identity contraction

The entry point in [the structural backend](../../src/pgm/backends/structural.py) passes the original query to [native_exact.py](../../src/pgm/algorithms/structural/native_exact.py). It readmits the submitted order and can refuse before calling the executor. The checker compares the identity instruction, readmitted forecast and certified order, along with the source and binary digests and physical and semantic schedule digests. A physical order's induced width is the largest separator size. Its maximum binary bag volume is 2 raised to one plus that width. Only a consumed order receives executed width and volume fields. The separate planned fields describe the native alternative even when streaming ran. Neither quantity establishes optimal treewidth.

The scope replay assigns each nonconstant factor to its earliest free vertex. The union of a bucket's inputs without that vertex is its separator. Its consumer is the earliest vertex in this separator. Demand proceeds from the requested free variables to all their consumers. Every global bucket still runs. Each observed vertex in a CUT grid creates a unit root outside the free graph, and all fixed factors cancel after sign checks.

For positive dense sources the instrumented loops in [cex_kernel.cpp](../../src/pgm/algorithms/structural/cex_kernel.cpp) charge each of a bucket's B forward rows one addition and k − 1 multiplications for k inputs. Two scans of all roots add two global multiplications per root. Each demanded root has one exclusion multiplication. For a demanded bucket, let h count its demanded message children and q indicate that this variable's numerator is requested. Each reverse row charges h + q additions and 2(k − 1) + 2h + q multiplications. The checker compares the resulting forward, reverse, numerator and context-only rows, both arithmetic totals, maximum volume, original entries read, cancellation count and logical clearance with the returned records. The [executor](../../src/pgm/algorithms/structural/cex_executor.py) maps the native counter array into names. The [selector](../../src/pgm/planning/pairwise.py) quotes forward and reverse rows separately.

## Streaming

[core.py](../../src/pgm/algorithms/structural/core.py) splits the reduced graph and retains all mass checks. The owner maps each local certificate back to free original labels and checks the partition, edges, demand, source reads and positive component normalizers. For ordered side sizes a and b, write L = 2^a, u = ceil(log₂(max(1,a))) and v = ceil(log₂(a+1)). The legacy tree construction and update count is

    T = (2^u − 1) + 2b(2^v − 1) + (L − 1)(u + 2bv).

Using [stream_kernel.cpp](../../src/pgm/algorithms/structural/stream_kernel.cpp), global work is T + L(2b + 1) minus the measured omitted tree multiplications. This includes L(b + 1) additions. Recovery for r conditioned and t independent targets costs rL/2 + tL additions and L(2t + s) multiplications. The full path uses s = b. A projected path uses b − 1 minus the earliest independent target index, or zero if none is requested. Total adds, multiplies, configurations, updates plus omissions and any dedicated projected recovery counters are independently reconciled per component. [stream_float.py](../../src/pgm/algorithms/structural/stream_float.py) maps the ABI and reports the omissions. Quoted stream arithmetic includes the omitted products. Startup, leaf recognition, conversion, buffers, verification and output are outside this count and inside elapsed time.

## Other attempts

Promedas records retain their own arithmetic by type, MPFR precision, method sequence and endpoint counts. The owner compares the consumed portfolio fingerprint with its planning record. These endpoint units remain separate from binary64 operations, rows and configurations. The maximum binary64 error label is a rounding bound index. Kernel and worker times are nested in the API clock.
