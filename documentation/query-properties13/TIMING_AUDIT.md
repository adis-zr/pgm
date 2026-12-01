# Dense-stream timing audit

This is a read-only source audit of the frozen regression arms. It identifies a
known reduction in the candidate's available work window and checks whether the
dense PAC branch acquired additional numerical work. It does **not** causally
explain the observed lower streaming throughput, excuse observed publication
losses, or replace the paired results from both repetitions. No benchmark,
solver, test, build, or timing experiment was run for this audit. The only new
artifact is this note.

## Compared identities

The campaign's `regression/FREEZE.json` records these roots and commits:

| Arm | Frozen root under `repair13/` | Commit |
| --- | --- | --- |
| Main | `baseline-main` | `8effacbba4db06de5fc7314fec25067b2b32d274` |
| Held | `baseline-held` | `d1d6520aff5a3a7e59e799f3e0c7734f784df814` |
| Candidate | `candidate` | `870cf843b11f3f166366f0c9c2a863660cb374b0` |

The audit read the files in those frozen roots, rather than inferring equality
from the current development checkout. Full source trees differ. The equality
claims below apply only to the named source segments and files.

## Dense numerical branch

All three roots have identical UTF-8 source bytes for the following selections
from `src/pgm/algorithms/block/integrated.py`:

| Selection | SHA-256, identical in all three arms |
| --- | --- |
| `MBFloat` class, including `sample_batch` | `87f3fea660400ee9c6acca5acd5c326e8e4f35bd2a93be38c2261e6e69503786` |
| `Certificate` class | `2c7b6f648c2441b81e7f6261aa85d621cc9e8e5e0c74fef5178fde8dba861ffd` |
| `ZCertificate` class | `80be48c37e7aa43eb6806cd40f68e2a185026689126d2590dc3328a57f06b34c` |
| `recover_query_table_float` function | `2f1a142c4ad9f0a1b7dfbcb9181b1ddf372c6d203fe29147efa91c335df44ea2` |
| `numerical_widening` function | `a66f877042c0e5cbb33cbc0953c8426ba4dd5eb2a4d6ad20957eceab0f9f3aa4` |
| Dense query precomputation body, selector below | `20aa9a182db845c6cb7492ebc928cd1aa93a270cf29caae464e48e4b33a6e026` |
| Stream setup, sampling, checkpoint and finalization, selector below | `3918d1cb0ffb7da549f205cb68b95b48f5ed63e1bcbebded012c0f9d978e3760` |

The last segment includes the batch admission rule, `check_publish`, dense
response lookup/division, `cert.update_batch`, `zcert.update_batch`, final-check
reuse, publication validation and stream timing accumulation. In the candidate
it starts at line 1609. The dense precomputation selection starts at line 1542
and ends immediately before line 1563. These line numbers are navigation aids;
the selectors below define the hashes.

Two complete runtime files also match byte for byte:

| File | SHA-256, identical in all three arms |
| --- | --- |
| `src/pgm/backends/worker.py` | `ee0353cf79099f10c2759ada26d8c4401fe6a89b1b99d763edc49558595a427e` |
| `src/pgm/runtime/supervise.py` | `171af92ec4ae98bbf8c48f70765f4d39e7280cdeaf12a1a53c6c6fc14bdf55f8` |

The main-to-held algorithm delta adds optional bucket programs and diagnostics
to `SharedBlock` and `block_numerators_exact`. It changes neither the dense
sampling branch nor its certificate arithmetic. The candidate-to-held delta
adds bounded optional-program construction, exact-program memory accounting and
typed local-construction fallback. These changes also do not alter that dense
sampling branch. Initialization of the `program_bytes` diagnostic and additional
function definitions are outside the measured streaming loop; their source
presence is not a measured explanation of a throughput difference.

For the audited OD24 and BN15 first-repetition cells, the retained mechanism
records report dense recovery, zero shared blocks and no recorded executed
computation plans. The new shared/exact recovery tape code therefore does not
provide a per-draw explanation for those cells. Source equality does not by
itself establish equal runtime conditions, equal array contents, identical
draw counts, or identical timing-dependent publication checkpoints.

### Reproducing the source selections

This script only reads source and computes textual hashes. It imports no PGM
module and runs no inference. Set `base` to the directory containing the three
frozen roots, or restore the commits above into those directory names.

```python
import ast
import hashlib
from pathlib import Path

base = Path("/workspace/scratch/6b1241819ca8/repair13")
roots = {
    "main": base / "baseline-main",
    "held": base / "baseline-held",
    "candidate": base / "candidate",
}
names = (
    "MBFloat", "Certificate", "ZCertificate",
    "recover_query_table_float", "numerical_widening",
)
segments = {
    "dense_query_precomputation": (
        "        order_blocks = sorted",
        "            if tnow() >= cdead: window_to_shared",
    ),
    "dense_stream_setup_loop_finalization": (
        "        logU_capf =",
        "    except Deadline as e:\n        out['deadline_phase']",
    ),
}

for arm, root in roots.items():
    source = (root / "src/pgm/algorithms/block/integrated.py").read_text()
    nodes = {
        node.name: node for node in ast.parse(source).body
        if isinstance(node, (ast.FunctionDef, ast.ClassDef))
    }
    selections = {
        name: "\n".join(source.splitlines()[nodes[name].lineno - 1:nodes[name].end_lineno])
        for name in names
    }
    for name, (first, last) in segments.items():
        start = source.index(first)
        selections[name] = source[start:source.index(last, start)]
    for name, text in selections.items():
        print(arm, name, hashlib.sha256(text.encode()).hexdigest())
    for name in ("src/pgm/backends/worker.py", "src/pgm/runtime/supervise.py"):
        print(arm, name, hashlib.sha256((root / name).read_bytes()).hexdigest())
```

