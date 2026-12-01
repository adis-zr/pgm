# First usable physical forecast after exact reduction

This change implements the prospective amendment in
[FOLLOWUP_PROTOCOL.md](FOLLOWUP_PROTOCOL.md). It does not replace or reinterpret
the first frozen campaign's Pedigree_13/single2 loss.

The native adapter previously gave exact support reduction and its subsequent
physical forecast the same local scout deadline. A complete reduction could
therefore finish without leaving enough scout time to price even its first
native plan, despite time remaining in the structural attempt.

After a complete nontrivial reduction, the adapter now rechecks the current
incumbent using the existing physical-work and memory admission predicate. An
admitted incumbent keeps the original local deadline for an optional improved
forecast. With no currently admitted incumbent, the first reduced forecast uses
the existing absolute structural-attempt deadline. The entry-time admission flag
remains in the trace; the forecast records its current admission decision, mode,
deadline and RSS headroom separately. The native adapter revision becomes
`admitted-native-contraction-query-4`.

The reduction itself retains its original local deadline. No incomplete reduction
or physical order is accepted, and failed partial forecasts are not retried.
Forecast memory is still priced from a fresh `core.rss_bytes()` reading (the
existing peak-RSS contract), covering the retained source, reduced model and
decoder. Rejected representations are released before an
incumbent executes. A completed forecast must still pass native admission after
construction and after optional order refinement; the unchanged executor checks
its own host-memory budget, absolute deadline, arithmetic and output enclosure.

The exact reduction's positive scalar and decoder preserve the original model's
marginals. Nonempty reduced support alone establishes no positive-mass witness.
Existing execution, original-query lifting, output verification and publication
guards remain authoritative. No calibration rate, resource ceiling, numerical
kernel, risk allocation or query semantics changes.

The new controls use real support reduction and physical-forecast deadline/memory
polls under controlled clocks. They distinguish an absent incumbent, a currently
admitted incumbent, an incumbent that became unaffordable, incomplete reduction,
global expiry, insufficient headroom and execution-inadmissible complete plans.
They also check original-query lifting against a tiny exact oracle, post-refinement
readmission, propagation of checked native refusal, and release of rejected
representations before identity execution. Their native call is an explicit
oracle/refusal substitute; existing native qualification remains required.

Allowing this first forecast more time can reduce time available to source-DAG
fallback or later portfolio choices. The repair makes no per-case timing or
publication-preservation promise. The complete separately declared follow-up
campaign evaluates that scheduling tradeoff together with inversion retirement.
