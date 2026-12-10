# FM44 | Pearl meets Hinton

Research delivery for Field Marshal review, 10 December 2026. The parent is `6ced88069a6711e85c669f3410617273fdeb8629`, also observed on live main before and after the work. The evaluation freeze is `ed8d7f8722e64db8ecffb9014baa5a7237f8b177`. Only files beneath `research/fm44` changed. There is no FM43 dependency, release integration or merge.

**Finding.** One can optimize the representation used to prove a mixing rate while preserving the original probability law. In this experiment that made broad questions answerable on dense cyclic four-state models where the accepted response method still gave wide intervals. An independent deterministic implementation of the same conditional-expectation identity also reduced cold wall time by more than 30× on three prespecified strong binary tests.

Read [the construction, proofs, counterexamples and sources](THEORY.md), [the original freeze](FREEZE.md), [the matched-trajectory comparison](same_path.md), [accepted arms](baseline_notes.md) and [libDAI protocol](external_notes.md). The evidence ZIP contains the dated report and plots, the complete experiment and an incremental Git bundle.

## Interpretation

Every algorithm must account for the distribution of the conditioning variables. Both FM44 routes compute conditional state probabilities in original coordinates. In one, integrating the conditioning law amounts to a tiled sum. In the other, an untrusted optimizer proposes a reparameterization and a separate check proves a sufficient mixing rate. A new finite-checkpoint bound uses the actual conditional responses. The selector is a limited structural rule. There is no learned model or reuse between requests.

| Primary calls | FM44 | Public main | Gained | Lost |
|---|---:|---:|---:|---:|
| Exposed | 25/31 | 19/31 | 10 | 4 |
| Fresh | 23/26 | 4/26 | 19 | 0 |
| All | 48/57 | 23/57 | 29 | 4 |
| First of each model and scope | 42/51 | 22/51 | 24 | 4 |
| Fresh first only | 20/23 | 4/23 | 16 | 0 |

This is a deliberately selected panel of 38 models with 13 extra focused queries and six repetitions. Four exposed or fresh 64-variable, four-state graphs at coupling scale 0.5 supplied eight ALL calls across two streams. FM44 completed 8/8 with maximum radius 0.004791 or less, spending 2.735–3.699 seconds rounded to milliseconds. Public main and the independently run full-allowance response arm each completed 0/8. At 128 variables the fresh clique took 15.66 s and the exposed clique took 17.26 s. The fresh 0.55 clique crossed from a negative initial fit margin to +0.01505 and finished in 17.42 s. The two scale-2 controls refused. The scale is the generator parameter before mean-degree normalization.

Three observations help distinguish the effects.

1. On the five matched full queries, the unfitted geometry completed only E64. A scalar per site completed four. Full blocks completed all five and ran faster on each of the four common completions. A single shift also completed all five. Six shifts have no demonstrated necessity here.
2. The later fixed-path analysis reproduced all 13,312 saved accumulator entries on four paths. With identical samples, mixing bound, checkpoints and total observation risk, FM44 reduced worst half-width 30.5–37.9% relative to the earlier response-only formula with the full allowance. The FM44 stopping counts were selected by FM44. These widths do not imply a time ratio.
3. On fresh ternary models with evidence, joint updates of strongly coupled pairs succeeded at 60 and 90 variables when residual interactions were weak. Forced singleton updates failed. Doubling relative cross-edge variation made both joint runs refuse. The remaining interaction geometry matters even after capturing the largest pairwise effects.

| Full first call | FM44 s | Fastest completed accepted s | Ratio | Reference |
|---|---:|---:|---:|---|
| FM41 B24 | 0.313 | 9.721 support | 31.1× | GMP |
| FM41 O24 with odd cycle | 0.301 | 10.263 auto | 34.1× | GMP |
| Fresh FB24 | 0.296 | 16.723 support | 56.5× | GMP |
| Exposed UAI DBN_11 | 0.107 | 1.100 auto | 10.3× | Integer cover |

