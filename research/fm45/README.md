# FM45 | Adaptive construction for guaranteed inference

Research only. Branch research/fm45-adaptive-construction extends approved FM44 a64b520760aff188a471ba4b3f1b6bbc9e43a6c8, with its evaluation freeze ed8d7f8722e64db8ecffb9014baa5a7237f8b177 intact. The last remote main observed during research was 6ced88069a6711e85c669f3410617273fdeb8629. Neither production nor tests outside research change. No publication, merge, FM43 closeout or acceptance is implied.

## Decisions for review

**The strongest result is replicated extension of the certified regime under the same resource contract.** A signed finite-alphabet bound expands what a regional sampler can prove. Exact conditional reduction preserves original-variable answers when a small boundary connects a large fringe to a dense core. Three-site regions solve interactions that defeated the singleton and pair policies. Complementary signed bounds on interaction weights help on other models. The work model is useful but partial. It does not solve the joint optimization problem. No learned construction or universal threshold is claimed.

| Requests | FM45 | FM44 | Public | Direct response |
|---|---:|---:|---:|---:|
| Historical in the frozen FM44 campaign | 54/57 | 48/57 | 23/57 | subset |
| New full requests | 36/41 | 9/41 | 11/41 | 5/41 |
| All new requests including scopes and seeds | 45/50 | 10/50 | 12/50 | 6/50 |
| Separate matched scale supplement | 18/30 | 6/30 | 0/30 | 0/30 |

The first two panels and the supplement have distinct denominators. The candidate preserves both prior historical completion sets. Comparators and individual performance vary. Grids_11, Grids_14, CSP_11 and Segmentation_11 pass by public continuation with 18.899 to 19.336 s left. Three historical failures remain, Hot64, Fstrong and FT90. The five new failures are QC64s200, QE64s75, QE64s200, Y64s200 and M60b90. Negative cases are retained with actual attempted time.

* [FREEZE.md](FREEZE.md) and [campaign45.py](campaign45.py) define the R1 inputs, contracts and comparisons. The engine and primary protocol were committed at 29959c941a8b32952db7310830c1adab163cd530 before the new cases were generated. The chosen design followed mechanism probes on other draws. Targeted held-out seeds are evidence on these families, with no claim of generality.
* [ladder45.py](ladder45.py) at 3b3779b86fd3e3f1f28dcd8791c14cfb65bea956 defines a separately committed, post-R1 supplement. Holding six base draws fixed, the same executable completed every tested scale through 0.70 and none at 0.75 or 0.80. FM44 completed all six at 0.50 only. Early calls shared hardware with supplemental reference generation. This is a replication of a coverage effect. Wall times are machine and load specific.
* [DUAL.md](DUAL.md) proves that even an unrestricted block fit cannot rescue nine of twelve failures under the frozen singleton signed criterion. The three remaining clique optima at 0.75 are tightly bracketed and small. The post-evaluation analysis grants no additional completions. Next test whether an improved second-order treatment or different representation can overcome the measured barrier at affordable cost.
* [WORK.md](WORK.md) derives the work relationship, guarantees and limitations. [EXAMPLE.md](EXAMPLE.md) walks through joint query recovery. [BOCHNER.md](BOCHNER.md), [OSC.md](OSC.md) and [COLOR.md](COLOR.md) derive or adapt the gap bounds. The original [FM44 theory](../fm44/THEORY.md) gives the visit chain, harmonic inference, arithmetic envelope and deterministic cover contraction. The numerical checks assume strict IEEE binary64, MPFR and ideal random execution bits. Seeded experiments cannot validate a one-in-a-million probability.

## First run

Run in the checkout root. Use Python 3.12 with NumPy, gmpy2, SciPy, psutil and pytest. The PDF and figures additionally use pandas, Matplotlib, ReportLab and Pillow. Use a Linux C++17 compiler with ordinary IEEE arithmetic. The original split build uses the local CPU instruction set.

