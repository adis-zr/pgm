# Reproducing and updating the baseline

Use the evidence archive's original and derived inventories and inputs. The
benchmark is exposed, not a new holdout. Preserve the initial plot and every
prior accepted curve when adding a new candidate. Pin runtime source, Python,
meter source/binary, native kernels, input/evidence bytes and query inventories.

The meter is optional benchmark tooling, built separately from the library and
excluded from the supported wheel. It requires CPython 3.12 development headers
and a C++17 compiler. The library's own dependencies/native setup remain as
documented in the repository. Plot reproduction additionally uses matplotlib.
The meter does not run in ordinary `pgm` requests or full regression tests.

Example workflow (use absolute paths for the placeholders):

```sh
python -m benchmarks.work.relocate ORIGINAL_INVENTORY.json EXTRACTED_INPUTS relocated.json
python -m benchmarks.work.build METER_DIRECTORY
python -m benchmarks.external.promedas28 run --inventory relocated.json --out NEW_RUN_DIRECTORY --root PINNED_CHECKOUT --cache PREBUILT_NATIVE_CACHE --meter METER_DIRECTORY --arms AUTO,BLOCK --budget 60
python -m benchmarks.work.analyze NEW_RUN_DIRECTORY
```

Build/warm the compiled native kernels before the panel using the recorded
compiler environment; every inference request still starts fresh processes and
shares no inference state with another request. Never silently rebuild a kernel
under a different compiler inside a timed/counting cell.

For the unmetered control, omit `--meter`, retaining the same allowance and
inputs. `--ladder short` selects 1/8/all queries for independent confirmation.
Run the derived inventory with the same command. Force native contraction using
`--arms STRUCTURAL`. The controlled generators are in
`benchmarks/work/derive_panel.py`; hashes, not outcomes, choose the four contrast
models. The operation observer contains no benchmark-name branches.

`WORK.json` and `WORK.csv` contain the raw plot values and accounting status.
`FREEZE.json`, each launch, public result, process ledger and supervisor receipt
remain the source evidence. `analyze.py --compare REFERENCE_RUN --out REPORT`
checks coordinate preservation, interval consistency, route matches and executed
signed-plan identity. A successful result with an incomplete process ledger is
not eligible for a total-work point.

`benchmarks.work.plots` produces PNG, SVG and PDF figures from audited rows.
Inputs are `--baseline`, `--candidate`, `--derived`, `--native` run directories
and `--out` for figures. `all_models.pdf` retains every original case. Incomplete
points are marked rather than drawn as zero work. Numeric source CSV/JSON files
are authoritative; figures must not invent or smooth unobserved points.

Run `benchmarks.work.paired` with both source roots/caches for alternating-order
7.5-second CLI / 8-second outer preservation checks. Run the repository's normal
`tests/qualification/qualify.sh` for the full suite, historical controls, parity
and installed-wheel checks. Historical controls retain their documented external
record dependencies. The libDAI comparison is contextual: it compares returned
points against certified intervals and reports no operation-equivalence score.

This round's accepted and candidate runtime trees are identical. Full measured
baseline observations therefore also describe the candidate implementation;
independent candidate 1/8/all observations are visibly marked as confirmations.
Future runtime changes require a new candidate curve, with the original baseline
retained, measured using the same definition. A changed work-unit definition
requires regenerated reference curves, not a comparison of unlike counts.
