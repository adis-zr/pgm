set -euo pipefail
source pgm/research/dense_query_1/env.sh
d=evidence/setup
{ date -u; uname -a; cat /etc/os-release /proc/cpuinfo /proc/meminfo; taskset -pc $$; clang++ --version
 sha256sum toolchain/*deb deps/*whl "$(which clang++)" "$(which python)" /usr/lib/x86_64-linux-gnu/lib{mpfr.so.6,gmp.so.10,LLVM.so.19.1}
 python -VV; python -m pip show setuptools wheel; } >"$d/platform.log"
python -m pip wheel --no-index --no-build-isolation --no-deps -w "$d" ./prep/build
for arm in run audit;do
 python -m venv "env-$arm"
 py="$PWD/env-$arm/bin/python"
 if [ "$arm" = run ];then set -- "$d"/*.whl; else set --; fi
 time "$py" -I -B -m pip install --no-index deps/*.whl "$@"
 "$py" -I -B -m pip check
 "$py" -I -B -m pip freeze >"$d/deps-$arm"
 taskset -c 8 "$py" -I -B -c 'import numpy,scipy.linalg,gmpy2,threadpoolctl,json;print(gmpy2.version(),gmpy2.mp_version(),gmpy2.mpfr_version());numpy.show_config();print(json.dumps(threadpoolctl.threadpool_info(),indent=2));assert all(x["num_threads"]==1 for x in threadpoolctl.threadpool_info())' >"$d/math-$arm.log"
done
time env-run/bin/python -I -B -m pgm.build >"$d/build.json"
python -I -B -c 'import json,sys; print(json.dumps(json.load(sys.stdin)["joint_fields"],indent=2))' <"$d/build.json" >"$d/native.json"
env-run/bin/python -I -B pgm/benchmarks/certified_fields/prepare_loaders.py >"$d/loaders.json"
chmod -R a-w evidence/cache
date -u
