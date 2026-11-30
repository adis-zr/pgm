# Query performance round9

Validity: **PASS**. Completeness: **PASS**. Statistical decision: **PASS**.

2748/2748 cells; 10037.328s charged. Production merge is not authorized by this report.

| Noninferiority comparison | Mean difference | Lower | Upper | Margin |
|---|---:|---:|---:|---:|
|all_marginal.completion|0.000000|-0.014186|0.014186|-0.02|
|all_marginal.coordinate_coverage|0.000105|-0.015928|0.016316|-0.02|
|all_marginal.complete_variable_coverage|-0.000186|-0.017140|0.016511|-0.02|
|all_marginal.time_utility|-0.000158|-0.022329|0.021948|-0.05|
|query.completion|0.066667|0.009147|0.122801|-0.02|
|query.coordinate_coverage|0.067144|0.009199|0.123640|-0.02|
|query.complete_variable_coverage|0.067140|0.009156|0.123669|-0.02|
|query.time_utility|0.024259|-0.019484|0.067885|-0.05|

| Proper-subset query benefit | Mean difference | One-sided lower | Point threshold |
|---|---:|---:|---:|
|completion|0.080000|0.020547|0.02|
|time_utility|0.028568|-0.015431|0.05|

| Cohort | Arm | Complete cells | Planned | Contracts complete every repeat |
|---|---|---:|---:|---:|
|aa|MAIN_A|40|64|5|
|aa|MAIN_B|40|64|5|
|all_marginal|LIBDAI_BP|122|122|61|
|all_marginal|LIBDAI_JT|62|122|31|
|all_marginal|MAIN_AUTOMATIC|416|488|52|
|all_marginal|PGM_AUTOMATIC|416|488|52|
|former_unseen|LIBDAI_BP|20|20|10|
|former_unseen|LIBDAI_JT|2|20|1|
|former_unseen|MAIN_AUTOMATIC|56|80|7|
|former_unseen|PGM_AUTOMATIC|56|80|7|
|query|LIBDAI_BP|120|120|60|
|query|LIBDAI_JT|58|120|29|
|query|MAIN_AUTOMATIC|330|480|41|
|query|PGM_AUTOMATIC|362|480|44|

Individual timed losses remain visible:

| Cohort | Lost coordinate instances | Lost distribution instances |
|---|---:|---:|
|all_marginal|143|18|
|query|58|13|
|former_unseen|0|0|
|aa|43|9|

A/A diagnostics do not alter any primary decision. Per-task95% intervals are descriptive and are intentionally wide at eight repetitions. Full-answer noncompletions are censored, not fast answers.

Limitations:

- All61 external models,60 query contracts and10 former holdouts are exposed. Repeated contracts are not independent new models. Primary inference concerns this fixed suite only.
- Hard certificate, geometry, risk, caller witness, inventory, source, native, input, deadline and cleanup checks are never relaxed. A PAC guarantee is not a runtime-completion probability.
- Eight noninferiority intervals share error at most0.03; the two alternative benefit lower bounds share error at most0.02. Material benefit requires a positive lower bound and a frozen material point estimate, not a lower bound exceeding the material threshold.
- Every timed completion, coordinate and complete-variable loss is retained descriptively. A/A and former-unseen performance never adjust primary gates, margins, repetitions or cell selection.
- The confidence bounds assume independent bounded paired observations and a stable target execution regime. Balanced randomized order and A/A diagnostics do not prove these assumptions.
- Failed full answers are censored at the contract; their normalized time utility is0. Actual early-refusal time does not earn a speedup. Nonanswer records do not supply observed full-answer times.
- LibDAI full-MAR work and output are charged before cropping. BP gives uncertified points; JT uses the inherited numerical comparison tolerance. Successful-only ratios are descriptive.
- Complete-variable coverage requires all original states, including for subset-state queries. Coordinates, distributions and full requests are distinct units.
- Statistical PASS is not automatic production promotion. Existing Mac qualification and historical frozen results remain separate and unchanged.
