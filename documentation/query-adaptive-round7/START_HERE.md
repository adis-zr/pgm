# Query-adaptive round 7

**Research result: supported query mechanism. Integration: HOLD.**

The implementation removes unused marginal recovery from the certified binary
bipartite stream and lets its automatic forecast price the retained arithmetic.
Four contracts on exposed DBN_16 become confirmed completions. Full-suite
completion coverage is preserved, but partial certified outputs regress;
qualification does not waive that frozen gate.

Read in this order:

1. [REPORT.md](REPORT.md): results, regression hold, libDAI comparison,
   generalization limits, qualification failures and accounting disclosures.
2. [THEORY.md](THEORY.md): identities, certificate-preserving projection proof,
   exact native operation counts, admission rule, limits and prior work.
3. [REGRESSION_AUDIT.md](REGRESSION_AUDIT.md),
   [QUERY_RESULT_AUDIT.md](QUERY_RESULT_AUDIT.md), and
   [MECHANISM_AUDIT.md](MECHANISM_AUDIT.md): independent interpretation checks.
4. [RESULTS_SUMMARY.json](RESULTS_SUMMARY.json),
   [QUALIFICATION_FINAL.json](QUALIFICATION_FINAL.json), and
   [CHANGE_MANIFEST.json](CHANGE_MANIFEST.json): machine-readable identities.
5. [CLAUDE_HANDOFF.md](CLAUDE_HANDOFF.md): isolated import, replay and Mac
   qualification. No merge or push is authorized by this packet.

The frozen experiment is in `benchmarks/external/QUERY_PROJECTION7_PLAN.md`
and `.json`; its input binding and held-out selection manifests are alongside
it. Production commit is `c85b1dd4a85234b27d5136956b4a7dd6779e45af`;
the scored source/harness commit is
`65da3e1779d52890d552f5e55b94da3f8048e8d6`.

The outer packet's `IDENTITY.json` binds the exact delivery tip and all packet
files. Its incremental Git bundle requires the published prerequisite
`b26959890dcf75c1fa72f822d31482655d4dad39`. `VERIFY_PACKET.py` authenticates
the outer members and every evidence ZIP member before optional extraction:

```sh
python VERIFY_PACKET.py --extract-evidence /absolute/new-evidence-directory
```

The evidence directories are `runs/all_marginal`, `runs/query`, and
`runs/unseen`. Each contains frozen identities, every raw cell/launch/receipt,
executed native artifacts, and all four analysis outputs. The interactive
`QUERY_ADAPTIVE7_DASHBOARD.html` is an offline descriptive view, not a
replacement for raw records. It distinguishes certified PGM answers from
libDAI point outputs and exposes actual producers separately from dispatch.

Archive replay uses the committed helper from a restored source checkout and
outputs to a fresh directory outside both code and evidence. Exit 1 with
`replay_ok: true` faithfully reproduces a scientific/release HOLD; exit 2 is a
replay mismatch. A faithful replay is not a new performance benchmark.

Main and remote refs were not changed. This review packet makes no claim that
dense generic cyclic inference has been solved or that libDAI speed dominance
has been established.
