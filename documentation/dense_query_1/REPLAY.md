# DENSE-QUERY-1 independent replay

The schedule is closed. Do not invoke campaign.py. Offline replay never calls inference. The original controller required Linux, CPython 3.12.16, Clang 19.1.7, the unmodified pinned wheel and explicitly prepared libraries. Audit on Linux x86-64 with the same Python. Use a clean local clone containing the prerequisite and ancestors. No remote publication is required.

Place the delivery manifest, incremental Git bundle and evidence archive in an empty directory. For a fully offline installation place PGM_DENSE_QUERY_1_OFFLINE_WHEELS.zip alongside them. Set BASE_CLONE to an absolute path containing the prerequisite. Examine the hash and reference inventory before importing anything.

```bash
set -euo pipefail
export BASE_CLONE=/absolute/path/to/existing/pgm
P=afd725a05c124621a20965b864ff377cf37ecefc
R=refs/heads/research/dense-query-1
B="$PWD/PGM_DENSE_QUERY_1.bundle"
python3 - <<'PY'
from pathlib import Path
from hashlib import sha256
import json
m=json.loads(Path('PGM_DENSE_QUERY_1_MANIFEST.json').read_bytes())
for name,v in m['files'].items():
    f=Path(name)
    if name.endswith(('.bundle','EVIDENCE.tar.xz')) or f.exists():
        assert f.stat().st_size==v['bytes'] and sha256(f.read_bytes()).hexdigest()==v['sha256']
print(m['final'],m['freeze'])
PY
git clone --no-checkout --no-local --single-branch --branch main "$BASE_CLONE" review
git -C review cat-file -e "$P^{commit}"
git -C review bundle verify "$B"
git -C review bundle list-heads "$B"
git -C review fetch --no-tags "$B" "$R"
git -C review checkout --detach FETCH_HEAD
git -C review fsck --full
git -C review rev-parse HEAD HEAD^{tree} HEAD:src HEAD:tests
git -C review diff --exit-code "$P" HEAD -- src tests
git -C review diff --name-only "$P" HEAD
python3 - <<'PY'
import json,subprocess
m=json.load(open('PGM_DENSE_QUERY_1_MANIFEST.json'))
v=subprocess.check_output(['git','-C','review','rev-parse','HEAD','HEAD^{tree}'],text=True).split()
assert v==[m['final']['commit'],m['final']['tree']]
PY
tar -xJf PGM_DENSE_QUERY_1_EVIDENCE.tar.xz
(cd evidence && sha256sum --quiet -c SHA256SUMS)
```

The offline package requires numpy 2.3.5, scipy 1.17.0, psutil 7.2.2 and gmpy2 2.3.2. Matplotlib 3.10.8 renders the chart. Use a local wheelhouse for offline installation, or omit the wheel extraction and both PIP exports if installing from an authorized package index. Do not install pgm in this interpreter. No native file from the evidence is executed.

```bash
export PIP_NO_INDEX=1
python3.12 -m zipfile -e PGM_DENSE_QUERY_1_OFFLINE_WHEELS.zip .
export PIP_FIND_LINKS="$PWD/offline"
python3.12 -m venv verify
PY="$PWD/verify/bin/python"
"$PY" -m pip install numpy==2.3.5 scipy==1.17.0 psutil==7.2.2 gmpy2==2.3.2 matplotlib==3.10.8
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
D=review/research/dense_query_1
"$PY" -I -B "$D/replay.py" evidence > review.jsonl
tail -1 review.jsonl
"$PY" -I -B "$D/score.py" evidence rescored
for x in evidence/tables/*.csv evidence/tables/summary.json; do cmp "$x" "rescored/$(basename "$x")"; done
"$PY" -I -B "$D/receipt_totals.py" evidence > recount.json
cmp recount.json evidence/recount.json
git -C review status --porcelain
```

The plot may differ in font rasterization across hosts. CSV and JSON comparisons are exact. The --hash-only flag to replay.py still checks source identity, original seals, deterministic inputs, exact tiny truth, gate arithmetic and risk. It skips cold per-receipt audits. A full run independently audits every preserved call under its own 180 s and 3 GiB cap, checks each cost record and compares with the archived audit. It inspects the original ten mutation rejections without generating new trials. receipt_totals.py is a separate post-seal expansion of native prefix accounting. It changes no frozen score.

## Evidence map

- setup/ contains platform, dependency and compiler versions, one-time build logs, wheel, metadata and loader receipts. cache/ stores the original immutable binaries only for identity checks. No rebuild is required.
- main.before and main.after are the observed live references. pin, contract.txt and the freeze commit's file hashes bind the starting trees and protocol.
- initial/ contains the six complete enumerations, twelve slots, offline gate arithmetic, tamper results and validation seal. The original executable identities and complete 48-row schedule precede draw.json. inventory.json binds every anonymous input and assignment before start.json.
- slots/ preserves per-request models, queries, evidence, process logs, public or specialized answers, retained submodels, all available proofs and prefixes, process accounting, cold sealing, the external verifier and its independent supervision. A partial native batch may have no terminal proof. The sealed.json record binds acquisition before scoring.
- tables/ contains the original scores and chart. The scoring note defines each file. SHA256SUMS covers the payload except itself. The external manifest binds the compressed archive and advertised Git objects. A repeat review cannot attest physical execution, unobserved entropy or exact dense truth.
