# BN_13 diagnosis

Read [REPORT.md](REPORT.md). The finding is a general loss of certified partial results at the worker deadline, with identical baseline/candidate inference states at fixed draws. No production source change, no new 20-second completion, and no historical gate waiver.

- [Reproduction](REPRODUCE.md) and [successful relocated replay](REPLAY_RECEIPT.json).
- [Declared protocol](PROTOCOL.json), [hook amendment](AMENDMENT_1.json), [reserve counterfactual](RESERVE_DIAGNOSTIC.json).
- [Measured charges](CHARGES.json), raw receipt ledgers in accounting/.
- results/ contains full fixed-draw and reserve analysis.
- archive/BN13_RAW.zip contains all 28 new cells, all checkpoints, logs, receipts, freezes, original analyses and the retained hook failure. Its hash is in archive/IDENTITY.json.

The review bundle also carries the preceding performance-round commits; it is not authorization to merge main. This diagnosis adds only benchmarks/diagnostics/bn13 and documentation/performance/bn13 to delivery4544394. Keep default accepted, automatic opt-in, and original HOLD.
