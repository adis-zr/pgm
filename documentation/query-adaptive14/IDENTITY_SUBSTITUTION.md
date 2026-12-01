# Exact identity substitution

The support quotient previously rebuilt an assignment dictionary and tuple for
every retained row, then replayed every assignment in the reduced Cartesian
domain, even when a factor's axes and state maps were exactly unchanged. The
new branch replaces that work with an exact identity proof and a fresh filtered
row dictionary. It applies to supplied exact factor tables, not empirical
support, statistical rank or prior assumptions.

The guard requires unchanged canonical axis order, the same representative for
each variable, identity state maps with builtin integer keys and values, and
source row keys that are builtin tuples of the expected arity with builtin
integer states. Noncanonical private-call inputs keep the original path; this
is not new source acceptance or rejection. A variable can still lose states
while its surviving map is identity, so the fresh copy retains a row only when
every coordinate belongs to its surviving state map. No source dictionary is
aliased. Immutable tuple keys and exact Fraction weights may be shared.

For every surviving assignment, its reconstructed source assignment is itself.
The filtered dictionary therefore returns exactly the source weight, including
zero for an absent row. This proves the same pointwise weight equality as the
old Cartesian comparison without enumerating that domain. Nonidentity aliases,
fixed variables, state permutations and reversed factor axes use the original
substitution and comparison path.

Emptiness detection, inconsistent-row counts, full-domain constant extraction,
exact scalar multiplication, decoder composition and fixed-point round limits
remain common. Every factor occurrence remains distinct. Source validation is
unchanged and runs before closure. Every per-factor absolute-deadline poll,
workspace estimate and byte ceiling remains; no partial closure escapes a
refusal. The new branch avoids inverse maps and per-row assignment objects but
still admits the same conservative workspace estimate.

Diagnostics distinguish actual comparisons from identity proofs. Existing
`exact_local_entry_checks` counts only executed comparisons. Each quotient
additionally records identity factors, copied rows and the corresponding domain
entries. Completed closure stats collect these in `substitution_proof`, and the
structural scout copies that bounded record into its certificate while retaining
the original weight-equality rule and positive-mass disclaimer. Identity-domain
entries are not reported as executed work. They are exact through 2^63−1 and
null above that limit. For a sparse direct caller with a very large Cartesian
domain, volume multiplication stops above every representable dictionary length;
this is enough to rule out a full-domain constant without constructing an
unbounded diagnostic integer. Counts do not price or admit execution. Guard and
filter work is real work and these counters do not total it.

The independent controls compare the frozen I quotient, exact full-model
weights/normalizers and decoded singleton numerators. They include identity
weighted/sparse tables, absent zeros, domain filtering, restricted-cycle roots,
noncanonical direct callers, duplicate occurrences, constants/scalars, evidence,
reversed axes and permutations, multiround reductions, unchanged memory admission,
absolute deadline refusals and full source validation. Opposite parity factors
have nonempty identity closure but zero global mass: no positive-mass publication
is inferred. Scout identity/mixed/legacy certificates are checked separately.

One existing fixed-point mechanism assertion changes from ten executed checks
to eight plus two identity-proved entries: two reversed binary factors still
execute four checks each, while a canonical unary factor uses the identity
proof. Its full independent weight/decoder and round-count assertions remain.

The observed short-query loss motivating this slice occurs before native
execution: the bounded scout expires during substitution. A saved complete
closure's final identity quotient performs 2,100 such comparisons. This identifies
avoidable exact work, not a measured speedup or a guarantee of timed coverage.
No scout allowance, public deadline, memory cap, source-dependent policy threshold,
sampling law, simultaneous risk or global-mass obligation changes.
