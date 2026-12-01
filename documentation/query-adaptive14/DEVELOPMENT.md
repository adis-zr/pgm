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
