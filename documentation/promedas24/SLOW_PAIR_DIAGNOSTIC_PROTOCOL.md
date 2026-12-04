# Attributing any final latency exceptions

Freeze before reading the second comparison's final results. The original
936 cells remain the acceptance evidence; follow-up runs cannot replace them.
A slow comparison means ratio >1.25 and difference >0.1 seconds. Compare both
baselines and the best completing forced route, without treating refusal as fast.

For every such comparison, decompose observed CPU and wall time into source
inspection/order search, process initialization, source parsing and validation,
execution, result checking and publication, and supervision/cleanup. Preserve
unattributed residual time. Compare executed instruction/work counts.

If a remaining loss cannot be attributed by those receipts, run six alternating
pairs at the unchanged source freeze, using the same contract, inputs, and
single-thread/cache setup. Include an import-only process before each pair when
startup is implicated. Record all repetitions; do not rerun until green or
replace the first observation. A disappearing threshold crossing alone does
not explain a loss. Require phase/work evidence and give the observed absolute
range alongside ratios. Persistent additional library work needs a general
repair, followed by the relevant regression and comparison checks. Unexplained
remaining losses keep bullet 2 open. These empirical ranges are not worst-case
hardware bounds or a general regret theorem.
