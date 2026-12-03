# Planned exact integer representation

The staged contraction planner now chooses `uint64` or arbitrary-precision
Python integers from checked input widths and nonnegativity. Numerical
execution cannot independently choose that representation. The elimination
order, factor occurrence groups, output scopes and cap rules are unchanged.

For nonnegative integer inputs with bit widths b_i and an eliminated variable
of cardinality c, every product is less than 2^(sum b_i), and every output sum
is less than 2^(sum b_i + bit_length(c)). The planner selects unsigned 64-bit
arithmetic only if this conservative output bound is at most 64. Thus neither
a product nor an intermediate nonnegative partial sum can overflow. Values
outside that domain retain the Python integer executor. There is no numerical
approximation and no graph-family rule.

The executor checks the operation binding, converted input widths and exact
conversion equality before arithmetic. Output arrays are converted back to
Python integers, including scalar outputs; checked output widths return to
the planner before the next stage. The existing object-array workspace
admission remains conservative for this smaller representation. Conversion
and validation time are included in the measurement.

Boundary tests cover zero, 64-bit admission, 65-bit refusal, larger integers,
negative and nonintegral compatibility inputs, broadcast shapes, hard zeros,
mutated source values and metadata, and over-width result feedback. Ten
seeded mixed-cardinality examples compare every stage with arbitrary precision.

On the archived D33 grid's eight exact contraction stages, seven alternating
fixed-work repetitions produced identical hashes for output values, scopes,
provenance, bit widths, order and work counts. Median contraction time was
0.297887 s with Python integers and 0.043396 s with planned arithmetic
(ratio 0.145681). This is a component measurement, not a completion claim.
The complete D33 replay and final qualification are separate obligations.

Two other kernel experiments were rejected: independent response-column
vectorization had a measured ratio of 1.01975, and tiled certificate moments
had ratio 1.37346 at width 512. Both preserved checked output bits but neither
provided the needed benefit. Their patches and measurements are retained in
the development evidence; neither kernel change is included.
