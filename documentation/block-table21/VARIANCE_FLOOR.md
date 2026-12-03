# A limitation on proposal improvement, and a fallible cost decision

The first frozen campaign reproduced a completion loss on fs-07's small query
in both repetitions. Its table ladder traversed all eight caps. At cap 16,384,
the observed mean bounded weight was already 0.993 and the hardest residual
variance was about 0.248. Larger tables kept these quantities near 1 and 1/4,
while construction consumed 3.7--3.9 seconds. This is a cost-model defect:
construction being cheaper than all remaining sampling does not imply that a
new proposal has enough improvable work to pay for construction.

For a normalized target p, fixed bounded response f, mu = E_p f and any proposal
q whose support contains p's support, Cauchy--Schwarz gives

    E_q[(p/q)^2 (f-mu)^2] >= (E_p |f-mu|)^2.

Indeed apply the inequality to (p/q)|f-mu| and 1 under q. Equality is attained
by q proportional to p|f-mu| where the residual is nonzero (or approached by a
full-support mixture when zero residual states need positive proposal mass).
For a balanced indicator and q=p the residual second moment is already 1/4;
changing only the importance proposal cannot improve that population quantity.
For multiple coordinates, the largest coordinate floor remains a lower bound;
one proposal need not attain every coordinate's optimum simultaneously.

The implementation estimates the absolute deviation with the current weighted
pilot and current mean estimate. It prices a fresh future certificate under
that estimated ideal variance, ideal normalizer-to-cap ratio one, zero numerical
error, and the current measured draw/check cost. Both alternatives share the
current certificate's measured work factor: the ratio of its width-based target
to the moment-formula target, floored at one. Otherwise the comparison can invent
a gain for an unchanged sampling law by comparing two different cost formulas.
The first repair replay exposed precisely that defect; its raw results remain
retained. This calibration is still a fallible forecast, not a theorem about
future certificate widths. If construction plus preparation
plus this optimistic sampling forecast does not beat continuing, the shared
planner vetoes the experiment. An unsplit next table is exempt because it may
finish through exact recovery without sampling. Unknown pilot quantities do
not cause a veto. No new confidence allocation or sample reuse is introduced.

The subsequent forced-arm comparison found a 19.95--25.50x tight-accuracy loss:
the veto correctly ruled out a better sampling proposal but hid a later unsplit
table that could eliminate sampling. Before accepting that veto, the planner
now inspects later caps for a fully inventoried exact opportunity. At most one
future program is retained. For separator-only queries without an additional
crosscheck, it inventories forward work, full reverse work, separator recovery,
live memory (including retained responses and fallback forward tables) and
measured preparation. It can select that later table directly, leaving skipped
confidence slots unused. Numerical success and seconds remain forecasts.

Interior exact recovery and additional crosscheck work are not fully inventoried
by this local selector yet. Such exact opportunities remain unknown, not free;
the established ordinary ladder can still reach them. This is an explicit scope
limit, not a claim that all exact-versus-sampling choices are now optimized.

Deterministic-only requests use the same table planner, with sampling disallowed.
It filters split programs before numerical construction and selects the smallest
admitted unsplit program. A control instruments construction and makes any sample
draw fail, checking both the physical cap and exact symmetric marginals. Its
first run exposed that deterministic requests were still bypassing the new
selector; that dispatch boundary is now included. Legacy explicit controls keep
their old interface for parity checks.

The displayed inequality is a population theorem. The implementation's pilot
estimate, Bernstein-style sample forecast and hardware cost extrapolation are
fallible. Their result is explicitly a cost forecast, not a proof of minimum
runtime, a statistical certificate or a regret bound. A misleading pilot can
cause a poor computational choice, but cannot validate an answer. The frozen
risk split and independent confidence sequences still decide publication.

This repair uses no model names, graph family labels or fitted thresholds.
Forced arms, hidden-coupling controls and the full paired regression campaign
must be rerun after it; the first campaign remains evidence of the defect.
