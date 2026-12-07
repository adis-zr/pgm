# Promedas research qualification closeout

Accepted by the Field Marshal on 6 December 2026 (America/Los_Angeles).

The unchanged FM32 delivery is accepted as a qualified research checkpoint for
publication on `main`, following FM33, FM34 and the FM34-Q required-test supplement.
This decision preserves the original FM32 negative result and FM34 partial result
under their original protocols. It records subsequent evidence rather than
rewriting those experiments.

## Exact code and publication scope

| Identity | Value |
| --- | --- |
| Previously accepted main | `46379545caa7bcb6cd6fbff7fbb8b220008ea538` |
| Published Round31 ancestor | `f9bf0cddfa9a3512b75fc437bb640338a11ec925` |
| Qualified delivery | `2734a067e32eb51c9935bb55ef892d836c865eb3` |
| Numerical freeze | `8e89e638b3dcb1dd532946531084ef0c144c3e9c` |
| Qualified root tree | `4521450d8583c3750bca75a6690e688285a85d5d` |
| Production `src` tree | `1c4ee1b3773b9d34d0613b48a45c186eecf117a0` |
| `research/promedas32` tree | `a00179df88e98bbf7873ff55eae38cdac9577646` |

The publication includes the intervening research, benchmark and test history
from rounds 28–32. Its final closeout commit changes documentation only. The
production source tree remains identical to the prior accepted main: this does
not integrate the research methods into public `pgm.infer`, change the supported
runtime, or claim completion of the broader smoothsort milestone.

## Accepted evidence

| Experiment | Accepted result |
| --- | --- |
| FM33 frozen panel | 80/80 ordinary questions complete at 120/122-second limits; 80/80 completed substantive observer replays at prospectively separate 600/602-second limits; all 76 earlier answer sets, attempts and actual endpoint arithmetic preserved |
| FM34 mechanism controls | 12 automatic completions, 12 exact counted replays and 12 forced-three completions; four inverse relabelings match FM33; eight small automatic cases use the older findings method, with three-cause behavior tested separately by forced execution |
| FM34 full repository run | 4,454 distinct main tests and 47 subtests pass; zero failures; ten required tests blocked by missing historical inputs/checkouts and ten documented optional exclusions |
| FM34-Q targeted supplement | Exactly the ten blocked required nodes pass in one invocation: zero failures, errors or skips; 28.581086628 seconds of owned execution, naturally completed with no cleanup signals |
| Combined repository qualification | 4,464 distinct required main-test passes plus the original 47 subtests; zero failures; ten optional LLVM/libDAI exclusions remain. This combines two runs, not a new full-suite run. |

The original FM32 counted-clock failure is still a negative result under that
protocol. FM32-M and FM33 establish ordinary feasibility separately from the
substantial observer cost; they do not retroactively change the old verdict.
The native compiler failure and the ten required dependency gaps are now closed
for this qualified delivery.

The supplement restored the original CBI/H4 input bytes and complete historical
checkouts at `b26959890dcf75c1fa72f822d31482655d4dad39` and
`00e3c24e82e0f2aded73a0cdc6550bf9435c6067`. It changed no solver, test, numerical
policy, precision, or accepted inference result. A preparation assertion exposed
one extra trailing newline in the supplied crossover-plan copy; both copies were
preserved and their parsed JSON equality established before collection. This was
an input-binding correction, not a failed test run or solver repair.

## Independent record review

The reviewer verified the archive hash, all 150 manifested regular files and two
symlink targets, all 48 sealed files, the original FM34 JUnit bytes and all 5,393
preserved FM34 files. Git objects independently match all 1,971 candidate source
records and all 1,335/1,387 historical source records. Raw JUnit accounting gives
ten distinct new passes, each previously skipped, with no overlap with the 4,454
earlier passes. The launch, process identity, natural completion, environment,
native-cache identity and four raw crossover identities agree. No solver or test
campaign was rerun by the reviewer.

[Machine-readable review receipt](FM34_Q_REVIEW_CHECKS.json) records these checks.
The append-only executor closeout, protocols and complete artifacts are indexed
at the [FM34 task page](https://chatgpt.com/space/page_1d16de6e2e508191b6be411017c675be)
and the [Field Marshal project home](https://chatgpt.com/space/page_c68deafeff7c8191aa2e05240ed5632b).
These workspace links retain their existing access controls.

| Artifact | SHA-256 |
| --- | --- |
| `PGM_FM34_Q_COMPLETE_EVIDENCE.tar.xz` (2,881,028 bytes) | `70f3e958d41c880ce955d24b7231ca314c29685384b5629dc9f6c79f392ef4f0` |
| `PGM_FM34_Q_MANIFEST.json` | `6f179fe58e454b889eb90e53aa50320ea94df21ffffeb4322fa58e2c865ae22b` |
| `PGM_FM34_Q_REPORT.md` | `c005d29fba4a5ac98910ca8d95e304dd1dd126b209ff22ad54486c74236a4769` |

## Remaining research scope

G1, the frozen-panel representation gap, is closed under the accepted FM33
measurement contract. Growing fixed-precision successful completion and complete
cost bounds (G2), separately frozen larger and less favorable inputs (G3), and
integration through the common public plan and entrypoint (G4) remain open.
Publishing this checkpoint does not close those gates.

The R8 full controls used 177,976 automatic versus 32,284 forced-three directed
endpoints (5.5128 times as many). This shows an opportunity in method ordering;
it is a small exposed numerical-work comparison, not a wall-time result or a
universal routing theorem. A quadratic cap on attempted work also does not prove
successful quadratic inference. General dense cyclic inference and transfer to
other model families remain unestablished.
