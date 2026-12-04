# Removing completed ownership history from normal completion

The first scored candidate is 7c2ef5d. All 936 observations are retained as
paired1; no numerical or latency failure is discarded. In that run the shared
ownership journal grew to roughly 1,800 registrations. Both the supervisor's
normal cleanup and the controller's already-closed attempt lookup reparsed
completed unrelated history. This work depends on prior process history, not
on the inference problem. It is removed for all graph families.

Before code or new measurements, results/OWNERSHIP_HISTORY_PROTOCOL.md froze
six alternating pairs at 0, 1,000 and 10,000 old unrelated scopes. The paired
source before this intervention remains 7c2ef5d. Compare owned sets, natural
completion, parsed records/bytes and wall/CPU time. Include a real abandoned
nested worker, interrupted appends, file replacement/truncation, legacy records
and full recovery after supervisor death. Then requalify and rerun the same
936-cell panel with unchanged main, review, forced routes and libDAI.

## Scope argument and limits

The ownership journal is append-only. A supervisor chooses a fresh scope ID
(including a 128-bit random nonce) and records a local file boundary before
launching a child. No registration in the prefix can belong to that new
scope: descendants cannot launch before their ancestor. All descendant parent
chains are therefore present in the suffix. This is also true of children
running older supervisor versions. Concurrent unrelated registrations in the
suffix are still read and filtered by the existing parent-chain rule.

The file identity, size and up to 64 bytes ending at the saved newline boundary
are checked. Replacement, truncation, an invalid cursor or a changed boundary
falls back to the full scan. A partial new record still refuses cleanup; it is
not silently ignored. This optimization assumes the existing append-only
discipline; the boundary check is not an integrity proof for arbitrary edits
to the interior of the file. The cursor stays in supervisor memory and cannot
be supplied by a worker through the START receipt.

If H bytes of unrelated history precede launch and S bytes are appended before
cleanup, normal cleanup changes from parsing H+S bytes to parsing S bytes plus
at most 128 boundary bytes read across bookmark/validation. The completed
attempt lookup parses zero shared-journal bytes when its existing durable
terminal receipt establishes closure. No wall-time bound follows: filesystem
and scheduler delays remain possible. Concurrent suffix work and an ancestor
owner's own subtree still count.

Nothing is deleted or compacted. An ancestor retains the full journal; a
recovering controller without a valid terminal receipt still scans all of it
and applies the same process-incarnation checks before signalling. Existing
deadline and ownership completion requirements do not change. This explains
and bounds one source of excess work; it does not explain every previously
observed startup, arithmetic or shutdown latency spike.
