# Portable review packet

`benchmarks/external/packet13.py` is a new transport tool. It does not change any
frozen experiment or run inference. The packet carries a full Git bundle, the
selected raw evidence, independent membership/hash manifests, and a standalone
copy of the tool. Check the delivered outer ZIP against its separately supplied
SHA256 before executing that copy.

The final and discovery analyses remain separate. All five are required:

| Evidence label | Role | Frozen analyzer | Regenerated reports |
| --- | --- | --- | --- |
| `regression` | `primary_final` | `return_boundaries12` | `ANALYSIS.json`, `PAIRS.json`, `REPORT.md` |
| `dense` | `primary_final` | `query_properties13_dense` | `ANALYSIS.json`, `REPORT.md` |
| `arithmetic` | `primary_final` | `return_arithmetic13` | `ANALYSIS.json` |
| `regression_first` | `discovery_first` | `return_boundaries12` | `ANALYSIS.json`, `PAIRS.json`, `REPORT.md` |
| `arithmetic_first` | `discovery_first` | `return_arithmetic13` | `ANALYSIS.json` |

Each cohort is bound to its own candidate and harness commit. Restore checks all
frozen commits are ancestors of delivery. The final qualification and all three
primary candidates/harnesses must have identical `src/pgm` and `pyproject.toml` to delivery.
Both first-pass candidates and harnesses are pinned to
`870cf843b11f3f166366f0c9c2a863660cb374b0`. Their required `qualification_first`
record is pinned to `b963eb5e8ef54ddc101918d03c1e8658b1ae10bc`, and that qualified
production must equal the first-pass candidate. The first-pass production may
differ from final delivery; no primary candidate receives this exception.
Replay creates a separate clean checkout at each frozen harness revision,
checks each frozen source closure against Git blobs, and only runs analysis.
Original experiment paths and inference/native subprocess execution are denied.
This is an audit guard for the trusted frozen analyzers, not an operating-system
sandbox for executing arbitrary hostile code.

Replay removes copied derived reports before regenerating them, compares their
bytes with the protected originals, and checks that the original evidence and
checkouts remain unchanged. An analyzer's `FAIL` or `INCOMPLETE` is preserved as
an experimental result. Successful transport/replay never converts it to a
passing benchmark or a release decision.

Build only after campaigns and all development controls have stopped writing
their receipts, and after committing the final packet tool and documentation.
The following is a template; set `delivery` to that full commit and
`qualified_final` to the final full-qualification source commit. Primary final
paths are the separately authorized second-pass destinations. The original
`regression`, `arithmetic`, and `qualification-b` directories remain untouched.
`qualification`, `qualification_first`, and `development` are required labels
alongside the five campaigns. Additional evidence labels can name either
individual files or directories. Keep the full qualification receipt ledger and
both passes' stdout/stderr, development controls, and costs.

```sh
python repo/benchmarks/external/packet13.py build \
  --repo repo \
  --delivery "$delivery" \
  --qualified "$qualified_final" \
  --evidence regression=regression-final \
  --evidence dense=dense \
  --evidence arithmetic=arithmetic-final \
  --evidence regression_first=regression \
  --evidence arithmetic_first=arithmetic \
  --evidence qualification=qualification-final \
  --evidence qualification_first=qualification-b \
  --evidence development=development \
  --evidence qualification_receipts.jsonl=QUALIFICATION_RECEIPTS.jsonl \
  --evidence qualification_receipt_groups=QUALIFICATION_RECEIPTS.jsonl.owned \
  --evidence qualification.stdout=qualification-final.stdout \
  --evidence qualification.stderr=qualification-final.stderr \
  --evidence qualification_first.stdout=qualification-b.stdout \
  --evidence qualification_first.stderr=qualification-b.stderr \
  --evidence source_packet_verification.json=BUNDLE_VERIFY.json \
  --evidence source_packet_identity.json=source-packet/PGM_SHARED_PLAN11_d1d6520/IDENTITY.json \
  --evidence source_packet_manifest.json=source-packet/PGM_SHARED_PLAN11_d1d6520/MANIFEST.json \
  --evidence runtime_configuration=tools \
  --evidence libdai_build.json=/workspace/scratch/226d1e4428b0/query-framework10/tools/LIBDAI_BUILD.json \
  --evidence libdai_qualification.json=/workspace/scratch/226d1e4428b0/query-framework10/tools/LIBDAI_QUALIFICATION.json \
  --document REPORT.md=repo/documentation/query-properties13/REPORT.md \
  --document DEVELOPMENT.md=repo/documentation/query-properties13/DEVELOPMENT.md \
  --output delivery-packet
```

Every selected regular file is included, including all first outcomes and logs.
The stable inventory is checked again after archiving to catch new/changed
receipts. Nested clean source checkouts, Python environments, and language/test
caches are pruned with explicit `STAGING.json` records. Pruned checkout commits
must also be ancestors included in the full bundle. Both qualification wheels
are required and checked against their separate retained wheel hash records.
No campaign member may be pruned. An optional `--omit relative/path=reason` can
exclude a declared reproducible tree outside campaigns; any such exclusion is
part of the evidence record, and should never exclude raw outcomes.

The full source bundle is built through a disposable bare clone. The original
repository's refs must be unchanged afterward. Verification in an empty Git
repository establishes that the bundle has no external prerequisites.

Then verify from fresh directories (using any Python 3.11+ environment with the
frozen analyzers' dependencies, including NumPy, and Git on `PATH`):

```sh
python delivery-packet/PACKET13.py verify delivery-packet \
  --restore restored-pgm \
  --replay-dir replayed-evidence \
  --receipt packet-verification.json
```

Keep the generated verification/replay receipts and final archive SHA256 with
the delivery. The packet directory itself is immutable after its manifest is
written; receipts must be outside it. Replay performs no new numerical
experiments, builds, or archived executable launches.
