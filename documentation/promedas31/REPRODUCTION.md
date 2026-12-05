# Round31 reproduction and immutable evidence

The main-relative bundle starts at accepted main
`46379545caa7bcb6cd6fbff7fbb8b220008ea538` and contains the preceding measurement
rounds plus this research change. Nothing under `src/` changed. The new route
is a research entry point, not an installed public inference default.

The full regression suite ran at `03bc551410e39b39ac760e3621039c7b10a897c6`.
The automatic numerical campaign froze at `cad8ac8`; the forced campaign at
`7d20219`. The executor, planner, arithmetic and tests are identical at those
commits and at delivery. Later additions analyze, audit and document the saved
receipts. Their replay is included separately. These distinct identities are
preserved rather than labeling every measurement with the final documentation
commit.

## Replay the evidence

Extract `PROMEDAS_R31_EVIDENCE.tar.xz` into an empty directory. Let
`PGM31_EVIDENCE` name the extracted directory containing `MANIFEST.json` and
`flow31/`, and `PGM31_REPO` name the imported source checkout. Check all file
sizes and SHA-256 values in the manifest before running the replay.

```sh
export PYTHONPATH="$PGM31_REPO/src:$PGM31_REPO"
python -m research.promedas31.audit \
  "$PGM31_EVIDENCE/flow31/candidate-counted" automatic-audit.json \
  --relocate-from /workspace/scratch/662f3b608041 --relocate-to "$PGM31_EVIDENCE"
python -m research.promedas31.audit \
  "$PGM31_EVIDENCE/flow31/forced-findings" forced-audit.json \
  --relocate-from /workspace/scratch/662f3b608041 --relocate-to "$PGM31_EVIDENCE"

python -m research.promedas31.analysis \
  --current "$PGM31_EVIDENCE/flow31/candidate-counted" \
  --prior "$PGM31_EVIDENCE/flow30/candidate-qualified" \
  --forced "$PGM31_EVIDENCE/flow31/forced-findings" \
  --prior-csv "$PGM31_EVIDENCE/flow30/plots-delivery/PROMEDAS_R30_CURVES.csv" \
  --out NEW_ANALYSIS_DIRECTORY
python -m research.promedas31.plots \
  --analysis NEW_ANALYSIS_DIRECTORY --out NEW_PLOT_DIRECTORY
```

Expected audits cover 160 automatic executions and 80 forced-arm requests.
The forced requests include explicit pre-execution price refusals. An audit
PASS does not mean every request certifies. The automatic/forced comparison
also checks arithmetic equality for every route actually executed, and verifies
that the first published answer is preserved when a second route runs.

Five figures, a PDF, 304-row curve CSV and 80-row forced-choice CSV are generated.
Pixels may vary with fonts or Matplotlib; the numerical rows are the reproduction
target. Counter phases use the old classifier, which does not classify the new
research package. Interpret whole-process VM totals, not its phase labels.

The archive includes the preceding Round30 raw comparison evidence and portable
paths. Its external and accepted-main audit commands are in the accompanying
Round30 `REPRODUCTION.md`. Those comparisons are unchanged frozen observations,
not new timing trials. Refusals, incomplete counters and inaccurate BP points
are retained, not silently removed or assigned zero cost.

## Rerun the implementation

Python 3.12.16 and the dependencies in the archived environment were used.
For focused checks:

```sh
export PYTHONPATH="$PGM31_REPO/src:$PGM31_REPO"
python -m pytest tests/test_promedas30_rare_causes.py tests/test_promedas31_bounded_plan.py -q
python -m research.promedas31.run MODEL.uai --queries QUERIES.json \
  --epsilon 1/200 --seconds 120 --memory-mib 2048 --out result.json
```

`--force findings` exercises only the finding arm if its full price is admitted;
`--force rare` does the same for the retained-cause arm. Forcing never bypasses
the source/query, precision, work or memory checks.

`research.promedas31.campaign --help` supplies the paired/forced campaign
arguments. Its `--previous` is the frozen Round30 `FREEZE.json`. To rerun on a
different host, make a relocated launch inventory and explicitly bind its hash
to the original; do not rewrite the archived receipts. The same observer
binary is reused with an additional entry allowlist item for Round31. Its build
identities are in `flow31/meter/BUILD.json`.

Full qualification uses `sh tests/qualification/qualify.sh PYTHON BUILD_PYTHON
NEW_OUTPUT_DIRECTORY` with the pinned compiler/native environment in
`flow31/results/environment.json`. Historical controls need the recovered
private-record inputs named there, which are not all duplicated in this small
evidence archive. Missing dependencies are not equivalent to a passing run.
Full logs, wheel identity and relocation result are included under
`flow31/qualification/qualification/`.

The development real-model probe is preserved but excluded from final counts.
Automatic and forced raw campaigns, independent references and the full
qualification are the release evidence. The bundle import prompt publishes a
review branch only; it does not merge to main or change the public engine.
