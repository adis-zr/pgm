#!/bin/bash
# Usage: bash benchmarks/certified_fields/qualify_mac.sh evidence.tar.xz /absolute/new-output
# Full git history, Apple CLT, Homebrew gmp/mpfr and native CPython 3.12 required.
set -euo pipefail
[[ $# = 2 && $(uname -s) = Darwin && $(uname -m) = arm64 ]] || {
  echo 'Expected native Darwin arm64, evidence archive and a new output directory' >&2
  exit 2
}
B="$(cd "$(dirname "$0")" && pwd -P)"
REPO="$(cd "$B/../.." && pwd -P)"
BASE=65fb22985d6adbca9393b437beb84330742b20db
PY="${PYTHON:-python3.12}"
"$PY" -c 'import platform,sys; assert platform.machine()=="arm64" and sys.version_info[:2]==(3,12)'
[[ -z "$(git -C "$REPO" status --porcelain)" ]] || { echo "Dirty candidate" >&2; exit 1; }
mkdir "$2"
OUT="$(cd "$2" && pwd -P)"
case "$OUT/" in "$REPO/"*) echo "Output must be outside checkout" >&2; exit 1;; esac
export CC=clang CXX=clang++ PGM_NATIVE_CACHE="$OUT/native"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
unset PYTHONPATH PYTHONHOME
export CPATH="$(brew --prefix gmp)/include:$(brew --prefix mpfr)/include"
export LIBRARY_PATH="$(brew --prefix gmp)/lib:$(brew --prefix mpfr)/lib"
mkdir "$OUT/input"
"$PY" - "$1" "$OUT/input" "$(git -C "$REPO" rev-parse HEAD)" <<'PY'
import json,sys,tarfile
from pathlib import Path
dest = Path(sys.argv[2])
with tarfile.open(sys.argv[1]) as tar:
    for member in tar:
        if member.name.startswith(('evidence/suite/support/', 'evidence/preservation_inputs/')) or member.name in (
            'evidence/suite/checks.py','evidence/suite/inputs.json','evidence/suite/OPTIONAL_EXCLUSIONS.json','evidence/final-identity.json'):
            tar.extract(member, dest, filter='data')
assert json.loads((dest/'evidence/final-identity.json').read_bytes())['candidate']['commit'] == sys.argv[3]
PY
cd "$OUT"
ln -s "$OUT/input/evidence/preservation_inputs" preservation_inputs
sw_vers > platform.log
sysctl -n machdep.cpu.brand_string hw.memsize >> platform.log
clang++ --version >> platform.log
"$PY" -m venv tools
tools/bin/python -m pip install 'setuptools>=68' wheel pytest==9.2.0 mpmath
for arm in base cand; do
  ref="$BASE"
  if [[ "$arm" = cand ]]; then ref=HEAD; fi
  mkdir -p "tree-$arm" "build/$arm"
  git -C "$REPO" archive "$ref" src pyproject.toml | tar -xf - -C "tree-$arm"
  tools/bin/python -m pip wheel --no-build-isolation --no-deps --wheel-dir "build/$arm" "./tree-$arm" > "build/$arm/wheel.log"
done
tools/bin/python -m pip download --only-binary=:all: -d wheels 'numpy>=2.3,<3' 'scipy>=1.17,<2' 'psutil>=7,<8' 'gmpy2>=2.3,<3'
for arm in base cand; do
  "$PY" -m venv "$arm"
  "$arm/bin/python" -m pip install --no-index --find-links wheels "build/$arm/"*.whl > "build/$arm/install.log"
  "$arm/bin/python" -m pip check
  "$arm/bin/python" -m pip freeze > "build/$arm/deps"
  "$arm/bin/python" -I -B -m pgm.build > "build/$arm/native.json"
done
tools/bin/python -m pip install --no-index --find-links wheels 'numpy>=2.3,<3' 'scipy>=1.17,<2' 'psutil>=7,<8' 'gmpy2>=2.3,<3'
export PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1
PIP_FIND_LINKS="$(tools/bin/python -c 'from pathlib import Path; print(Path("wheels").resolve().as_uri())')"
export PIP_FIND_LINKS
P="$OUT/cand/bin/python"
"$P" -I -B "$B/prepare_loaders.py" > build/loader-setup.json
"$P" -I -B "$B/identity.py" "$OUT"
"$P" -I -B "$B/preservation.py" freeze --inputs preservation_inputs --out preservation --base base/bin/python --candidate cand/bin/python
"$P" -I -B "$B/dense.py" freeze --repo "$REPO" --base base/bin/python --candidate cand/bin/python --identity identity.json --out dense
# Every lane runs once. A negative result in one lane cannot cancel the others.
rc=0
"$P" -I -B "$B/dense.py" run --out dense > dense.log 2>&1 || rc=1
"$P" -I -B "$B/dense.py" report --out dense --require-pass || rc=1
"$P" -I -B "$B/dense.py" replay --out dense > replay.log 2>&1 || rc=1
"$P" -B "$B/cli_check.py" "$OUT" > cli.log 2>&1 || rc=1
"$P" -I -B "$B/preservation.py" run --out preservation > preservation.log 2>&1 || rc=1
"$P" -I -B "$B/preservation.py" score --out preservation || rc=1
"$P" -c 'import json; assert json.load(open("preservation/SUMMARY.json"))["preservation_pass"]' || rc=1
tools/bin/python "$OUT/input/evidence/suite/checks.py" run --repo "$REPO" --wheel "$OUT/build/cand/"*.whl --out "$OUT/suite" --scratch "$OUT/check-work" > suite.log 2>&1 || rc=1
printf 'qualification_exit=%d\n' "$rc" | tee STATUS
exit "$rc"
