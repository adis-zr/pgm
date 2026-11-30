# Development record

The isolated checkout starts at published main 53fd594. The implementation plan
was committed first as e9be29c. Parallel work was limited to independent source,
unit controls and read-only audits; numerical qualification and measured cells
are serial.

Before the qualification freeze:

- Native setup including H4 passed with locally prepared clang 19 and GMP/MPFR.
- Descriptor unit controls passed (34, then 39 after additional controls).
- Plan-evidence unit controls: 81 passed.
- Initial combined new boundary controls: 138 passed in 2.82 seconds.
- Updated boundary/legacy integration regression: 304 passed in 7.83 seconds.
- External harness controls: 53 passed on their first run.

These are development checks, not scored benchmark cells. Their logs are retained
in the delivered evidence. Initial independent review found two internal-call
compatibility issues before qualification: zero-risk automatic structural probes
and direct-worker calls that do not carry public policy allocation. Both were
fixed while preserving exact share checks for public requests. A refusal-handler
attribute mismatch was also fixed before its control ran. Existing test doubles
were upgraded to provide complete source/scope metadata and the required query
acknowledgment. No numerical assertions were relaxed.

Toolchain setup logs retain command/path lookup errors. An exploratory read named
a nonexistent test path and another rg named a nonexistent module; neither ran
inference. Development native setup and editing are not comparator measurements;
the external harness rebuilds/freezes its own native identities with supervised
receipts. Qualification and scored receipts are reported separately.

Package 0.3.3 is the next review candidate from published 0.3.2. It does not include
the earlier unmerged round-8 allocation implementation that used the same proposed
patch version. Scheduling provenance stays structural-portfolio-8.
