# External comparator

The executable is the project's libDAI 0.3.2 MAR driver. Its SHA-256 matches the pinned build record `benchmarks/external/provenance/LIBDAI_BUILD.json` and both archived performance round 3 copies. The build used g++ 14.2.0, Boost 1.83.0 and GMP on Linux x86-64. The current run reuses these bytes and ran the existing exact-rational qualification again, with all 11 checks passing.

## Restore and verify

Run from a checkout containing accepted main. Use a fresh output path for extraction and qualification.

```bash
export PGM_LIBDAI="$PWD/../external/libdai_mar"
python research/fm44/external.py --restore
python benchmarks/external/comparators/libdai/qualify.py ../external/qualification
python research/fm44/external_check.py
python research/fm44/external.py benchmarks/external/provenance/qualification/asymmetric_evidence.uai --query 0,2 --arm BP_FAST --seconds 4 --mib 3072
```

The restore operation reads only `artifacts/<digest>_libdai_mar` from `documentation/performance/round3/archive/PRIMARY_RUN.zip` and checks the digest before creating an executable. The archive SHA-256 is `cfd8aaa5cd5ba669b5a964e7a66cca720ff4ede5291abfc6752fafb79137349b`. The executable SHA-256 is `beb2850290bdbdf353e08e8e8e9695fc8b39f5c3baa693032303e88ac9474a8a`. The driver at `benchmarks/external/comparators/libdai/libdai_mar.cpp` has SHA-256 `6fcfb6f0ea7bcce4e77a6f5ac07c3890ab2e365b02bfbae9a9c1b4fb8561dcb3`.

To rebuild on a different host, fetch the two release archives from the URLs in `LIBDAI_BUILD.json` into a directory named `releases`. Check both SHA-256 values before running the build and qualification script. The rebuilt executable may have a different identity. Keep it separate from the measured one.

```bash
(cd releases && sha256sum -c - <<'HASH'
47688d7ab5129b8c0746ee39c2a2c1cc67cdf4c448609dd316c64657b1ab9de3  libDAI-0.3.2.tar.gz
6478edfe2f3305127cffe8caf73ea0176c53769f4bf1585be237eb30798c3b8e  boost_1_83_0.tar.bz2
HASH
) && bash benchmarks/external/comparators/libdai/build.sh releases ../new-libdai "$(command -v python)"
export PGM_LIBDAI="$PWD/../new-libdai/libdai_mar"
python research/fm44/external_check.py
```

## Interpretation

* The wrapper accepts strictly positive UAI tables representable by finite positive binary64 values. In this domain every valid evidence assignment has positive mass. Evidence defaults to the appended `.evid` file if present, else empty. The wrapper verifies scopes, sizes, evidence and query inventory. Decimal and integer tokens go to the original reader. For project rational `a/b` tokens the wrapper emits round-trip decimal text for the nearest binary64 value and records any inexact conversions in `rounded_fractions`. The DGP dyadics are exactly representable. Binary64 operations and the driver's ten significant output digits still limit accuracy.
* Every invocation starts a fresh solver. `BP` uses the project's residual schedule SEQMAX. `BP_FAST` uses synchronous PARALL to avoid expensive residual prioritization on dense graphs. Both run sum-product with damping 0, convergence tolerance 1e-9, at most 10,000 iterations and the remaining wall time. PARALL refers to the update order in this single-process implementation. `JTREE` uses HUGIN sum-product and a memory limit. It is an exact inference algorithm evaluated numerically.
* The driver slices factors on evidence, computes all marginals, and emits observed states as point masses. The wrapper checks the MAR inventory, simplex sums and evidence, then extracts the requested unobserved variables. `ALL` includes every state of each unobserved variable. Focused requests pay for full MAR. The driver's partition diagnostic omits positive scalar factors and is discarded.
* `POINT` means the requested probabilities were returned and BP, when used, reported convergence. All arms carry `certified=false`. BP convergence provides no marginal error tolerance. JTREE carries no finite-precision certificate. Nonconvergence, timeout, memory refusal, other solver failure and adapter error do not supply points. In the development check on a six-variable four-state clique at scale 2, both BP schedules converged with max error 0.004624 for variable 1. JTREE error was 4.84e-11 against exact rational enumeration. The adapter check also covers four asymmetric or boundary controls under all three arms and three refusal paths.
* Use the parent's cold wall clock for comparisons. `wall_s` runs from after Python import and CLI parsing through conversion, solve, validation and scratch cleanup. `libdai_wall_s` measures only the native child including launch and return. Any subprocess timeout kills and waits for that child. The parent should bound the entire process group including wrapper startup and serialization. The inherited Linux address-space limit applies per process. Adapter and child RSS peaks in KiB are separate Linux high-water marks, which may include memory inherited at fork. Their sum can overstate simultaneous use. Setup, extraction and qualification happen outside requests.
