# Pre-freeze implementation review

The independent mathematics reviewer checked the production formulas against the
proof in THEORY.md and flat tiny-model enumeration. It found and the authors
repaired three implementation boundary issues before scoring: helper rows could
escape on interrupted refinement; a scratch arena could release retained values
before charging them as durable output; and explicit observed queries could be
sent to the worker's nonobserved publication inventory.

The final construction holds its conservative cumulative arena until unwind,
reserves replacement output before committing it, keeps the previous output when
reservation fails, and returns only requested-variable rows. The adapter leaves
observed rows to the common controller. Prospective charges cover state IDs,
source integer conversion, product pools and container storage. These charges are
conservative workspace estimates, not a universal RSS bound. A traced development
fixture (four 8-state variables on a cycle) used 67,755 traced bytes against a
1,073,776-byte charge, with 16,240 bytes of retained output. This is a sanity check,
not proof of an allocator-wide bound.

The review found no probability defect in combined-factor orientation, conditional
odds, the global positive-mass witness, the box-simplex program or cyclic updates.
Dedicated controls include exact enumeration, transposed parallel factors,
evidence, hard unary zeros, tiny positive rational values, empty/invalid queries,
resource refusal and interruption immediately after output commit.

A separate campaign review caught two analyzer defects before freeze: a
one-repeat HULL failure could count as confirmed propagation, and a conditional
producer could omit its constructor record. Both require negative controls and
repair before the primary run. No scored output is covered by a post-hoc exception.

The development public-API smoke completed all 36 states of the exposed 1jer query
in automatic and deterministic modes. These are development observations, not the
primary verdict. The frozen experiment repeats the original full matrices and
its mechanism target under the declared protocol.
