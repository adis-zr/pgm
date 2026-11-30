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

Full serial qualification at f004caa passed on its first chain: 1,320 tests,
six private-fixture skips, identical same-host parity, DGP10 12/12, oracle PASS,
39 portable inherited controls and 51 named private-input blocks, specialist
conformance and installed-wheel gate PASS. Its exact receipt is packaged.

The first mechanism freeze launch then stopped before creating a freeze or any
cell: the harness's exclusive lock made its own destination nonempty. The
harness now permits exactly that regular lock file and rejects all other prior
content, symlinks, directories and repeated freezes. Four controls were added;
the labelled third harness check passed 106 tests. Production source and package
metadata remain byte-identical to the qualified f004caa. The failed pre-freeze
launch log is preserved. This is not a scored-cell amendment or a rerun.

A second pre-freeze launch reached source identity validation and exposed a
Path/string mismatch in the new mechanism harness's call to the inherited
manifest helper. Again no freeze or cell was produced. The call was corrected,
and a real temporary Git checkout now exercises the CLI freeze, identity,
repeated-freeze and dirty-source checks without mocking those helpers. The
labelled fourth harness run passed 107 tests. Both failed launch logs are kept;
production source remains identical to the qualified implementation.
