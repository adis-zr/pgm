# Reproducing the FM41 audit

The frozen campaign is closed. The instructions below verify the saved run without launching a solver, planner or new benchmark. Use Python 3.12 with assertions enabled, Git and Bash. Set BASE_REPO to an absolute path to a trusted local clone containing the FM40 commit. Begin in a new directory with PGM_FM41_COMPLETE_EVIDENCE.tar.xz and PGM_FM41_MANIFEST.json. Compare the manifest SHA-256 with the task Page or handoff message. This digest is external so the manifest need never hash itself.

## Verify the archive

Check the digest before extracting. The short verifier rejects special files, unlisted entries, duplicates and path traversal. The same checks and verification of standalone artifacts are available in research/difficulty41/unpack.py once the bundle is restored.

```bash
set -eu
sha256sum PGM_FM41_MANIFEST.json
python -B - <<'PY'
from pathlib import Path
from hashlib import sha256
import json, tarfile
m = json.loads(Path('PGM_FM41_MANIFEST.json').read_text())
def verify(data, record):
    assert len(data) == record['bytes'] and sha256(data).hexdigest() == record['sha256']
archive = Path(m['archive']['name'])
verify(archive.read_bytes(), m['archive'])
records = {r['path']: r for r in m['members']}
assert len(records) == len(m['members']) == m['member_count']
assert not Path('fm41').exists()
with tarfile.open(archive, 'r:xz') as t:
    for x in t:
        p = Path(x.name)
        assert x.isfile() and p.parts[0] == 'fm41' and '..' not in p.parts
        data = t.extractfile(x).read()
        verify(data, records.pop(x.name))
        p.parent.mkdir(exist_ok=True, parents=True)
        with p.open('xb') as out:
            out.write(data)
assert not records
for record in m['files']:
    verify((Path('fm41/delivery') / record['name']).read_bytes(), record)
print('All members verified')
PY
```

## Restore and regenerate

The archive includes the incremental bundle. Restore in an empty object store so a pre-existing delivery cannot hide a broken bundle. Check the restore script before executing it. The script fetches only the base and its ancestors from the local clone. It checks delivery absence, the required prerequisite, object integrity, source and test identities, changed paths and a clean checkout.

```bash
bundle="$PWD/fm41/delivery/pgm-fm41-difficulty-ladder.bundle"
tip=$(python -c 'import json; print(json.load(open("fm41/delivery/PGM_FM41_IDENTITY.json"))["commits"]["delivery"]["commit"])')
bash fm41/research/difficulty41/restore.sh "$BASE_REPO" "$bundle" review "$tip"
python -B review/research/difficulty41/analyze.py fm41 audit-tables
diff -r audit-tables review/documentation/difficulty41/analysis
```

The analysis is an offline collation and consistency audit. It verifies the two freeze bindings, original job records and clocks, plan and registration evidence, selected confirmation inventory, and the original coordinate checks. It does not recompute exact partition masses. The charged numerical algorithms are in truth.py and truth.cpp, and the rational publication checks are in check.py. For an individual coordinate use the row identified by its original variable and state in coordinates.json. For exact truth divide the corresponding integer in nums by Z from the same model's reference. An independent historical interval gives two distinct endpoints. Never replace an enclosure by its midpoint in a containment test.

## Evidence layout

| Path in fm41 | Contents |
|---|---|
| documentation/difficulty41 | Issued contract, inventory, canonical fresh fixtures, setup and sentinel fixtures, freezes, design notes, tables, plots and verdicts |
| research/difficulty41 | Generator, installation, exact reference, ranking guard, serial owner, checker, work reconstruction and offline reporting |
| inputs, history | Prior bound bytes, FM40 ordinary records and reference files, plus six earlier comparisons |
| provenance | Startup observation, accepted manifests and audit, source contract comparison and earlier verification records |
| setup | Interpreter, wheel, dependency and site hashes, strict build identities, cached binaries, separate integer reference build and logs |
| runs, ledger.jsonl | Original jobs, registrations, raw outputs, stderr, per-coordinate checks, work, terminal and closure records |
| selection.json | All eligible triggering rows, ordinary outcomes, terminal hashes and the selected suffix |
| delivery | Portable artifacts, Git identities, path audit and independent restore log |

The original paths identify the measured host. The external interpreter was invoked through its venv path with isolated mode and bytecode writes off. The reference library was built with the recorded g++ flags and GMP 6.3.0. Engine compiler paths retained from FM40 are native cache keys. A package-manager metadata query after the first reference compilation found no dpkg records on this host. The final build uses pkg-config to report the version. Both preparation logs are retained. No engine recompilation or calibration occurred. Host system packages and the interpreter are identified by hashes and versions rather than redistributed as an operating system image.

For a new authorized experiment, installation requires the accepted FM40 evidence structure, matching host distributions and a gmpy2 donor. The preparation steps are recorded in install.py and build_truth.sh. The inventory includes historical monotonic cutoffs, absolute receipts and prefix hashes. Reusing the original ledger, extending the ceiling or relaunching its jobs is outside this delivery.

## Charts

The three vector PDF pages and matching PNGs were built with Python 3.12.16 and Matplotlib 3.10.8. From the restored repository, write to a separate directory to keep the checkout clean.

```bash
python -B research/difficulty41/figures.py ../audit-figures.pdf documentation/difficulty41/analysis ../audit-png
```

The input tables are the reproducibility target. PDF encoding and figure metadata can vary by host.
