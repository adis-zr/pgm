# FM42 offline reproduction

The campaign is closed. Only replay saved records. The reference is already bound to the input. No inference, numerical setup, reference generation or planner call belongs in replay.

## Verify and extract

Use Python 3.12 with assertions enabled, Bash and Git. The original chart used Matplotlib 3.10.8. The separate manifest has an external SHA-256 pin on the FM42 task Page. Keep the manifest beside PGM_FM42_COMPLETE_EVIDENCE.tar.xz. The following bootstrap checks the pin, the archive and every member before exclusive creation in a new directory. It uses no archived code. Set PIN to the observed manifest digest and BASE_REPO to the absolute path of a trusted local Git repository containing d11753f26af0c22e56f00485202b63407bc83dc7 and its ancestors.

```bash
set -eu
python -B - "$PIN" <<'PY'
from pathlib import Path as P
from hashlib import sha256
import json,sys,tarfile
manifest=P('PGM_FM42_MANIFEST.json')
assert __debug__ and sha256(manifest.read_bytes()).hexdigest()==sys.argv[1]
m=json.loads(manifest.read_text())
def check(data,entry):
    assert len(data)==entry['bytes'] and sha256(data).hexdigest()==entry['sha256']
archive=P('PGM_FM42_COMPLETE_EVIDENCE.tar.xz')
check(archive.read_bytes(),m['archive'])
items={x['path']:x for x in m['members']}
assert len(items)==m['member_count']==len(m['members'])
assert not P('fm42').exists()
with tarfile.open(archive,'r:xz') as t:
    for x in t:
        p=P(x.name)
        assert x.isfile() and p.parts[0]=='fm42' and '..' not in p.parts and str(p)==x.name
        rec=items.pop(x.name)
        assert rec['bytes']==x.size
        data=t.extractfile(x).read()
        check(data,rec)
        p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('xb') as f:
            f.write(data)
assert not items
for x in m['files']:
    check((P('fm42/delivery')/x['name']).read_bytes(),x)
PY
```

## Restore and audit

Inspect the verified scripts before use. Begin with a new review directory name. The restore initializes an empty Git object store and fetches only the prerequisite commit history. It checks absence of Freeze A, Freeze B and delivery before importing the single-branch bundle, verifies parentage, all tree identities, allowed additions, whitespace and Git object integrity, then checks the working tree. Replay compares every original table, a second standard-library audit and the chart. A different font or rendering stack may change PNG bytes. The tables are authoritative.

```bash
bash fm42/research/confirmation42/restore.sh "$BASE_REPO" \
  fm42/delivery/pgm-fm42-pricing-confirmation.bundle review \
  fm42/delivery/PGM_FM42_IDENTITY.json
bash review/research/confirmation42/replay.sh review fm42 replayed
```

## What to inspect

- documentation/confirmation42 contains the exact contract, frozen inventory and protocol, both freeze records, report, clock accounting, chart and six analysis files. The inventory has two test IDs and 18 new requests. The ledger's job number includes the two ownership checks. Inference slot 8 is therefore job 10.
- analysis/observations.json contains all 18 rows with job and input bindings, phase partitions, calibration and price components, admission, transport, plan and worker fingerprints, typed arithmetic and validation. Its CSV is a flat subset. The automatic_winner on a forced row describes the local unforced comparison inside that diagnostic. Use only A to score selection.
- analysis/pairs.json contains all six same-repetition triplets with prices, status, eligibility, fastest companion, signed loss, ratio, strict gates, rescue lists and paired phase differences. The corresponding CSV retains both clocks. summary.json separates the scopes. ownership.json records every closure. Times are seconds, fractions have no percentage scaling and memory is bytes. Null marks an absent or inapplicable observation.
- The slot 8 method_choice is RETAINED. Its reason and construction time are measured. Only stream scheduling work is present in the first instruction. No ordinary choice fingerprint or complete price exists. The offline analysis reconstructs that unpriced three-instruction plan separately from the 17 priced plans. The independent audit also distinguishes RETAINED, after its initial offline check assumed every decision was priced. No measurement was changed or repeated.
- runs contains raw job metadata, environment and source bindings, stdout, stderr, registrations, supervisor receipts inside result.json, probes, diagnostics, coordinates, validation, work and terminal records. ledger.jsonl contains the authoritative through-terminal CLOSE timestamps. Per-job job.json names the exact query in accepted and in the pinned difficulty41 fixtures. All historical absolute paths identify the execution host only.
- accepted contains the exact FM41 input, query, reference and installation subset. provenance includes the original external FM41 manifest and review, pasted prompt, dependency log, campaign logs and independent arithmetic audit. setup contains the actual wheel, strict native cache, per-file installed manifests and host identity. Host dependencies are identified by file hash, with no operating system image required for replay.
- inherited contains the original FM41 modules and relevant pricing and policy sources. diffs holds direct preparation, payload and owner differences and the four unmodified module hashes. Additional audit code and reporting are present as additions in the incremental bundle. delivery contains the bundle, identity, change list, clean restore log and standalone review artifacts. The external manifest hashes the finished archive and embedded files. It is deliberately outside the archive.