### Native identity context

The freeze manifest records the same native source and built-library hashes
for all three arms. Build-record JSON hashes can differ because those records
include arm-specific paths; the compiled library identities below match.

| Artifact | SHA-256 recorded for all three arms |
| --- | --- |
| `heatbath_native.c` | `af6ba910827dd126c47f8ed94eb6f58b43701c72c70596e2f2fac8c809fd08d4` |
| `cex_kernel.cpp` | `10a949a9b33c8494a0dfe4c4a4c044d6a0285fdd67af6380488f7b8fec5a25f8` |
| `stream_kernel.cpp` | `ede82d302c674b26a794afba0f4871967ba7b21c6632ed37481c24aeacb1f074` |
| Heatbath library | `44550994fa5f4c8c27b8b4e5018fdd0d6875e331d404c376197611ba96fca4f0` |
| CEX library | `d69d04275a5269cdbb34147e33ddfbe7d97d2563d7828c12579d2c49953b6ce9` |
| Stream library | `dbfbd070f60bb917287555a37f0547d1573f8f10d51fe2a5417290ed1a28fe13` |

These manifest identities are supporting provenance, not evidence that a
particular native kernel executed in a dense Python/NumPy block stream.

## Return-window ownership

The shared scheduling formula is
`publication_reserve(remaining) = min(0.15, max(0, remaining) / 10)` seconds.
It is a scheduling allowance, not a bound on operating-system or cleanup
latency. Actual terminal timestamps remain authoritative.

| Boundary | Code in candidate | Work after its child stops | Change versus both controls |
| --- | --- | --- | --- |
| CLI to API | `__main__.py:38`, `:42` | Prepare normal/late JSON, stage output, check deadline, commit file | Adds one reserve; removes the former CLI deep copy of all result rows |
| API to attempts | `switchboard.py:54` | Merge accepted rows, reconcile publication, remove temporary directory, assemble result and suppression inventory, final API timestamp | Existing reserve |
| Attempt to supervised worker | `runtime/attempts.py:206` | Reconcile owned processes, read receipt and candidate JSON, final cleanup, stderr extraction, terminal acceptance | Adds one reserve; preparation is charged from function entry |
| Block engine to worker return | `backends/block.py:29` | Engine output finalization/decoding, worker normalization, metadata and JSON staging, worker exit within its deadline | Existing reserve |

The worker has no separate generic reserve subtraction. It receives the
attempt's work deadline. The block adapter then supplies an earlier compute
deadline and that worker deadline as the engine's return deadline. The
supervisor receives the same absolute work-stop deadline as the worker;
`supervise.py:116` takes the earlier of that absolute bound and the relative
timeout plus grace. Passing both does not subtract the duration twice.

The parent attempt checks that the supervisor has terminated and its receipt
establishes empty ownership. It then reads and validates the staged candidate
and samples its own later return deadline. The supervisor's ownership cleanup
and the parent's receipt reconciliation are separate checks; there is only one
explicit attempt return reserve. No duplicated reserve for the same return
obligation was found in these paths. This is not a proof that each allowance is
optimal or sufficient.

The optional-attempt admission calculation in `switchboard.py:103` computes
`allowance - publication_reserve(allowance)` to forecast the child work window.
It does not subtract a further interval from the deadline passed to
`run_attempt`. The nonshrinking incumbent floor is an admission rule, not
another reserve. Likewise, the engine's measured batch-plus-check admission
rule uses the existing compute window; it does not create another owner
deadline. That rule is identical in all three arms.

For a long, first block attempt receiving all remaining API work time, all four
reserves saturate at 0.15 seconds. The controls reserve 0.30 seconds across the
API and block boundaries; the candidate reserves 0.60 seconds across the four
boundaries. The additional nominal 0.30 seconds is therefore a known shortening
of the work window, before considering actual startup, planning, return work
and checkpoint alignment. A fractional attempt allowance or a short request
changes that arithmetic. The harness's separate outer allowance is common to
the compared arms and is not an additional candidate-specific difference.

## Interpretation limits

The observed cells retain their checked answers through the public return
boundary; their publication losses arise before that boundary. The candidate
has less time available for numerical work. Both observations belong in the
results, even though the dense numerical code is unchanged.

The reported `draws_per_s` divides completed draws by measured stream time and
excludes certificate time and setup. Earlier return deadlines can reduce the
number of batches, but do not by themselves explain a lower measured rate
inside the byte-identical stream. A large observed batch time can also affect
the unchanged conservative next-batch admission rule. The preserved records do
not establish the cause of the rate differences, so this audit attributes them
neither to the compiler nor to ambient machine conditions.

The evidence supports a narrow conclusion: the shorter candidate work window
is known, and no added dense sampling/checkpoint numerical operation was found
in the compared source. It does not establish the fraction of any observed
loss caused by the shorter window. Final performance conclusions must use the
complete paired campaign, including both repetitions and all measured losses.
