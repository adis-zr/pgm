# Indexed recovery work inspection and an owned compiler window

The preserved `recovery-preflight-binary-b` is valid and complete (four cells),
but its required execution gate is not established. Both sources complete both
query contracts. The adaptive 16-chain executes shared recovery; the 128-chain
keeps the aligned incumbent after a scope-inspection refusal and a separate
missing compiled tape. The original record does not retain the compiler's typed
refusal, so it cannot establish whether time or memory prevented that tape.
The first four results remain evidence; this repair does not change their score.

The old `legacy_work` helper independently replays each target's actual retained
snapshot. At every later elimination it rescans the full live scope list to find
the bucket, remove its members and sum live array volumes. On a bounded-width
chain, all-query recovery needs a quadratic number of simulated eliminations,
but these additional full-list scans make inspection cubic.

The replacement keeps a monotonically increasing ID for every factor occurrence
and every generated message. A variable-to-occurrence incidence index returns
the current bucket in the same order as the numerical live list. Deleting
consumed occurrences and appending a new message preserves that order. Repeated
scopes, repeated references to one FT object, original scalar factors and
disconnected roots retain their multiplicity. A memo keyed by retained FT object
identity reuses only immutable scope/volume/provenance inspection; it never
merges numerical occurrences or transfers ownership of borrowed arrays.

For each live occurrence, retain its exact dense volume. Maintain `live_entries`
by subtracting each removed volume and adding the new output volume. The peak
candidate remains the **pre-removal** live sum plus four union buffers and four
output buffers; the final candidate remains the live sum plus eight final-union
buffers. A reduced scope's volume is its union volume divided by the eliminated
cardinality. The exact primary multiplication/reduction/division/ldexp counts,
all auxiliary counts and the conservative replay array reserve are unchanged.
There is no numerical execution, floating-rate estimate or changed score weight
inside the inspector. Only its own metadata traversal changes.

`recovery-scope-work-2` explicitly changes inspection admission. Raw snapshot
references and canonical scope/volume work each retain the existing 65,536-item
limit; their combined count may reach 131,072. This is not the former single-cap
semantics. Records expose both dimensions and their sum. Every raw reference is
counted and polled. New canonical scope payloads and card products are counted;
memo hits and incidence updates still poll but are not reported as newly
inspected scope payloads. Cached volume lookups still sort/hash scope tuples;
this work is not claimed to disappear. The counts describe new canonical
payload/cache admissions, not all indexing work, instructions or time.
Oversized collections refuse before copying. The 63-bit count domain remains
unchanged, including aggregate live-volume and final count-overflow checks.

The preparation owner reserves temporary index and memo storage before it is
built. The prospective bound scans lengths only: with `r` raw snapshot
references, `s` referenced scope entries, `n` global variables, `t` snapshots and
`m` maximum snapshot length, set

```
u = min(65536, s + (n+1)*(r+n*n) + 4*n + t)
bytes = 65536 + 512*u + 256*(r+s) + 1024*(n+t+m)
```

This overcharges repeated source references. The canonical-storage term covers
the bounded cache; the remaining terms cover source identity records and live
incidence maps. For the shared counter, with `n` referenced variables, `F` source
occurrences, `T` steps, `o` order entries and `q` targets, its distinct temporary
reservation is `65536 + 512*min(65536, (n+1)*(4*F+5*T+1) +
2*(F+T+o+q) + n) + 2*program.metadata_bytes + 1024*g`, where `g` is the supplied
global cardinality-map size (which can exceed the tape's referenced `n`).
The canonical bound includes source
validation, forward prefixes, outputs, reverse suffix prefixes, at most two
new child-adjoint unions per message, and the scalar root. Each token is released immediately after
its inspection, on success or handled comparison refusal, and is never
transferred to a returned plan. Handled failures leave their exception scope
before the token is released, so traceback-held indexes or constructor arrays
cannot outlive a charge that fallback work then reuses. Absolute expiry or an
unexpected error unwinds the enclosing transaction directly; this constructor
does not start further work before rollback. Existing owner cleanup releases
both tokens and metadata on that unwind.

`SharedBlock` additionally accepts an explicit absolute `program_deadline` from
the already bounded recovery preparation owner. It reaches `_recovery_program`
as `construction_deadline`; it cannot exceed the enclosing deadline. This owner
therefore does not receive another remaining-time/10 slice inside its existing
phase. Calls without the keyword retain the original local allowance exactly.
Neither branch resets the clock or extends the request, recovery construction,
or publication cutoff. Missing tapes now preserve only the bounded compiler
status, kind, reason, metadata bytes, construction count and global-forward flag
before the optional object is released. A refusal still retains the incumbent.

Controls compare all numerical work and peak fields against a frozen copy of
the old walker, including nonbinary branching, factor ordering, duplicate
occurrences, excluded provenance and multiple scalar roots. A 128-chain control
requires the same exact old counts under the newly declared separate bounds.
Other controls exercise both limit boundaries and their combined total,
pre-copy refusal, count overflow, scratch admission/release, interruption, the
historical nested compiler allowance and the explicit unchanged owner cutoff.
Numerical qualification is serialized separately by the root agent; the
implementer has run only syntax parsing and whitespace checks.
