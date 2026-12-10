#!/usr/bin/env bash
# Rebuild all 14 original references in a separate rerun directory.
# Run from the repository root after panel.py and campaign.py list.
set -euo pipefail
D=${1:?supply a panel root with inputs}
F=research/fm44
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p "$D/refs"
ulimit -v 2097152
for n in C6 Pair10 FT10 Hub FHub
do
    timeout 320 python "$F/truth.py" "$D/inputs/$n.uai" --output "$D/refs/$n.json"
done
dbn=$(python -c 'import json,sys;print(json.load(open(sys.argv[1]))["DBN_11"]["path"])' "$D/inputs/exposed.json")
PYTHONINTMAXSTRDIGITS=0 timeout 320 python "$F/truth.py" "$dbn" --max-rows 1048576 --output "$D/refs/DBN_11.json"
python "$F/large_truth.py" build "$D/gmp48"
cp "$D/gmp48/manifest.json" "$D/refs/fm41_build.json"
for n in B20 B22 B24 O24
do
    timeout 320 python "$F/large_truth.py" solve "$D/gmp48" "documentation/difficulty41/fixtures/$n-P3-K8.uai" --output "$D/refs/$n.json"
done
python "$F/large_truth.py" build "$D/gmp56" --extended
cp "$D/gmp56/manifest.json" "$D/refs/extended_build.json"
for n in FB24 FB26 FO26 FB28
do
    timeout 320 python "$F/large_truth.py" solve "$D/gmp56" "$D/inputs/$n.uai" --output "$D/refs/$n.json"
done
