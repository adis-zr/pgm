# DENSE-QUERY-3 offline review

Use a fresh directory on x86-64 Linux. Bring the incremental bundle, evidence archive, offline wheels and manifest from the delivery, and a full local Git repository containing the prerequisite. The auditor requires CPython 3.12 with venv, Git, Bash, tar, xz and coreutils. Keep assertions enabled. The supplied offline wheels pin NumPy 2.3.5, SciPy 1.17.0, gmpy2 2.3.2, psutil 7.2.2 and threadpoolctl 3.6.0. The included pgm wheel and prepared native binaries are hashed only. The replay process must have no pgm installation. Acquisition used CPython 3.12.16 and Debian x86-64. Random tapes and timings are never regenerated.

```bash
set -euo pipefail
: "${BASE_REPO:?Set BASE_REPO to a full local pgm checkout containing the pin}"
prefix=PGM_DENSE_QUERY_3
python3.12 - <<'PY'
from pathlib import Path
import hashlib,json
m=json.load(open('PGM_DENSE_QUERY_3_MANIFEST.json'))
for suffix in ('.bundle','_EVIDENCE.tar.xz','_OFFLINE_WHEELS.zip'):
    p=Path('PGM_DENSE_QUERY_3'+suffix)
    info=m['artifacts'][p.name]
    with p.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==info['sha256']
    assert p.stat().st_size==info['bytes']
PY
pin=811999dc39df762b0e9cf250ddd82fc2f83c72de
ref=refs/heads/research/dense-query-3
bundle="$PWD/$prefix.bundle"
git clone --no-local --no-tags --no-checkout "$BASE_REPO" review
git -C review bundle verify "$bundle"
git -C review bundle list-heads "$bundle"
git -C review fetch --no-tags "$bundle" "$ref"
git -C review checkout --detach FETCH_HEAD
git -C review fsck --full
git -C review diff --exit-code "$pin" HEAD -- src tests
git -C review diff --name-status "$pin" HEAD
python3.12 - <<'PY'
import json,subprocess
m=json.load(open('PGM_DENSE_QUERY_3_MANIFEST.json'))
def git(*args):
    return subprocess.check_output(['git','-C','review',*args],text=True).strip()
prev=m['prerequisite']
for item in m['history']:
    c=item['commit']
    assert git('show','-s','--format=%P',c)==prev
    assert git('rev-parse',c+'^{tree}')==item['tree']
    prev=c
assert git('rev-parse','HEAD')==prev==m['final_commit']
assert git('bundle','list-heads','../PGM_DENSE_QUERY_3.bundle')==prev+' refs/heads/research/dense-query-3'
PY
tar -xJf "${prefix}_EVIDENCE.tar.xz"
(cd evidence && sha256sum -c --quiet SHA256SUMS)
python3.12 -m zipfile -e "${prefix}_OFFLINE_WHEELS.zip" .
sha256sum -c evidence/setup/wheels.sha256
python3.12 -m venv verify
py="$PWD/verify/bin/python"
"$py" -I -B -m pip install --no-index deps3/*.whl
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
s=review/research/dense_query_3
"$py" -I -B "$s/replay.py" evidence >review.jsonl
tail -2 review.jsonl
```

The replay validates the frozen code and trees, wheel and native cache, reversible observational diff, schedule, salt binding, regenerated input bytes, tiny truth and negative fixtures, launch and supervision chain. A fresh isolated offline process audits each receipt under a 180 s and 3 GiB budget. It compares the full audit and price objects, then rebuilds score and cost tables in a temporary directory and compares their hashes. Re-audit placement uses an available CPU. Original placement checks remain fixed. A complete campaign yields 40 matched audits including all 16 controls, the intentional interruption and the budget refusal. A repair pass, if any, supersedes the initial validation for those comparisons. The earlier attempt stays in the freeze inventory. The optional flag `--hash-only` skips fresh per-slot audits and rescoring. It cannot establish full replay.

The separate CSV directories are `evidence/tables` for comparisons and hindsight and `evidence/prices` for costing. Regenerate either from the already verified evidence using the following commands.

```bash
"$py" -I -B "$s/score.py" evidence rescored
"$py" -I -B "$s/cost.py" evidence repriced
diff -qr evidence/tables rescored
diff -qr evidence/prices repriced
```

Do not invoke the acquisition coordinator for replay. No slots reopen. The proof assumes faithful software and OS entropy. Neither trajectory identity beyond the recorded evidence nor exact dense truth is claimed.
