# FM39 verification and evidence map

The local incremental bundle requires adis-zr/pgm at the verified FM38 base. The bundle contains an **unaccepted production candidate**. All evidence described below already exists. The audit uses only Git, Python 3.12 standard library code and the supplied artifacts. It does not launch inference, compile code, refit prices or run tests.

## 1. Verify the delivery

Save the manifest and evidence archive in the same directory. Compare the manifest SHA-256 to the FM39 task Page. The manifest has one entry per regular archive member and one per standalone file other than itself. Its archive record hashes the compressed bytes. The archive carries the same bundle and identity as the standalone copies.

```bash
sha256sum PGM_FM39_MANIFEST.json
python - <<'PY'
import hashlib, json, pathlib, tarfile
P = pathlib.Path
m = json.loads(P("PGM_FM39_MANIFEST.json").read_text())
def check(b, r):
    assert len(b) == r["bytes"]
    assert hashlib.sha256(b).hexdigest() == r["sha256"]
arc = P(m["archive"]["name"])
check(arc.read_bytes(), m["archive"])
for r in m["files"]:
    if P(r["name"]).is_file():
        check(P(r["name"]).read_bytes(), r)
expected = {x["path"]: x for x in m["members"]}
assert len(expected) == len(m["members"])
assert not P("fm39").exists()
with tarfile.open(arc, "r:xz") as t:
    for a in t:
        path = P(a.name)
        assert a.isfile() and path.parts[0] == "fm39" and ".." not in path.parts
        data = t.extractfile(a).read()
        check(data, expected.pop(a.name))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
assert not expected
print("Every member verified")
PY
```

## 2. Restore the pinned branch locally

Set BASE_REPO to a trusted local repository containing the specified commit. The original restore used a fresh empty object store, fetched only the pinned base and ancestors, checked that the delivery was absent and then fetched the bundle. No new branch on any remote is required.

```bash
set -eu
base=9f300c188aa3d9557f53491803df107b65785a67
branch=research/fm39-complete-cost-choice
bundle="$PWD/fm39/delivery/pgm-fm39-complete-cost-choice.bundle"
identity="$PWD/fm39/delivery/PGM_FM39_IDENTITY.json"
tip=$(python -c 'import json,sys;print(json.load(open(sys.argv[1]))["commits"]["delivery"]["commit"])' "$identity")
git init -q audit
git -C audit fetch -q --no-tags "$BASE_REPO" "$base"
git -C audit switch -q --detach "$base"
if git -C audit cat-file -e "$tip^{commit}" 2>/dev/null; then exit 1; fi
git -C audit bundle verify "$bundle"
git -C audit fetch -q --no-tags "$bundle" "refs/heads/$branch:refs/heads/$branch"
git -C audit switch -q "$branch"
test "$(git -C audit rev-parse HEAD)" = "$tip"
git -C audit fsck --full
git -C audit diff --check "$base" HEAD
git -C audit diff --name-status "$base" HEAD
git -C audit diff --exit-code 8adf99e2de16fd742cf90ad771ce8ab339d08c6b HEAD -- src tests
python -B audit/research/methodchoice39/analyze.py fm39
test -z "$(git -C audit status --porcelain)"
```

Compare the restore transcript and changed paths in `fm39/delivery`. The independent restore used the base's source objects to verify the base wheel, and the restored tip's objects to verify the candidate wheel. The reporting program checks the ledger progression, hashes and eligibility of every scheduled receipt, exact inventory and check flags, dispatch and inline packet identities, physical schedules, pricing units against actual counters, both timing partitions, and test union. It reads archived coordinate checks. Original numerical validation happened inside each job. The report generator makes no independent inference or new timing observation. The largest control used a plan file. That ephemeral file was cleaned up. Its packet digest is reconstructed from the returned instruction. Every ordinary grid packet is present inline in its worker registration.

## 3. Evidence map

All paths below are relative to the extracted `fm39/` root. Paths recorded by the original jobs are historical and should not be executed as scripts.

| Path | Contents |
| --- | --- |
| `documentation/methodchoice39/` | Issued contract, protocol, amendments, original calibration bytes, frozen order, fit, boundary, report, handoff, elapsed record and analysis |
| `research/methodchoice39/` | Frozen diagnostic, fit, owner, checker, setup, supplements and the added offline analysis |
| `documentation/transfer38/` and `research/transfer38/` | Unmodified primary inputs, reference conventions, arithmetic reconstruction and installed-call probe |
| `controls/` and `history/` | Regenerated original Promedas inputs, historical and FM38 arrays, reference intervals, prior repair and history |
| `references/REF-*/` | The 12 archived integer results with original source checks and terminal identities |
| `setup/` | Live ref and trees, start and freezes, FM38 manifest and archive checks, preparation logs, dependency records, wheels, imports, native cache provenance and test fixtures |
| `ledger.jsonl` | Ordered reserve, spawn, terminal and closure events. Use the CLOSE measurement for fully owned wall time |
| `runs/<id>/` | Exact job, commands, stdout and stderr, registrations, process tree and terminal record. Inference jobs add probe, result, work, validation and per-coordinate records. Calibration adds integer truth. Test jobs add JUnit logs |
| `delivery/` | Standalone review artifacts, incremental bundle, SHA identities, changed-path audit, clean restore evidence and packaged plotting data |

The separate Observatory ZIP collects the analysis tables and explanatory data dictionary. `PRIMARY.csv` holds every primary pair. The four repetition-1 targets also occur in `TARGET_PAIRS.csv`. Use the request and repetition together to avoid double counting. `OBSERVATORY.csv` is the long-form grid ledger. Control timing stands alone.

## 4. Historical execution, for audit only

Freeze A is `03228702b5a7c482add7f7d6cbee7f5e8066d979`. Its calibration hook, feature definition, original checks, inventory and protocol are unchanged. Inventory creation verified the FM38 archive, regenerated the four controls from the FM36 generator and compared all digests. The four calibration inputs use the new digest prefix and seed. The fit was one call after the eight diagnostics. The production revision is `ace7985ee48d9de1029a63057cb689af184870c9`. The base-attribution and supplemental jobs used two prospective pre-evaluation owner amendments. Freeze B records the candidate tip, package hashes, closed prefix and 84-call order. Every evaluation terminal points to Freeze B. The post-freeze commit only adds reporting.

The original public jobs used the explicit venv executable paths with isolated mode, outside the checkout. Never canonicalize a venv interpreter symlink to its system executable. Base and candidate shared the host's numerical distributions, separately installed packages and separate verified cache copies. The test installation used the tracked source and a fresh strict build. The prior compiler strings for the reused caches are provenance, not local compiler paths. The four historical native build receipts are under each `setup/<side>/native-cache/` tree. The restored evidence contains the wheels and build products, hashes and environment records, not a copy of the operating system, dependency environments or compiler toolchain.

The original archive and manifest were bound to the supplied hashes in `setup/digests`. Verified members used by this task are included. The full FM38 archive is separately linked on the [source Page](https://chatgpt.com/space/page_5bc3ee35e5e88191947f4b5066a9c66d). The [FM39 task Page](https://chatgpt.com/space/page_f284fd2fe8e08191a870b211a43ba053) carries the freeze links and final manifest digest.