All seven signed calls with 52–60 variables completed while public main refused. A 30-bit cover still means a billion assignments. The split exchanges memory for regular arithmetic and cheaper recovery. The fresh rectangular graph FHub took 0.096 s by summation and 0.326 s by forced probabilistic inference. On the fresh 64-variable clique, focusing on four sites reduced 2.86 s to 1.54 s by limiting measurement and risk allocation, while all sites still had to mix.

Public main won alone on Grids_11, Grids_14, CSP_11 and Segmentation_11. The proposed Gram factors exceeded a numerical guard. These fit failures leave the true mixing rates unknown. Ten public calls contained a quotient attempt with `BACKEND_EXIT` and supervisor reason `TIMEOUT_KILL`. All outcomes stand. The direct response arm is a separate comparator to isolate response capability. libDAI BP_FAST converged on 13 of 14 original reference models and exceeded 0.005 on eight of those. Its points and the numerical junction-tree outputs carry no publication guarantee here.

## Scope of the guarantee

- Strictly positive rational UAI MARKOV tables of arity at most two. Adjacent `.evid` file. Ask for all states of each requested unobserved variable. Inputs with structural zeros, general event ratios, higher arity and arbitrary posterior evidence requests need separate treatment. Limits in `geometry.py` and `split.py` are experimental admission checks.
- Absolute tolerance 1/200 for each coordinate. Dense calls allow total request risk 1/1,000,000 with 19.5 s inner, 20 s outer. Signed binary and DBN_11 demand zero risk with 20 s inner, 22 s outer. Both have 3 GiB. Each comparison uses its own matched contract. Repeated calls are separate requests. No campaign-wide failure probability is claimed.
- The theorem bounds erroneous publication under ideal independent bits and stated numerical assumptions. Fixed `mt19937_64` seeds are reproducible substitutes. Exact conditional algebra, directed log enclosures and replay under strict arithmetic do not empirically verify a rare event. No exact truth is available for the large generic cliques. One-time compilation, independent references and replay are outside the inference clock. Measured wall includes interpreter startup, construction, computation, witness output, serialization and exit. Memory uses process-tree sampling plus available high-water marks. CPU lanes ran concurrently on a shared host.
- The 14 original exact models cover 1,430 primary FM44 coordinate instances. A separate eight-way integer calculation later checked all 120 FB30 coordinates. In total all 21 deterministic completions (1,472 coordinates) and three small probabilistic completions (78 coordinates) passed. The largest deterministic point error was below 4.54 × 10⁻¹³. Each of 39 completed probabilistic records including ablations passed independent algebraic replay from recorded statistics. No replay authenticates the source of randomness.
- `assess.py` checks endpoint distance, inventory, individual bounds, simplex-feasible boxes and FM44 point normalization. The public contract allows coordinate-wise estimates whose intervals admit a simplex point. Requiring its points to sum exactly to one would incorrectly reject accepted outputs. The original 14-reference score is kept separate from the FB30 validation.

## Build and run

Use Linux x86-64, Python 3.12, g++ 14, Make and GMP development headers. For public comparisons install Clang 19 as well. Run from the repository root in a clean virtual environment. See the recorded environment in the ZIP. The recorded FM44 kernels used g++, independently of the Clang setting used by accepted native code.

```bash
export PYTHONPATH="$PWD/src:$PWD" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m pip install numpy==2.3.5 scipy==1.17.0 gmpy2==2.3.2 psutil==7.2.2 pytest==9.2.0
F=research/fm44
make -C "$F" CXX=g++
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p no:cacheprovider "$F/test_fm44.py"
python "$F/solve.py" documentation/difficulty41/fixtures/B24-P3-K8.uai --delta 0 --budget 20 --output ../binary.json
python "$F/panel.py" fresh ../example/inputs
python "$F/solve.py" ../example/inputs/FC64.uai --seed 1797048476 --witness ../example/gram.npz --output ../example/result.json
python "$F/replay.py" ../example/inputs/FC64.uai ../example/result.json ../example/gram.npz
```

