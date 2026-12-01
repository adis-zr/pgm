# Development receipts

Initial prospective protocol:36d05db. First implementation:9975976 (0.3.8).
The first targeted control run used a clean isolated checkout and eleven test
files, including new demand/retirement/publication controls, existing query
transport/framework controls, native reversal/addressing, anytime return and
native forecast boundaries. It recorded204 passes and six failures in18.918
supervised seconds, with owned process groups empty at completion.

All six failures were new retirement-test output-shape assertions. They expected
an empty list or only published rows from the underlying engine, whose retained
contract includes explicit NOT_PUBLISHED placeholders for the entire original
inventory. Production was unchanged by the correction: tests now require that
full inventory and every exact placeholder, then check the intended published
subset. Live moment/RNG/global-prefix comparisons preceding those assertions
passed in the first run. The later truth/counter checks still require a rerun;
they are not counted as having passed merely because the assertion was repaired.
The original failed stdout/stderr, frozen source/test hashes and receipt remain
under stage-a/controls-a.*. This is not full qualification or a timed benchmark.

The second targeted run used clean commit74ef002. In addition to correcting
those inventory assertions, the response-retirement fixture now has nonconstant
exact boundary weights1 and2, checked independently and observed in the real
response path. All210 targeted tests passed in17.197 supervised seconds. All
nine registered nested groups were closed. Production bytes remain those of
9975976; the later two commits changed tests and this development record only.

Initial full qualification used the same clean74ef002 source. All required
steps passed:1,685 tests plus47 subtests, byte-identical same-host arithmetic
parity, the DGP10 checker and independent oracle, portable inherited controls,
specialist conformance, wheel build and clean wheel relocation. Six specialist
test instances and51 inherited records remain explicitly blocked on unavailable
private inputs. They are not counted as passes. The supervised charge was
254.15859161299886 seconds with all36 registered nested groups closed. The wheel
SHA-256 is b1a2756ce43646c77de50f604da10213111251ea6c30747ac08b9e033c5820f0.
The source-bound qualification and all raw logs are retained under
qualification-initial. These validity checks do not establish timed regression
preservation or a dense-graph capability gain; those require the paired campaign.
