set -eu
source pgm/research/dense_scaling_1/env.sh
mkdir -p raw/cache
{
 date -u; uname -a; cat /etc/os-release; cat /proc/cpuinfo; cat /proc/meminfo; taskset -pc $$; clang++ --version
 sha256sum toolchain/*deb deps/*whl "$(which clang++)" "$(which python)" /usr/lib/x86_64-linux-gnu/lib{mpfr.so.6,gmp.so.10,LLVM.so.19.1}
 python -VV; pip show setuptools wheel
} >raw/setup/platform.log
for arm in previous current audit; do
 d=raw/setup/$arm; mkdir -p "$d"
 py=$PWD/env-$arm/bin/python
 if [ "$arm" != audit ]; then set -- "$d"/*.whl; else set --; fi
 { time "$py" -I -B -m pip install --no-index deps/*.whl "$@"; "$py" -I -B -m pip check; } >"$d/install.log" 2>&1
 "$py" -I -B -m pip freeze >"$d/deps"
 taskset -c 8 "$py" -I -B -c 'import numpy,scipy.linalg,gmpy2,threadpoolctl,json;print(gmpy2.version(),gmpy2.mp_version(),gmpy2.mpfr_version());numpy.show_config();print(json.dumps(threadpoolctl.threadpool_info(),indent=2));assert all(x["num_threads"]==1 for x in threadpoolctl.threadpool_info())' >"$d/math.log"
 if [ "$arm" != audit ]; then
   { time "$py" -I -B -m pgm.build >"$d/build.json"; } 2>"$d/native.log"
   "$py" -I -B -c 'import json,sys; print(json.dumps(json.load(sys.stdin).get("joint_fields",{}),indent=2))' <"$d/build.json" >"$d/native.json"
 fi
done
env-current/bin/python -I -B pgm/benchmarks/certified_fields/prepare_loaders.py >raw/setup/loaders.json
