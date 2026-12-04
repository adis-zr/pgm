# Round 24 first-run finding: exploration must spend avoidable cost

The first frozen implementation prices complete routes, but gives optional
native planning one quarter of the signed route's *total* remaining forecast.
Startup, source parsing and publication are payable by both routes. Spending
those common costs on search cannot save them. For Promedus_12 all, the signed
route forecast has only 24.68 ms of route-specific work, but search spent
65.51 ms; automatic took 467.55 ms versus forced signed 356.44 ms. This is a
general cost-ownership error, not a model-specific exception.

Amendment: search may spend at most one quarter of avoidable signed construction,
normalization and recovery, capped by its existing limit and by time remaining
after reserving the complete signed route. A signed route that fails memory or
full-cost affordability cannot be called the reserved beneficiary; retain the
legacy physical-planning opportunity in that case. Coefficients and the one
quarter fraction remain unchanged. Counts distinguish a comparison of two
priced routes from admission of the only constructed affordable plan.

Retain the entire first comparison. Add controls that increasing common costs
cannot increase exploration, and an unaffordable signed route cannot suppress
an affordable native plan. Preserve the previously efficient forest path.
Run the affected tests, full regression and a new frozen paired comparison.
