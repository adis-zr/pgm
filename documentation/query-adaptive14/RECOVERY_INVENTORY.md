# Demand-bound recovery inventories

This J slice follows the prospective scope in
`repair14/AUTOMATIC_RECOVERY_INCOMPARABLE_PLAN.md`. Frozen I
`5cbfc86e7d4b0aa36b7eb6aab413c15a7bd6edf5` and its outcomes remain unchanged.

`integrated._recovery_inventory` constructs factor and elimination-order lists
only for a block containing at least one wanted interior variable. The three
existing consumers—exact interior numerators, optional conditional construction,
and ordinary shared responses—already use this identical predicate. Separator
recovery does not read either inventory. The caller's existing empty-effective-
query fallback runs first and may restore the full recovery family to establish
global positive mass; the helper sees that effective demand without changing it.

Every retained block still receives **all** its original source factors, in
source order, and **all** its interior elimination steps, in trace order. An
unrequested interior variable can still affect the requested conditional and
cannot be deleted from these lists. Separate source occurrences with identical
scopes retain their separate provenance identities. Original block indices and
their iteration order are preserved.

Global source conversion and validation remain before this helper. If
`blockres.contract` took at least one step, its first retained snapshot contains
every source factor; conversion of the full trace therefore visited every
source. If the trace is empty, the live list is the original source list and
the full block conversion visited every source. Consequently the `conv` calls
in the old inventories are cache hits under the existing contraction contract.
Omitting unused inventory entries skips no conversion, range check, source
error enclosure, global forward message, scalar root, or positive-mass test.
The float cache, `base_bytes`, memory planner, exact-route peak estimate and
later construction-memory inventory are unchanged. This slice takes no credit
for a lower memory admission estimate and introduces no new proportional
selection set, source-family rule, budget, rate, risk allocation or timer.

For B live blocks, F source factors and D blocks with demanded interiors, the
old provenance scans perform B*F subset tests; this helper performs D*F. It
adds a short-circuit scan of each block's interior to recognize demand, bounded
by the total number of eliminated interior variables. The original consumer
predicates still run. Unused source-reference lists, dictionary entries and
empty elimination-order constructions are absent. There is no claim of zero
recognition overhead, universal elapsed-time improvement, or a changed dense
construction cutoff.

The preserved F fs07 all8r2 record has 350 reduced nonconstant factors, 224 live
blocks and 14 blocks requiring interior recovery. Its structural inventory
therefore admits removal of 210*350 = 73,500 provenance subset tests and 210
unused entries in each map. All fourteen recovery blocks had already bypassed
optional plan preparation because its construction window had expired; this
observation does not establish that the saved preparation work will restore a
dense route or improve its timed result. Other controls/repeats also used the
shared fallback, so arm/repeat variation is not causal evidence.

`test_query_adaptive14_recovery_inventory.py` keeps an independent copy of the
old two comprehensions. A real contraction fixture has three retained triangle
factors and two attached recovery blocks; one requested variable retains the
other, unrequested interior variable and both original factors in its block.
An observed provenance operator checks the actual scan decrement, not a reported
estimate. Empty/nonempty traces retain the same already-converted source cache;
duplicate scopes retain separate occurrences. Real exact solves cover all,
single-interior, separator-only and empty requests, compare frozen inventory
outputs and memory policy, and check an independent rational full-model mass
and marginals. One-complete-batch dense/shared PAC controls compare sampler RNG,
response bits, all certificate and mass statistics, widening and publication.
Separate controls keep a disconnected zero-mass component and conversion
refusals from unrequested sources authoritative. Numerical execution and public
timed qualification are separate root-owned steps, not evidence asserted by
this source note.
