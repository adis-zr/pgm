# FM38 · Review and restore

The evidence stands on its own for inspection and collation. Restoring the local Git branch requires the published base. This delivery authorizes no publication and contains no new production code.

## Verify the delivery

Put the external manifest next to the downloadable files. The following read-only check verifies the archive and every member, including the internal copies of the bundle, report, plotting CSV, standalone notes and identity. It requires only Python's standard library. The external manifest excludes itself to avoid recursion.

```python
from pathlib import Path
from hashlib import sha256
import json, tarfile

manifest = json.loads(Path("PGM_FM38_MANIFEST.json").read_text())
def verify(data, entry):
    assert len(data) == entry["bytes"]
    assert sha256(data).hexdigest() == entry["sha256"]

for entry in manifest["files"]:
    path = Path(entry["name"])
    if path.is_file():
        verify(path.read_bytes(), entry)
archive = manifest["archive"]
verify(Path(archive["name"]).read_bytes(), archive)
expected = {x["path"]: x for x in manifest["members"]}
assert len(expected) == len(manifest["members"])
with tarfile.open(archive["name"], "r:xz") as t:
    for member in t:
        assert member.isfile()
        verify(t.extractfile(member).read(), expected.pop(member.name))
assert not expected
```

Extract to a new directory. The archive has one root named `fm38`. The manifest lists regular files. Empty working directories need no reconstruction for review.

| Location under fm38 | Purpose |
| --- | --- |
| documentation/transfer38 | Contract, zero-amendment protocol, prospective theory and schedules, fixtures, full report and ledgers |
| research/transfer38 | Frozen tools plus the two post-run reporting programs |
| base | Pinned production source, packaging and selected original FM36 generation and acceptance records for source inspection |
| setup and native-cache | Original verification manifests, environment, import paths, new wheel and exact accepted native binaries with build records |
| controls and history | Regenerated control fixtures, prior candidate arrays, independent enclosures and extra A032 repair comparator |
| runs/TINY and runs/REF-* | Independent checks, raw integer Z and all singleton numerators and fractions |
| runs/G* and the four control IDs | Exact job specification, public output, probe, registration, worker receipt, schedule, validation, stdout, stderr and terminal record |
| ledger.jsonl | Serial reservations, spawns, terminals and closures, including the config, environment and payload digests |
| delivery | Bundle and review files, full path parity and independent restore transcripts |

## Restore the incremental bundle

Starting outside an existing checkout, set REPO to a repository containing the pinned base and BUNDLE to the absolute bundle path. Use a fresh review directory. The commands below fetch the base first and import both new commits exclusively from the incremental bundle. The archived restore transcript also proves that the receiving repository lacked both new commits before the bundle fetch.

```sh
base=87178585b32a680f6079e1c6bef7afb5204bba92
branch=research/fm38-grid-transfer
git init -q review
git -C review fetch -q --no-tags "$REPO" "$base"
git -C review checkout -q --detach "$base"
git -C review bundle verify "$BUNDLE"
git -C review fetch -q --no-tags "$BUNDLE" "refs/heads/$branch:refs/heads/$branch"
git -C review switch -q "$branch"
git -C review rev-parse HEAD 'HEAD^{tree}' HEAD:src HEAD:tests
git -C review diff --name-status "$base" HEAD
git -C review diff --check "$base" HEAD
git -C review fsck --full
git -C review status --porcelain
```

Compare the hashes with PGM_FM38_IDENTITY.json. Base root is `16d05f22b68c185b0057cdb02ecce7cc582f3fcc`. Both source trees are `ac9bd5e526760ff6dee27adab9d32270c7134aec`, and both test trees are `123f114ddb5cfaec48984753c99960b76c15f652`. Every change is an addition in research/transfer38 or documentation/transfer38. The first new commit freezes the campaign. The second adds reporting only.

## Collate without launching a candidate

In a disposable copy of the restored checkout, with the extracted archive next to it, run the following from the repository root. The first program reads receipts and structured results. It rechecks hashes, slot order, protected budget, process closure, accepted schedules, work partitions and control identity. It invokes no oracle, worker or inference API. The second program uses ReportLab, PyMuPDF, Open Sans and DejaVu fonts at the paths in the script. It exports five PNGs and a six-page PDF. The original PNGs and PDF are included.

```sh
python -B research/transfer38/analyze.py ../fm38
python -B research/transfer38/report_pdf.py ../review-report.pdf
```

The checker that actually performed original-coordinate rational validation is frozen in `check.py`. Per-call exact maxima, reference hashes and status are in validation.json. The raw answers and integer numerators permit inspection without trusting the decimal CSV summaries.

## Minimal evidence for the 8×8 boundary

The smallest observed reversal uses `G8x8-K2-NONE-ALL` and `G8x8-K2-CUT-ALL`. The two case stems identify the .uai files and their .uai.evid neighbors in fixtures. The request IDs identify the corresponding .json query lists. The full input files have the same hash. The ALL inventory has 128 states before evidence and 112 after evidence. Check the matching result.json records under runs, including the planning physical volume, first attempt reason and mechanism counters. These observations already suffice to reproduce the comparison from records.

The exact public call below describes each single request for a future separately owned reproduction. Set fixture_dir to the absolute fixture directory and case to either stem. Use a fresh installed process and the same native identities for each call. The recorded campaign invoked [probe.py](../../research/transfer38/probe.py) under [owner.py](../../research/transfer38/owner.py), which enforces the separate 22-second clock, monitor, registration and validation. The snippet only shows API arguments.

```python
from pathlib import Path
import json, pgm

root = Path(fixture_dir)
queries = json.loads((root / (case + "-ALL.json")).read_text())
result = pgm.infer(str(root / (case + ".uai")), queries=queries,
                   budget=20, memory_mib=3072, epsilon="1/200",
                   delta="0", mode="deterministic", seed=3801)
```

The NONE record selects compiled contraction and counts 140,241 native operations. CUT selects a stream and counts 9,290,562. The CUT contraction figure of 1,020 represents planned forward rows only. No program here forces a method or executes a successor.

## Original setup and execution provenance

The original isolated checkout was on Linux x86-64, CPython 3.12.16 with NumPy 2.3.5, SciPy 1.17.0, psutil 7.2.2, gmpy2 2.3.2 and MPFR 4.2.2. The virtual environment isolated pgm, reused the host's NumPy, SciPy and psutil distributions and included a RECORD-verified copy of gmpy2. Python isolated mode and an external working directory excluded the checkout. Setup recorded all import paths and versions. Single-thread settings are in setup/env.json.

Bootstrap checked the original FM36 and FM36-R archive hashes and each of their 653 and 626 respective members. It copied only the relevant historical records and native cache, built the isolated package from the pinned Git archive and verified each installed file. The CC and CXX values in the archived environment are the original compiler identity strings for cache lookup. The old compiler paths need not exist on this machine. No compiler ran, and no binary was changed. The original full historical campaigns and host dependency distributions are external dependencies of a fresh bootstrap. Their provenance is preserved in setup. Review and receipt collation do not need them.

The original generator wrote artifacts and the ordered inventory before the first payload. The three serial owner invocations ended at slots 13, 37 and 41. Each continuation checked the already closed prefix. The numerical jobs used a clean checkout of the freeze, with installation and evidence paths bound in the manifest. Machine-specific absolute paths and timestamps are deliberate historical evidence. Relocating them would require a newly frozen setup for any future campaign. Do not edit this evidence to pretend a new run shares the original identity.