`--variables 0,16,32,48` requests four variables. Use `--route pac`, `--gauge identity`, `--gauge scalar`, `--regions single` and `--bets unit` for individual ablations. Inspect `complete`, `published`, `points`, `boxes` and `scale`. The CLI is a research kernel. Use the campaign owner to enforce outer time and memory.

## Verify the recorded results

Extract the ZIP into a directory containing the checkout as a sibling of `evidence`, `same_path` and `supplement60`. Follow START_HERE.md for bundle restoration and manifest verification first. The next commands write derived files to copies, preserving the original archive. Run from the checkout.

```bash
F=research/fm44
cp -R ../evidence ../verify
cp -R ../supplement60 ../verify60
python "$F/assess.py" ../verify
python "$F/summarize.py" ../verify > ../verify/paired.json
cmp ../evidence/paired.json ../verify/paired.json
python "$F/supplement60_check.py" ../verify60 ../evidence
timeout 150 python "$F/same_path.py" ../evidence ../verify-paths
```

Check `issues` in `audit.json` as well as exit status. Each scheduled trial has a receipt in `logs`, the full wrapper output in `raw` and a witness in `gram` when applicable. The schedule and both input manifests identify the requested states and source bytes. Generated inputs are included. The accepted checkout supplies the UAI and FM41 originals. Each native executable is identified by hash. The PDF uses the dated observations in its text and tables. Figures regenerate from the CSV and raw trajectories.

```bash
python -m pip install pandas matplotlib reportlab Pillow
python "$F/figures.py" ../verify
python "$F/report.py" ../verify ../dated-report.pdf
```

## Fresh process reproduction

Use an empty output directory. Never overwrite scored jobs with later timing attempts. The measured run used the concurrent affinities in `../evidence/lanes.sh`. The commands below run sequentially on one permitted CPU. Different hardware and load will change deadline behavior. Substitute another permitted core as needed. The archived libDAI executable is pinned for Linux x86-64. See external_notes.md for a source build.

```bash
export CC="$(command -v clang-19)" CXX="$(command -v clang++-19)"
export PGM_NATIVE_CACHE="$PWD/../repro-native" PGM_LIBDAI="$PWD/../repro-dai/libdai_mar"
python -m pgm.build
python "$F/external.py" --restore
python benchmarks/external/comparators/libdai/qualify.py ../repro-dai/qualification
python "$F/external_check.py"
D=../rerun
CORE=$(python -c 'import os;print(min(os.sched_getaffinity(0)))')
for part in exposed fresh
do
    python "$F/panel.py" "$part" "$D/inputs"
    python "$F/campaign.py" "$D" "$part" list
    python "$F/campaign.py" "$D" "$part" all --core "$CORE"
done
bash "$F/references.sh" "$D"
python "$F/assess.py" "$D"
python "$F/summarize.py" "$D" > "$D/paired.json"
```

For a shorter separate run, replace `all --core "$CORE"` on the fresh panel with `all --core "$CORE" --only FC64-A-0-new,FC64-A-0-auto,FC64-A-0-response`. Use `assess.py "$D" --partial` after making both inventories for incomplete campaigns. That option skips full replay. The original `refs.sh` documents one lane only. The consolidated script above rebuilds all 14 original references. To reproduce the post-trial FB30 check on the original inputs use a separate eight-core job.

```bash
S=../new60
python "$F/supplement60.py" build "$S"
timeout 30 python "$F/supplement60.py" solve "$S" documentation/difficulty41/fixtures/B20-P3-K8.uai --control ../evidence/refs/B20.json
timeout 300 python "$F/supplement60.py" solve "$S" ../evidence/inputs/FB30.uai
python "$F/supplement60_check.py" "$S" ../evidence
```

## Next decision

Keep both as optional planning actions. Charge fit, burn, proof, query recovery and finalization before choosing them. Preserve the established continuation and protect a feasible fallback. Then ask whether assigning regions by **predicted work to a checked radius** can bring stronger interactions into reach. Compare against greedy matching, scalar fitting and the current public plan on new inputs, including the four losses as exposed controls. Audit random-bit generation, arithmetic, interruption behavior, peak memory and publication before release qualification. The current evidence supports a research trial only.
