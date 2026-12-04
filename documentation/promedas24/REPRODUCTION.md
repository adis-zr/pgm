# Reproduction and evidence

The code bundle is incremental from review 45dd69c. Import that parent and the
bundle without changing main. The report and EVIDENCE.json identify the final
bundle's tested source and the separate evidence ZIP. The ZIP contains original
model/evidence bytes, inventories, both full 936-cell comparisons, every raw
receipt and result, qualifications, startup probes, all latency diagnostics,
failed tracing attempts, scripts, and a per-member SHA-256 manifest. Virtualenvs,
full Git checkouts and native build caches are deliberately excluded.

The final comparison tested 7beab4f. Production src tree:
3df7dcaf227e959c14f43422a6bb41d20b78ea7b. Qualification3 at 2d0d0ff has the same
src tree; its clean wheel/parity/specialist checks and D2-D90 are retained.
Qualification4 reruns the final entire suite and the repaired D1, including
negative weight/draw/risk mutations. QUALIFICATION.json makes this composition
explicit and keeps the initial D1 failure and all earlier failures visible.

Use Python 3.12 with project dependencies and the GMP/MPFR/Clang native build
requirements. Prepare isolated main, parent-review and candidate checkouts.
Actual main is 8effacb; apply only prior/MAIN_CPU_RECEIPTS.patch to collect its
CPU receipts. The harness enforces that exact patch digest. Build native caches
separately with `python -m pgm.runtime.build --h4` before timed tests. Qualify
libDAI's existing executable; its identity and qualification are in
libdai-qualification/LIBDAI_QUALIFICATION.json. Maintain one numerical thread.

To rerun functional qualification, set PGM_BASELINE_ROOT, PGM_RECORDS_ROOT,
H4A_PACKET, CBI_COUNTEREXAMPLES and other declared recovered controls' fixtures
from the retained prior reproduction packet; their host paths are recorded in
results/environment.json. Run:

    bash tests/qualification/qualify.sh PYTHON BUILD_PYTHON NEW_SCRATCH

The historical fixtures are existing prior-round dependencies, not newly
invented substitutes. Missing fixtures must remain BLOCKED, never be waived.
The new test suite is tests/test_complete_plans24.py plus D1's negative controls.

The current benchmark entry point is benchmarks.external.promedas24. Rewrite
host paths in an inventory copy to family-inputs from the archive, preserving
model/evidence hashes, query coordinates, contracts and task order. Freeze a
new output folder using --panel all, --inventory, --main, --review, --candidate,
separate --main-cache/--review-cache/--candidate-cache, --libdai,
--libdai-qualification and --prior (prior/round20-external-inventory.json).
Then run its `run` action and analyze with:

    python -m benchmarks.external.analyze_promedas23 CAMPAIGN_DIRECTORY

All CLI arguments are visible in results/start_campaign2.py and paired2/FREEZE.json.
The explicit force_complete24 entry point excludes the competing planner while
preserving the same source binding, worker and publication contract. Never use
an unsuccessful forced route as the cheapest sufficient computation.

For an existing unpacked evidence tree, results/audit24.py paired2 rehashes
artifacts and audits cost sums, executed instructions and comparisons.
results/analyze_slow24.py preserves primary observations alongside the six fixed
alternating diagnostic repetitions. The profile and atexit scripts are
attribution experiments; their overhead and changed routes are recorded and
they cannot replace the unprofiled performance comparison.
