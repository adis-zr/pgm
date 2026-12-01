# Preserve completed forecasts when optional query pricing expires

The archived round11 `Pedigree_13--single2` repeat 2 lost its native route when
`query forecast shared reverse closure` exhausted the scout allowance. The
full physical order and its full-work estimate were already complete. Losing
them made optional query pricing a new failure point before execution.

`_forecast_heap` now treats the post-order query discount as a transaction.
Only a typed `DEADLINE` or `MEMORY` refusal in that transaction returns the
completed full-work forecast, with a bounded `query_discount_refusal` trace.
An incomplete discount never publishes query identity, reverse cost or closure
metadata. Successful discounting is unchanged, including full forward work
and full physical memory pricing.

An incomplete physical order still refuses. Invalid dependency plans and
non-resource errors still propagate. The native caller must admit the retained
full price against the actual request deadline and memory limit; local scout
expiry does not extend that deadline. This changes scheduling availability,
not numerical values, support semantics, rank, priors or certificate rules.

`tests/test_query_properties13_forecast.py` places deterministic faults before
order completion and throughout optional discounting, checks memory accounting,
checks successful discounts on two branches with a shared root, and proves that
a local expiry can retain a plan while a genuine request expiry still prevents
numerical execution. These controls establish the causal mechanism; measured
regression and dense-graph results must be reported separately.
