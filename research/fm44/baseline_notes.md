# Accepted comparisons for FM44

The comparator imports `src/pgm` directly. Its accepted source tree is `3fcca0a90d151b2f0d6d058199a40aa63c817007` at `6ced88069a6711e85c669f3410617273fdeb8629`. No FM43 code enters these arms.

## Reproduction

Run from the repository with Python 3.12 and the dependencies in `pyproject.toml`. The experimental host used gmpy2 2.3.2, psutil 7.2.2, NumPy 2.3.5, SciPy 1.17.0 and Debian Clang 19.1.7. Install Clang and use its real executable paths, including both CC and CXX. Prebuild once.

```sh
export PYTHONPATH="$PWD/src" CC="$(command -v clang-19)" CXX="$(command -v clang++-19)"
export PGM_NATIVE_CACHE=/tmp/fm44-native OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m pgm.build
python research/fm44/baseline.py MODEL.uai --arm auto --budget 19.5 --delta 1/1000000 --seed 4001
python research/fm44/baseline.py MODEL.uai --arm response --budget 19.5 --delta 1/1000000 --seed 4001
python research/fm44/baseline.py BIPARTITE.uai --arm support --budget 19.5 --delta 0 --variables 0
```

Run each command in a fresh process using the trial's external owner for the wall and aggregate memory limits. The optional `--output` writes the JSON to a file. Without it stdout is the JSON record. The request includes every state of each named variable. The default `all` covers every nonobserved variable. The original model and adjacent evidence bytes each have a SHA-256. An absent evidence file has canonical bytes `0`, as in the accepted UAI reader.

## Interpretation

* **auto** invokes public `pgm.infer` with ordinary scheduling, publication checks and time/risk splits.
* **support** and **stream** copy the FM41 rank-only test design. Both physical prices and the winning remaining-time check still run when applicable. A diagnostic refuses UNAVAILABLE when the requested first instruction is missing. If the first instruction later fails, the standard fallback order remains. Inspect `diagnostics.attempts` and `publication_sources` before attributing a completion to a particular route. The support guard requires identity contraction without a support scout.
* **response** calls the accepted `pgm.backends.response.run` directly with automatic query handling, the default adaptive plan, strict native heat-bath kernel, checked DGP10 response and all of the PAC allowance. It pays exact parsing, query reconstruction, spectral admission, sampling, certification and normalized publication. The standard `normalize_result` checks the full original inventory before projecting to the request. It skips the public multi-backend controller and supervisor. This gives the dedicated comparator more time and risk than a scheduled attempt. Historical DGP10 used its own rate file and earlier planner. The new comparisons are reruns of the accepted implementation.

`api_s` covers the API or dedicated call with diagnostic extraction. The external wall must include Python startup, query assembly and hashes, API work, additional reporting checks, serialization and process exit. `peak_rss_kib` is a maximum individual high-water mark across self and reaped children on Linux. The outer owner must account separately for simultaneous tree memory. Native builds are setup outside the trials.

Published answers have exact rational strings. `worst_radius` uses the maximum distance from each published point to either endpoint. Only for unpublished response boxes, it uses half the checked interval width as a diagnostic. It is null without full box coverage. A checked box outside tolerance never counts as an answer. `complete` requires the entire original requested inventory, positive mass, accepted completion, inner time and individual high-water checks. Apply outer resource checks separately.

## Development checks

The DGP development generator's 8-variable weak binary clique gave four focused response bounds containing the corresponding exact block points. A second call at epsilon 1/100000 had 16 checked enclosures and zero published answers. The 12-variable weak four-state ER model refused response on spectral width above two. On a 30-variable binary clique with evidence at variable 2, the automatic and direct arms both returned the four requested coordinates for variables 1 and 3. A small complete bipartite example gave overlapping stream and contraction bounds on both states of variable 0. These are functional smoke tests only.
