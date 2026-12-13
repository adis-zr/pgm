# Replaying DENSE-QUERY-2 without inference

Use an empty working directory on x86-64 Linux with Bash, Git, GNU coreutils, tar with xz, and CPython 3.12 with venv. The supplied wheels target this platform. Acquisition used Debian 13, CPython 3.12.16, gmpy2 2.3.2, NumPy 2.3.5, SciPy 1.17.0 and psutil 7.2.2. Plotting used Matplotlib 3.10.8. See the wheel hashes, platform log, installation listings, native manifest, compiler flags and environment in `evidence/setup`. The reviewer needs an existing full local Git repository with the base commit and its ancestry. The incremental bundle contains two descendant commits. It has a single advertised research ref and a single prerequisite.

Copy the bundle, evidence archive, offline wheels and manifest here. Point BASE_REPO at that local repository. The following commands verify the outer hashes, import into an isolated clone and check the history. The clone may have other refs. All operations are local.

```bash
set -euo pipefail
: "${BASE_REPO:?Set BASE_REPO to a local repository containing the prerequisite}"
python3.12 - <<'PY'
import hashlib, json, pathlib
m=json.load(open('PGM_DENSE_QUERY_2_MANIFEST.json'))
for item in ['.bundle','_EVIDENCE.tar.xz','_OFFLINE_WHEELS.zip']:
    p=pathlib.Path('PGM_DENSE_QUERY_2'+item)
    e=m['artifacts'][p.name]
    assert p.stat().st_size==e['bytes']
    with p.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==e['sha256']
PY
pin=f4243d81be3a22ab6c83eae88d6b4ffb4c9dba90
freeze=3065099a87de2a868a5a8cd8b533e0be7d459efd
ref=refs/heads/research/dense-query-2
bundle="$PWD/PGM_DENSE_QUERY_2.bundle"
git clone --no-local --no-tags --no-checkout "$BASE_REPO" review
git -C review cat-file -e "$pin^{commit}"
git -C review bundle verify "$bundle"
git -C review bundle list-heads "$bundle"
git -C review fetch --no-tags "$bundle" "$ref"
git -C review checkout --detach FETCH_HEAD
test "$(git -C review rev-parse HEAD)" = "$(python3.12 -c 'import json; print(json.load(open("PGM_DENSE_QUERY_2_MANIFEST.json"))["final_commit"])')"
test "$(git -C review show -s --format=%P HEAD)" = "$freeze"
test "$(git -C review show -s --format=%P "$freeze")" = "$pin"
git -C review fsck --full
git -C review diff --name-status "$pin" HEAD
git -C review diff --exit-code "$pin" HEAD -- src tests
tar -xJf PGM_DENSE_QUERY_2_EVIDENCE.tar.xz
(cd evidence && sha256sum -c --quiet SHA256SUMS)
python3.12 -m zipfile -e PGM_DENSE_QUERY_2_OFFLINE_WHEELS.zip .
sha256sum -c evidence/setup/wheels.sha256
python3.12 -m venv verify
py="$PWD/verify/bin/python"
"$py" -I -B -m pip install --no-index offline/*.whl
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export MPLCONFIGDIR="$PWD/plot-cache"
s=review/research/dense_query_2
"$py" -I -B evidence/postseal/prefix_replay.py "$s" evidence > replay.jsonl
tail -1 replay.jsonl
"$py" -I -B "$s/score.py" evidence rescored
"$py" -I -B "$s/receipt_totals.py" evidence > recount.json
cmp recount.json evidence/recount.json
for name in describe subset
do
    "$py" -I -B "evidence/postseal/$name.py" evidence > "$name.json"
done
cmp describe.json evidence/postseal/description.json
cmp subset.json evidence/postseal/subset.json
for p in evidence/tables/*.csv evidence/tables/summary.json
do
    cmp "$p" "rescored/${p##*/}"
done
```

Expect **48 matching audits** covering the 12 controls and slots 00–35. The next line reproduces the missing public record on failed slot 36. The last line leaves 11 slots unlaunched and the two-key decision unresolved. This delivery uses a separately labeled post-seal driver. It calls the frozen verifier on every auditable slot, validates the failed receipt and requires the exact original failure from a fresh isolated audit. Running the unchanged `replay.py evidence` directly will stop at 36 on the recorded unsuccessful audit. That failure is preserved. The frozen `replay.py evidence --hash-only` command checks identity, inputs, exact fixtures and tamper cases without individual receipt replay.

Both descriptive scripts in `evidence/postseal` are post-seal additions. A copy of all three additional scripts is included in the final research directory. No acquired file, frozen source or score was replaced.

Full replay rechecks the submitted hashes, pinned trees, wheel code, generated solver reversal, immutable setup and cache, draw chain, original model bytes, assignments, validation, supervision, proof and work records. Each re-audit runs in a fresh process with a 180 s and 3 GiB limit on the first available CPU. It compares the newly computed audit and cost objects to the originals. Local timing and rasterization can differ. Read the original supervision logs for acquisition times. The re-audit is read-only with respect to evidence. The stored wheel of pgm and native binaries serve as identity evidence and are never installed or executed in replay.

The frozen protocol and the acquisition scripts are included for inspection. Do not run the campaign for replay. Sampling used independent OS entropy. The seed in the API contract cannot reproduce the stream. A hash binds the material presented here, without proving the contents of unobserved entropy or the absence of sub-sample memory peaks. See [the field proof](FIELDS.md) and [measurement limits](COST.md).
