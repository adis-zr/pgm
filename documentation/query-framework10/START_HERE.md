# Shared query and planning framework

Read REPORT.md for the implementation, qualification, measured gains/losses and
the explicitly declared continuation. ARCHITECTURE.md describes the two shared
boundaries and their limits; PROTOCOL.md and REGRESSION_PLAN.md were committed
before execution. BOUNDARY_AUDIT.md is the independent pre-freeze source review.

- Qualified/scored source: `323c789171a0c74aa01bc473b7f5d4e367c3d493`.
- Published prerequisite: `53fd59435c21076299ba1585243da0999d238c88`.
- Qualification: QUALIFICATION.json; first failures remain in the evidence.
- Measured summary: REGRESSION_SUMMARY.json, DIAGNOSTICS.json.
- Continuation: CONTINUATION_DECLARATION.json and ACCOUNTING.json.
- Source scope: CHANGE_MANIFEST.json and PROTECTED_ALGORITHMS.json.

The outer review packet contains the complete Git bundle, EVIDENCE.zip,
VERIFY_PACKET.py and CLAUDE_CODE_PROMPT.md. Its IDENTITY.json identifies the
delivery commit and archives. The verifier checks content, restores into an
empty repository and reconstructs the frozen analyses without running archived
native binaries. The Claude handoff is review-only; no merge or push is implied.

Release is REVIEW_REQUIRED. Validity PASS is separate from the observed output
losses. No statistical noninferiority, unseen-model or speed-dominance claim is
made by this framework refactor.
