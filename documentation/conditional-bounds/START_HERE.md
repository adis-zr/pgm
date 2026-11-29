# Conditional-bound implementation and benchmark delivery

Read REPORT.md for the result and its limits; RESULTS.json binds the compact
numbers to both frozen analyses. THEORY.md gives the mathematical recipe.
IMPLEMENTATION_REVIEW.md and INDEPENDENT_THEORY_REVIEW.md record the pre-freeze
reviews. QUALIFICATION.json records the clean-tree checks. SOURCE_IDENTITY.json
binds all 112 preexisting algorithm/specialist files to the published baseline.
The protocol and input bindings are committed under benchmarks/external/.

The delivery packet also supplies DELIVERY_IDENTITY.json, VERIFY_PACKET.py,
code.bundle, EVIDENCE.zip and EVIDENCE_MANIFEST.json. Run the verifier before
import. The bundle requires published commit 9564bfd; its declared tip contains
scored implementation f22e438 and documentation only afterward. The raw evidence
holds both complete cohorts, including failed/censored comparator outputs. A
separate final ledger and restore receipts cover post-archive work.

Give CLAUDE_IMPORT.md to Claude Code for isolated Mac qualification. Do not merge
or push as part of that pass. Preserve every failed receipt and distinguish a
Linux evidence replay from a Mac benchmark. No private fixture is silently
substituted. All measured models are already exposed.

The figure in plots/QUERY_COVERAGE.png (also PDF with data and a hashed script)
shows all 60 query contracts, coverage and actual producing method. Small partial
coordinate gains are not full distributions or complete requests.
