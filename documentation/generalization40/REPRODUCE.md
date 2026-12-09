# FM40 review from saved records

The delivery is local. The base is the published FM39-Q commit. Verify the external manifest hash against the FM40 Page before extracting the archive. The following commands require a local Git repository containing the base, the full evidence archive and the external manifest. Use a fresh directory. All commands below are offline checks on recorded artifacts. They launch no inference, reference generation, diagnostic or fitting.

## Verify every byte

```bash
python - <<'PY'
from pathlib import Path
from hashlib import sha256
import json,tarfile
m=json.loads(Path('PGM_FM40_MANIFEST.json').read_text())
def check(b,t):
    assert len(b)==t['bytes'] and sha256(b).hexdigest()==t['sha256']
a=Path(m['archive']['name'])
check(a.read_bytes(),m['archive'])
for r in m['files']:
    f=Path(r['name'])
    if f.is_file():check(f.read_bytes(),r)
members={r['path']:r for r in m['members']}
assert len(members)==len(m['members']) and not Path('fm40').exists()
with tarfile.open(a,'r:xz') as t:
    for x in t:
        f=Path(x.name)
        assert x.isfile() and f.parts[0]=='fm40' and '..' not in f.parts
        b=t.extractfile(x).read()
        check(b,members.pop(x.name))
        f.parent.mkdir(exist_ok=True,parents=True)
        f.write_bytes(b)
assert not members
PY
```

## Restore only above the pinned base

Set BASE_REPO to the absolute path of the trusted local repository.

```bash
set -eu
base=12cbf767d791dc3210237a2911dac32733bf4606
branch=research/fm40-structural-generalization
bundle="$PWD/fm40/delivery/pgm-fm40-structural-generalization.bundle"
tip=$(python -c 'import json;print(json.load(open("fm40/delivery/PGM_FM40_IDENTITY.json"))["commits"]["delivery"]["commit"])')
git init -q review
git -C review fetch -q --no-tags "$BASE_REPO" "$base"
git -C review switch -q --detach "$base"
if git -C review cat-file -e "$tip^{commit}" 2>/dev/null; then exit 1; fi
git -C review bundle verify "$bundle"
git -C review fetch -q --no-tags "$bundle" "refs/heads/$branch:refs/heads/$branch"
git -C review switch -q "$branch"
test "$(git -C review rev-parse HEAD)" = "$tip"
git -C review rev-parse 'HEAD^{tree}' HEAD:src HEAD:tests
git -C review fsck --full
git -C review diff --name-status "$base" HEAD
git -C review -c core.whitespace=-blank-at-eof diff --check "$base" HEAD
test -z "$(git -C review status --porcelain)"
python -B review/research/generalization40/analyze.py fm40 audit-tables
diff -r audit-tables fm40/documentation/generalization40/analysis
```

The supplied contract intentionally retains the two terminal LF bytes that restore the Field Marshal's published digest. Default git diff --check flags the last blank line. The restore also checks the exact contract digest. No whitespace exception applies to any source file. The analysis uses the Python 3.12 standard library. Plotting separately requires Matplotlib. The audit confirms hashes, ordered reservations, closed processes, authoritative clocks, packet contents or reconstructed digests, worker consumption, prices and recorded per-coordinate checks. It does not generate new truth or repeat private API calls. The exact Fractions comparisons are in check.py and were charged to their respective original jobs.

## Evidence map

All paths here are relative to the extracted fm40 directory.

| Location | Record |
|---|---|
| documentation/generalization40 | Exact contract, pre-payload correction, freezes, checks amendment, canonical fixtures and inventory, theory, reporting and chart sources |
| research/generalization40 | Installed package preparation, generator, independent reference, controller probe, serial owner, checker, work reconstruction and offline collation |
| inputs and history | Six anchors and verified prior jobs, independent reference files, accepted FM39 candidate results, work and validation |
| provenance | Both earlier manifests and archive verification receipts. The historical archives remain available from the task links. |
| setup | Venv and package identities, recorded dependency checks, wheel, original compiler keys, strict native cache and preparation log |
| ledger.jsonl | Reserve, spawn, terminal and closure events in order |
| runs/TEST-* | Tiny checks, deliberately adopted child, isolated ordinary and diagnostic calls |
| runs/REF-* | Exact integer partition masses, paired numerators, raw digests and one separate full enumeration |
| runs for each API slot | Job, clocks, output, plan registrations, checked coordinates, work and terminal. Forced observations include diagnostic.json. |
| delivery | Standalone deliverables, exact identity, changed paths, restore transcript, freeze snapshots and Observatory ZIP |

The original installation used the venv executable without resolving its symlink. The engine ran with -I -B from the external runner directory. No interpreter, host distribution tree or operating system is included. Historical absolute paths identify the original host. A fresh campaign would require new ownership and a new freeze. The linked archive holds the authoritative original results.
