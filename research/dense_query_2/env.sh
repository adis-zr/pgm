# Source in the external parent of the three checkouts
export PATH="$PWD/toolchain/usr/lib/llvm-19/bin:$PATH"
export LD_LIBRARY_PATH="$PWD/toolchain/usr/lib/x86_64-linux-gnu"
export LIBRARY_PATH="$LD_LIBRARY_PATH" CPATH="$PWD/toolchain/usr/include"
export CC=clang CXX=clang++ PGM_NATIVE_CACHE="$PWD/evidence/cache"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
unset PYTHONPATH PYTHONHOME
