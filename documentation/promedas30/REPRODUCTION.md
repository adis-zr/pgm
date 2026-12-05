# Round30 reproduction and immutable evidence

The source bundle is incremental from accepted main
`46379545caa7bcb6cd6fbff7fbb8b220008ea538` and includes the Round28/29 measurement
work plus this research round. It changes no file under `src/`. The candidate
is a source-checkout research entry point, not part of the installed public API.
Use the accompanying import prompt to create a review branch without moving main.

The delivery identity binds the final bundle, report, plots, curve CSV and raw
evidence archive. `ARTIFACTS.json` binds the archive back to the source tree.
The archive preserves original absolute paths in receipts and supplies a
relocation map; it never rewrites measured source identities or query records.

## Source qualification

The numerical experiment froze at `001068d`; the full regression rerun, including
the repaired D87 control, ran at `20802b5`. These source and test files remain
unchanged at delivery. Later audit and plot additions were replayed against the
qualified records. Exact commands and environment are under `flow30/results/`
and `flow30/full-qualification-final/qualification/` in the evidence archive.

Python 3.12.16 and the dependencies recorded in `DEPENDENCIES.json` were used.
The public native build needs the pinned Clang/GMP/MPFR paths from
`flow30/results/environment.json`; paths must be adapted on a different host.
Native setup happens before timed baseline runs. Historical controls also need
the previously recovered records specified by `PGM_RECORDS_ROOT`. Those large
historical input archives are not duplicated into this evidence package.

For focused source checks from the imported checkout:

```sh
export PYTHONPATH="$PGM30_REPO/src:$PGM30_REPO"
python -m pytest tests/test_promedas30_rare_causes.py tests/test_historical_checkpoint_control.py -q
```

The complete command is `sh tests/qualification/qualify.sh PYTHON BUILD_PYTHON
NEW_OUTPUT_DIRECTORY`, using the pinned environment above. Refuse optimized
Python exactly as the accepted public library requires. Do not quietly skip
missing historical inputs or native dependencies and call the result equivalent
to this round's qualification.

## Replay the saved evidence without running inference

Extract `PROMEDAS_R30_EVIDENCE.tar.xz` into an empty directory and let
`PGM30_EVIDENCE` name the directory containing `MANIFEST.json` and `flow30/`.
Set `PGM30_REPO` to the imported source checkout. Verify every SHA-256 and size
in `MANIFEST.json` before replay. Raw audits only read the saved evidence;
write their outputs outside the extracted archive.

```sh
export PYTHONPATH="$PGM30_REPO/src:$PGM30_REPO"
python -m research.promedas30.audit \
  "$PGM30_EVIDENCE/flow30/candidate-qualified" candidate-audit.json \
  --relocate-from /workspace/scratch/662f3b608041 --relocate-to "$PGM30_EVIDENCE"

python -m research.promedas30.audit_external \
  --directory "$PGM30_EVIDENCE/flow30/external-work" \
  --build "$PGM30_EVIDENCE/flow29/libdai-ir-v1" \
  --reference "$PGM30_EVIDENCE/flow30/references" --out external-audit.json \
  --relocate-from /workspace/scratch/662f3b608041 --relocate-to "$PGM30_EVIDENCE"

python -m research.promedas30.audit_baseline \
  --plain "$PGM30_EVIDENCE/flow30/baseline-plain-qualified" \
  --counted "$PGM30_EVIDENCE/flow30/baseline-counted-qualified" \
  --reference "$PGM30_EVIDENCE/flow30/references" --out baseline-audit.json \
  --relocate-from /workspace/scratch/662f3b608041 --relocate-to "$PGM30_EVIDENCE"
```

Expected audit results are PASS for 80 candidate pairs, 48 external pairs, and
12 plain plus 12 counted accepted-main attempts. PASS means their contracts,
numerical comparisons and recorded statuses replay correctly. It does not mean
every attempt completes or every counter is complete. The external/baseline
audits explicitly retain censored ledgers and inaccurate comparator answers.

To regenerate the five figures and 224-row CSV:

```sh
python -m research.promedas30.plots \
  --candidate "$PGM30_EVIDENCE/flow30/candidate-qualified" \
  --external "$PGM30_EVIDENCE/flow30/external-work" \
  --baseline "$PGM30_EVIDENCE/flow30/baseline-counted-qualified" \
  --diagnosis "$PGM30_EVIDENCE/flow30/results/DIAGNOSIS_QUALIFIED.json" \
  --prior-csv "$PGM30_EVIDENCE/flow29/deliverables/PROMEDAS_R29_CURVES.csv" \
  --out NEW_PLOT_DIRECTORY
```

Plot rendering may differ by Matplotlib/font version. Numerical CSV rows and
raw counters, not pixel identity, are the reproducibility target.

## Rerunning the mechanism

`python -m research.promedas30.panel NEW_PANEL` generates the frozen control
models and queries. `reference.py` makes independent references: exact signed
evaluation for the small controls and a separate exact-integer, hub-conditioned
bound for larger controls. It verifies the generated source before using its
specialized oracle. That oracle is evaluation-only; the research executor
recognizes original tables without model-name tests.

For a single source and explicit original-coordinate query file:

```sh
python -m research.promedas30.run MODEL.uai --queries QUERIES.json \
  --epsilon 1/200 --out result.json
```

`campaign.py` runs the full candidate schedule with owned plain/counted
processes. Its `--help` gives the original/synthetic inventories, old/new
reference roots, meter and output arguments. The observer binary is unchanged
from Round28; `measurement.py` only extends its entry allowlist to the research
command. Interpret whole-process VM totals, since the legacy phase classifier
does not separately classify this new research package.

`external.py` reuses the qualified Round29 libDAI JTREE/BP binaries and settings.
The archive includes their identities, binaries and license, counter catalog,
plain/count qualification records, raw attempts and ledgers. Rebuilding native
binaries requires the documented Round29 source/toolchain dependencies. VM
and IR are distinct units; neither counts opaque shared-library interiors as
physical instructions. Source/numeric/certificate costs and precision remain
separate in the report.

## Excluded and superseded observations

`baseline-work` and `baseline-plain` are excluded setup pilots without the pinned
compiler path; only directories ending `-qualified` enter the new comparison.
`full-qualification-qualified` preserves the first environment-correct run with
the D87 diagnostic-test failure. `full-qualification-final` is the repaired
green rerun. The earlier unconfigured setup log is also retained. No successful
rerun overwrites or relabels those earlier outcomes.

The frozen Round28/29 original-model CSV and Round28 reference results are
included for comparison. They are not new measurements. The earlier full
Round28/29 evidence archives remain the provenance for their entire campaigns.
This package contains the current round's raw evidence, not every historic
campaign or a second full git repository.
