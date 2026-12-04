# Reproducing round 23

Use a fresh checkout at tested commit
`47dd20e234842ae78e175d465250c7c0e15b8706`, review at
`8804cb45449608cf2cd8bd69cb60fb214cdab205`, and actual main at
`8effacbba4db06de5fc7314fec25067b2b32d274`. The measured main checkout was
`acb31bae927c7c3d1ed75f4784f843e63eacefab`, which contains only the round-22
observational CPU patch. Its exact binary diff SHA-256 is
`9f7296fb5679be49a6d5f485ef6173ac17ba26cc0f242bd7a081069615ab47ef`.
The harness accepts uninstrumented actual main or that exact patch.

Install the declared dependencies with Python 3.12+, a compatible Clang toolchain
and GMP/MPFR headers. Build all native kernels before timing and give each arm
its own PGM_NATIVE_CACHE. Freeze the caches and keep numerical thread counts at
one. The final qualification environment and command logs are in the evidence
archive; host-specific paths there must be replaced with the new host paths.

The complete functional command is `bash tests/qualification/qualify.sh` with
the runtime Python, build Python and output-directory positional arguments.
Set PGM_BASELINE_ROOT, PGM_RECORDS_ROOT and the historical-control fixture paths
as documented by the existing qualification suite. Missing historical fixtures
are a blocked qualification, not a passing result. The original qualification
record lists every command, source identity, wheel hash and result.

For the family benchmark:

1. Download or use the archived official MAR.zip. Verify SHA-256
   `3a05117fe976289aab9d6c04cae8385f57908ff6ca91b65ac970348fa19b619f`.
2. Run `python -m benchmarks.external.promedas23 prepare --archive MAR.zip
   --out INPUTS`. This copies all 28 cases and sidecars and deterministically
   constructs the 96 requests. It refuses an existing output directory.
3. Build and qualify the libDAI comparator using the existing
   `benchmarks/external/comparators/libdai` instructions. The measured binary
   hash is `bd19ecb5c3ec2051c8862f134a1941777435ac1e47f28a55bd75e1952850a4f5`.
   A different build requires its own passing qualification and identity.
4. Run `python -m benchmarks.external.promedas23 freeze --out DEV
   --panel development --inventory INPUTS/INVENTORY.json` and provide
   `--main`, `--review`, `--candidate`, their three `--*-cache` paths,
   `--libdai`, `--libdai-qualification`, and `--prior`. The prior is the pinned
   round-20 external inventory, used only for its output-validation protocol;
   a copy is included in the evidence archive. All three source trees must be
   clean. Do not mutate a source or native cache during a campaign.
5. Run `python -m benchmarks.external.promedas23 run --out DEV`. Preserve the
   original CELLS.jsonl and every refusal/timeout. The runner refuses to
   overwrite a started ledger. Development contains 336 jobs.
6. Freeze the transfer campaign with the same implementation and parameters,
   replacing the output directory and `--panel transfer`. Run its 600 jobs
   serially. The archived TRANSFER_DECISION.json records why this round
   continued without implementation changes after development.
7. Run `python -m benchmarks.external.analyze_promedas23 CAMPAIGN` from the
   final delivery checkout for each finished campaign. This reads receipts
   and checks overlapping intervals and libDAI point errors; it does not run
   inference. The analysis script was added after the tested implementation.

The raw FREEZE.json files retain every resolved launch identity and task. The
published summary is not sufficient to reproduce a timing or answer claim on
its own. EVIDENCE.json binds the archive; its member manifest binds the raw
files. The additional PE/MPE/MMAP archives are prospective metadata only and
were not part of either timed panel.
