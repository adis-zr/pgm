# FM36-R prospective transport repair qualification

Owner authorization: execute in the original chat; production changes for
explicit-query transport; separate branch/freeze; targeted tests, the ten
affected/unfinished FM36 primary requests and twelve comparisons; no push/merge.
Base production is FM35 `4d2425d9392c93a936160cfe3da90c8ee5cc2543` with the
accepted FM36 evidence/tooling delivery `608aa8bb5fc274fcc45a8d815f918476ca647566`.
Branch: `repair/fm36-r-explicit-query-transport`.

## Repair contract

All explicit queries use an owned compact-JSON file inside the existing
request TemporaryDirectory. CLI `--queries` remains supported for legacy
direct worker calls; the public controller uses `--queries-file`. An absent
request remains implicit ALL; an explicit empty request remains empty; order,
observed coordinates, source binding and QueryProblem fingerprint are retained.
No implicit-ALL substitution, inference shortcut or new method is introduced.

Serialization is streamed and polled against the original worker deadline;
the existing launch check is sampled again afterwards. The worker opens a
regular, nonsymlink file without blocking on a FIFO, checks size against current
memory headroom, reads at most its admitted size plus one byte, checks stable
identity/size/mtime, and independently validates domains/duplicates and the
existing source/query/plan binding. JSON null is invalid as a file payload.
Transport refusal cannot publish an answer. Partial serialization removes its
own file. All other files remain owned by the request TemporaryDirectory and
its already-accounted cleanup.

The admission estimate reserves 4096 bytes plus 128 times serialized bytes
against current process RSS headroom for decoding/copying/validation. It is a
conservative admission estimate, not an allocator theorem. The unchanged
whole-process-tree RSS cap remains the physical guard. No memory, deadline,
precision, planner, calibration or numerical-method allowance is increased.
Transport timing is reported separately in worker diagnostics. Normalizer,
evidence, certificate and terminal acceptance obligations are unchanged.

## Targeted checks and installation

Test file sizes around the old 131072-byte per-argument observation, payload
equivalence (implicit/explicit ALL, empty, subset/order), malformed/truncated
and changing payloads, duplicates/domains, source/query binding, mutually
exclusive transports, memory admission, deadlines, no-launch failure, FIFO/
symlink refusal, owned-file cleanup and existing public/query/plan/ownership
contracts. Include an installed public API smoke on independent unary factors
whose explicit arrays lie below and above that old argument size. All setup
costs/results are separate from primary rows.

Build the candidate wheel from the fixed repair source; install outside the
checkout. Check every packaged Python file against source. Preserve the pinned
e6b865b predecessor wheel and the accepted qualified libDAI plain binary/hash.
The public probe forbids research/benchmark imports and supplies only original
model bytes, evidence and explicit queries. Exact source/query/semantic bytes
match original FM36; only provenance path strings in task descriptors relocate.

## Frozen ordered qualification

Before these runs, commit/save this protocol, candidate, per-row expectations,
input/query hashes, installed wheel identity, original-reference identities,
launch order and environment. Retain the original FM36 freeze/outcomes and
review. This is a new FM36-R qualification, not a resumption or relabeling.

Four matched controls first, in this order: A32 FOCUSED, C32 FOCUSED, A64 ALL,
C64 ALL. They exercise both retained-method paths and provide contemporaneous
candidate comparison rows at64. Compare answer/guarantee sets, source/query
bindings and numerical method/arithmetic ledgers with their original FM36
records. Timing is measured afresh and is not required to be identical.

Then ten primary requests, in their original relative order:
A96 ALL; B96 ALL; D96 ALL; A128 ALL; B128 ALL; B128 FOCUSED;
C128 FOCUSED; C128 ALL; D128 ALL; D128 FOCUSED.

Then A64 ALL, C64 ALL, A128 ALL, C128 ALL, each with predecessor PGM,
libDAI JTREE, then libDAI BP: exactly twelve comparisons. Baseline source is
unchanged, including any query-transport defect in the old PGM. Do not repair
or exempt that arm. JTREE/BP output is empirical floating-point evidence,
not an outward certificate. Retain refusal, timeout and memory-censored rows;
never claim matched-success speedup from a refusal.

All 26 qualification calls use the unchanged per-request limits:
120 seconds internally, 122 seconds owned externally, epsilon1/200, delta0,
deterministic public mode, seed1701, 3072 MiB public memory, maximum2048 MiB
portfolio workspace, 3-GiB process-tree cap sampled20ms. Original source-size
precision and complete endpoint-work policy remain byte-identical. libDAI
configurations and wrapper are unchanged from FM36.

Cumulative owned limit:5400 seconds, including the four controls. Reserve122
before each launch and debit actual wall only after terminal owned closure.
One controller invocation runs the next frozen job, so a chat pause does not
silently restart an in-flight experiment. An existing unclosed job directory
blocks further launches; never automatically rerun or fabricate a receipt.
No extra seeds, increased limits, timing repetitions or adaptive cohort changes.

## Interpretation and acceptance

Transport closure requires no E2BIG/query-argument failure on the candidate
panel, exact explicit-query preservation at the worker boundary, valid source/
query binding, no malformed-input publication, and closed ownership/deadlines.
Numerical completion is reported separately: later workspace, width, deadline
or other limitations are legitimate outcomes, not automatic transport failures.
At128, the three-cause workspace veto is expected to remain; A rare may finish.

Reuse the unchanged original binding-verified independent reference bounds;
record zero new reference computation. Validate every newly published coordinate
against its entire reference interval and the original point-accuracy contract.
Too-wide references remain REFERENCE_UNRESOLVED. Candidate/reference interval
containment is reported separately from point-accuracy validation.

Keep the original B32 accuracy gap and finite-precision exponent/majorant proof
obligation explicitly OPEN. Do not use this repair's successful execution as a
proof. Preserve original FM36 outcomes and produce a clearly labelled combined
evidence view only where helpful. G2/G3 do not close merely because transport
is repaired. Deliver a clean local commit, incremental bundle, report, exact
tests/raw outcomes/ownership, plots/comparison table, one manifest and one
complete evidence archive for Field Marshal review. No push, merge or successor.
