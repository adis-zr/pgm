# Development and first outcomes

The round protocol was committed before new source changes. The original bundle
was restored into an empty repository and its historical mechanism/regression
analyses reproduced byte for byte. Historical incomplete round12 measurements
are preserved separately and supply no cells to this round.

Initial source review found three distinct boundaries: optional query-price
construction could discard a completed forecast; a local block construction
cutoff could bypass existing conditional certificates; accepted answers could
be lost during return/publication. Additional shared-compiler allowance and
call-local memory accounting controls address generic architectural defects,
without claiming they caused cells that never executed a shared program.

First supervised development snapshot ccfac35: 38 forecast/fallback/legacy
adapter controls passed (0.520s outer receipt). The same 26 new tests were then
run against clean held d1d6520 with its source path forced: 14 failed and 12
passed (0.699s). Six failures reproduce the discarded-full-forecast branches,
one exercises the missing adapter behavior, and seven are expected absence of
the newly introduced helper interface; the latter are not independent causal
regression reproducers. Both first outputs and receipts are retained. No test
was rerun merely to obtain a preferred timed outcome.

Source inspection confirmed that exact lexical zeros, exact factor identities
and scope/cardinality plans refer to the supplied model. No sampled support or
fitted numerical rank was promoted to an exact property in the reviewed public
paths. The new dense inputs explicitly preserve this distinction.

The public policy record now identifies the expanded typed local fallback and
its query-properties13 adapter revision. Candidate ordering, numerical rates
and prospective risk shares retain structural-portfolio-8; package/source
identities distinguish this implementation. Historical protocols stay unchanged.

Further qualification, mechanism and scored outcomes are recorded in their own
frozen receipts and the final report. This note records development, not a
performance result or promotion decision.
