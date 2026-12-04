# Exact work removed from publication

Assume the three numeric fields of each input row are strings, as in the saved
comparison outputs. Let N be the number of supplied non-NOT_PUBLISHED rows validated by a worker,
P the number surviving its requested epsilon, and Q the number of accepted
coordinates entering empty controller slots. Count conversion of numeric input
strings to exact rational values, not calls that already receive integers.

| Boundary | Before | After | Reason |
|---|---:|---:|---|
| Full-source worker normalization | 3N + 2P | 3N | Reuse the just-parsed endpoints for the local simplex totals. |
| Controller acceptance | 3Q | 3Q | Independent geometry and guarantee check remains mandatory. |
| First insertion into controller selection | 2Q | 0 | No incumbent exists to compare. |
| Final radius summary, Q output rows | 4Q | 3Q | Parse the point once. |

Missing or withheld states also no longer allocate temporary Fraction(1) objects,
and the simplex sums no longer allocate two initial Fraction(0) objects per
variable. Exact integer 0 and 1 values suffice until combined with a parsed
rational bound. The inventory still must be visited.

These are deterministic work counts for the stated boundaries. They are not
percentages of total inference time or a promise about time on every host.
Later overlapping certificates still undergo conflict and preference checks;
assembled multi-attempt boxes still undergo their separate simplex check.

For normalization, after processing each inventory prefix, the accumulator for
variable v equals the sum of the lower and upper bounds of that prefix's
publishable rows. Each missing or too-wide state adds [0,1]. This is true before
the first row and is preserved by adding the current exact endpoints, or [0,1]
when withheld. At the end it is exactly the old per-variable box. Requiring
lower <= 1 <= upper therefore rejects precisely the same infeasible boxes.
Every source row is checked before query projection; bad unrequested rows and
missing global mass cannot be concealed. The accumulator is local and dies at
return. No cached value can outlive a row mutation or cross an attempt boundary.

The retained strings and accumulators use O(K + B) storage, where K is inventory
size and B is the total numeric input bit length. A sum's denominator bit length
is at most the sum of its constituent denominator bit lengths; this is a work
and space statement, not a resource forecast for every Python allocator.

First insertion consumes an already-validated row. There is no second candidate
whose width could affect selection. Invalid labels remain rejected; independent
acceptance and later conflicting/overlapping merges are tested. The two callers
that merge into a copy to retain their first published row keep that behavior.

For the radius, exact rational ordering followed by one float conversion yields
the same diagnostic maximum as taking the maximum of the separately converted
nonnegative finite radii, since correctly rounded conversion is monotone. This
summary never participates in the mathematical certificate or deadline authority.

## The remaining chooser expenditure

The existing planner permits optional alternative search only after retaining a
complete affordable plan. Its cap is min(remaining - common - avoidable,
0.25 * forecast_avoidable), with a contract veto when the alternative cannot meet
the requested guarantee. The executor still consumes the retained signed plan.
This prices a bounded experiment to discover a cheaper route. It is not proof
that the current route, or its forecast, is optimal.

Under exact forecasts and a polling overrun b, this gives the previously stated
C + 1.25 A + b bound for retaining that route. With imperfect forecasts it is a
forecast-relative expenditure cap, not a hindsight regret guarantee. Report both
the actual search expenditure and its observed overrun. Arbitrary operating-system
scheduling, cold imports and repeated execution of the same numerical operations
have no universal wall-time bound supplied by this argument.
