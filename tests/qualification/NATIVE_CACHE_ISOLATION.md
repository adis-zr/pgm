# Qualification native-cache isolation

The qualification script preserves the caller's candidate `PGM_NATIVE_CACHE`.
When it generates a reference from `PGM_BASELINE_ROOT`, it now creates a fresh
baseline-only cache inside the fresh qualification scratch directory. Both the
explicit `02a_baseline_native_setup` and `02b_baseline_generate` receive that
cache through their own environment; no baseline cache setting is exported to
subsequent candidate steps. `BASELINE_NATIVE_CACHE.txt` records the location.

Setup uses the baseline's `pgm.runtime.build --h4` before parity workers start.
Thus cache isolation does not move cold compilation into the existing timed
worker budgets. Both baseline setup and generation are required in the final
qualification verdict. Failed setup skips baseline generation and leaves the
qualification unsuccessful. With `PARITY_REFERENCE`, neither extra step runs.
Models, numerical settings, worker budgets, comparator and candidate execution
order are unchanged. Setup remains part of the enclosing qualification's wall
time/accounting; this change grants no extra timeout.

## Why the old script could corrupt a later cache freeze

The old `02b` command changed `PYTHONPATH` and working directory but inherited
the candidate's `PGM_NATIVE_CACHE`. Native cache placement uses the owning
implementation directory's basename, not a checkout identity
(`src/pgm/runtime/resources.py`). Both structural checkouts consequently shared
mutable targets such as `structural/libstream_kernel.so` and its build record.
A baseline source-aware build could replace them with its own correctly built
binary. Changing `PYTHONPATH` alone did not isolate those writes.

The b0 qualification command log orders the operations as follows:

1. Candidate native setup, candidate pytest and candidate parity generation.
2. Baseline parity generation in the inherited cache.
3. Parity comparison, DGP checks, inherited controls and specialist controls.
4. Wheel build and clean-wheel relocation.

There is no guaranteed candidate native setup after step 2. Clean-wheel
relocation explicitly removes inherited `PGM_NATIVE_CACHE` and builds in its
own cache, so its success cannot restore or authenticate the original one.

## Scope of prior evidence

The baseline write occurs **after** candidate pytest and candidate parity have
completed. It cannot change those saved results retroactively. Their validity
still rests on their recorded source, commands and native-loading checks; this
ordering does not replace those checks with an assumption based on PASS.

Candidate stream execution calls a source/flags/binary-hash-aware `build`, then
loads a verified immutable digest-named binary. CEX likewise validates its
build and hash-addressed load. Thus a later candidate call normally rebuilds a
stale mutable target rather than silently treating the baseline binary as the
candidate. Such a rebuild can consume a timed call's budget or cause a refusal;
post-baseline results must retain their actual outcomes. An already loaded
immutable binary is not changed by replacement of the mutable build target.

What the old qualification **does not establish** is that the mutable cache
left afterward still contains all candidate binaries, or that reusing it in a
timed campaign incurs no rebuild. A final cache freeze expecting candidate
source hashes can correctly reject it, even when earlier qualification steps
passed. That failed freeze/probe must remain recorded, not relabeled as a
successful inference cell.

Candidate tests may themselves build reference kernels or otherwise use their
permitted scratch caches. This repair isolates baseline qualification; it does
not make the caller's candidate cache immutable. Qualification should use a
dedicated writable cache, separate from a frozen timed-campaign cache. Verify
source/binary bindings before a campaign rather than assuming a previously
used qualification directory is still authenticated.

This fix was reviewed statically. No numerical qualification result is claimed
for it until a separately supervised run is completed.
