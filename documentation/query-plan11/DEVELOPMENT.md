# Development and independent review

The protocol was committed at 4a225c6 before implementation. The published
baseline is 8effacb. Native/toolchain dependencies are reused read-only from the
previous qualified round; this round uses new execution caches and a detached
baseline checkout.

First serial development outcomes, retained outside the checkout for packaging:

- Compiler, query-forecast and planning boundary: 132 passed.
- Shared execution, existing query recovery and conditional bounds/adapter: 77 passed.
- External and mechanism harness controls: 100 passed.

No development test was retried. These lightweight controls are not scored
inference cells and do not establish speed or external coverage.

Independent source review found two concrete boundary details before freeze:
compiler DEADLINE refusal must remain terminal even under an injected one-shot
clock; and incomplete batch work must be separately labelled from completed-call
counters. Both were repaired before the first execution test. The final read-only
review found no remaining concrete blocker, subject to baseline differential
arithmetic, serial full qualification and external evaluation.

The new common program is executed by deterministic block numerator recovery and
PAC conditional-response recovery. The native forecast shares the ancestor-closure
primitive; its existing native executor is unchanged. Exact forward ft_eliminate
still derives its union internally. No claim is made that every library backend
now executes this one tape.

A source review after the first harness controls identified an empty-array
serialization edge in the inherited diagnostic helper. Before qualification or
any scored cell, the new mechanism harness received a local serializer preserving
dtype, shape and C-order byte hash for empty arrays. The nonempty representation
is unchanged. Two regression controls were added; the labelled second harness
run passed 102 tests. No production code or frozen measurement was changed.
