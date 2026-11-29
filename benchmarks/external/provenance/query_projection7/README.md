# Round 7 prospective external query cohort

This packet was prepared using model metadata and content identities only. No solver was invoked, no marginal truth was read, and no inference or runtime profile was used to select a task or query.

- `ROUND7_HELDOUT_MODELS.json` is the original model selection freeze (SHA256 `3566e8ccec7a5ffabc4600a5eae2642926145b6659d8f9e0fc973522c7e1f178`).
- `QUERY_PROJECTION7_EVAL.json` appends the prospective query and contract (SHA256 `814e5d02627b68654c03adfa889f3dd75df872e9e13d6dca7e683b42ac924369`).
- `inputs/round7/` contains byte-for-byte model/evidence members from the official source archives. Paths in the manifests are relative to `benchmarks/external/` after import.
- `BLINDED_SELECTION_SUMMARY.json` reports sizes without task names or query variable identities. The implementation agents should receive the detailed manifest only after the implementation source freeze.
- `CANDIDATE_INVENTORY.json` retains all 208 source task identities, the exclusions and the eligible candidate pool.
- `select_holdout.py` and `select_queries.py` reproduce metadata selection. The former requires the sibling `repo` checkout at the published baseline `b26959890dcf75c1fa72f822d31482655d4dad39`; do not run it on a later checkout containing this new cohort, since those newly committed task hashes would then correctly count as exposed. The frozen source-text exposure bindings are included in the selection manifest. The latter needs only this directory's original model manifest and inputs.

The official UAI 2022 MAR archive hashes match the previously committed download provenance:

| Archive | Bytes | SHA256 |
|---|---:|---|
| Tuning | 6,675,703 | `3a05117fe976289aab9d6c04cae8385f57908ff6ca91b65ac970348fa19b619f` |
| Final | 2,141,166 | `3cbe1f4f640bd0e4203186588bde3fcfb64039ab71c595dade9ae18b9a65608b` |

URLs are recorded per task and in the download provenance. All source model/evidence pairs are retained exactly; no format conversion, regenerated evidence, or synthetic performance input is introduced.

Selection excludes all current 61 exposed tasks, all exclusions from the earlier exhaustive DGP exposure scan, and every candidate raw/canonical model hash appearing in the current repository's tracked non-provenance text. The scan does not use solver outcomes. Of 208 source records, 64 are excluded and 144 remain. The remaining five known families each contribute one task from their lower and upper halves by raw table-entry count. A fixed seeded SHA256 ranking selects within each half. The selected model identities were frozen before any scored cell.

Each new model has one fixed query: choose the unobserved variable minimizing SHA256(model SHA256, the literal tag `query-adaptive7-query-v1`, decimal variable id, separated by newlines), then request all its states. Contracts use the existing `single8` settings: outer 8 seconds, epsilon 1/200, delta 1e-6, unchanged internal allowance. The 10 tasks request 43 coordinates in total. Four arms and two repeats give 80 prospective cells.

The supported generalization claim is **new held-out task identities within known external benchmark families, absent from the available prior records**. It is not an unseen-family evaluation or proof that no unavailable historical experiment ever used these tasks. The old six holdouts are now exposed and remain regression inputs. No new DBN/protein/grid holdout claim is made because earlier DGP metadata already exposed all remaining candidates in those families. Results from this cohort must remain separate from the 61 exposed all-marginal tasks and the exposed 60 query contracts.