~~~bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH="$PWD/src:$PWD:$PWD/research/fm44:$PWD/research/fm45"
F=research/fm45
make -C "$F" CXX=g++
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p no:cacheprovider "$F" research/fm44/test_fm44.py
python "$F/oracle45.py" --self-test
python "$F/engine.py" ../e45/inputs/H64.uai --variables all --budget 19.5 --seed 4001 --epsilon 1/200 --delta 1/1000000 --witness ../sample-witness.npz --output ../sample-result.json
python "$F/replay45.py" ../e45/inputs/H64.uai ../sample-result.json ../sample-witness.npz
~~~

The last command is for a complete sampled result. Use a process-tree supervisor for hard limits. Single CLI runs have only internal budget checks. No candidate-specific binary is needed to replay the stored proof algebra. Trusted archived exact fractions can be large. Only enable unrestricted integer parsing on trusted data.

## Verify the evidence

Place e45, ladder45, dual45 and weak45 beside the checkout. Use a copy if preserving every archived byte. The analysis scripts recreate tables and audit receipts. The supplied restore script compares a separate copy to the originals.

~~~bash
export PYTHONINTMAXSTRDIGITS=0
for R in ../e45 ../ladder45; do
  python "$F/assess45.py" "$R"
  python "$F/summarize45.py" "$R" > "$R/summary.json"
done
python "$F/path45.py" ../e45 > ../path-reproduction.json
python "$F/dual45.py" ../ladder45 ../dual45 verify
python "$F/primal45.py" ../ladder45 ../dual45 verify
python "$F/figures45.py" ../e45 ../ladder45
python "$F/report45.py" ../e45 ../report-reproduction.pdf
~~~

For each scheduled attempt, the logs directory records the command, contract, measured process cost, output and witness hashes. Raw JSON retains per-plan diagnostics, including discarded fits, pilot work, selection and publication. All 381 primary jobs and 120 supplementary jobs are retained. The 125 completed sampled records including controls have algebraic replay, given their statistics. This includes 89 automatic FM45 trajectories. Eight FM45 paths also have seeded execution checks with the same kernel. Public continuation retains the public request and answer record. The report is a dated interpretation of this dataset. Plot inputs come from the measurements.

The primary audit first used 15 historical and eight fresh exact reference models. Reused FB30 includes the FM44 post-run supplement. Four new post-run references, S48 and W44/48/52, bring the total to 27 models. The latter three use separately supplied GMP code in weak45. Two-direction exact partition checks are included there. S48 uses the unchanged FM41 GMP oracle via research/fm44/large_truth.py with the extended build. The initial audit and final audit compare the same raw benchmark receipts. A total of 36 automatic historical or fresh calls have exact references, with 2,567 covered coordinates. Large generic benchmarks have no exact reference.

## Repeat the timing experiments

Use fresh sibling directories. Initialize the public engine's native cache as in [FM44](../fm44/README.md), with a suitable Clang toolchain and the same accepted source. Check the cache manifest against the supplied FM44 native provenance. Restore the archived libDAI adapter executable with python research/fm44/external.py --restore if absent. The wrapper checks the binary hash. Its points are empirical.

~~~bash
unset PYTHONINTMAXSTRDIGITS
python "$F/campaign45.py" ../trial45 prepare > ../trial45-schedule.txt
mv ../trial45-schedule.txt ../trial45/schedule.sha
python "$F/campaign45.py" ../trial45 run
python "$F/campaign45.py" ../trial45 refs
python "$F/ladder45.py" ../series45 > ../series45-schedule.txt
mv ../series45-schedule.txt ../series45/schedule.sha
python "$F/campaign45.py" ../series45 run
~~~

The original folders were named e45 and ladder45. Regeneration elsewhere changes the paths within manifests. The model and evidence hashes must still match. To score the new trial, copy the historical exposed-schedule.json, fresh-schedule.json and baseline.csv into its root, and the historical and optional supplementary reference files into its refs directory. The eight prespecified references are recomputed by the refs command. Each schedule hash is the last whitespace-delimited field of the respective prepare output, which must be saved as schedule.sha in the new root before running assess45.py. Use the same worker count and thread settings for timing comparisons.

This is a separate CLI with a restricted source reader. It is not a production fallback for arbitrary models. The controller can miss a useful partition, overrun a planning estimate, return a wide result or exhaust its time. Other open tasks include pricing the cost of additional search, hard interruption, independent randomness and arithmetic review, prospective safety of handoff, wider regression and platform checks.

