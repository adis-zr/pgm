# Independent exact reference

## Input and ownership

The reference reads the submitted UAI bytes and the empty evidence file. It records both SHA-256 digests. The parser accepts MARKOV models with an even number of binary variables from 2 through 48, one positive integral unary per vertex, unique pair scopes across the cut and at most one pair inside the left half. An edge inside the right half would invalidate the factorization and is rejected. Table offsets follow UAI axis order, last axis fastest. For a reversed cross scope the table is transposed when indexing it with the left state first. Right variables retain their original labels m through 2m−1.

The Python parser and native exact sum have no engine dependencies. The reference runs in one process with GMP integers. The runner enforces the inner cutoff and monitors the whole process tree for the external time and memory limits. A resource stop leaves truth unresolved. A completed job must have strictly positive partition and coordinate masses with both states summing to the partition for every variable.

## Conditional sum and exact grouping

For a left assignment x, put all left unaries and the possible within-left factor into A(x). For each right variable j, multiply its unary at state b by the selected cross-edge entries to get U(j,b,x). With T(j,x) = U(j,0,x) + U(j,1,x), summing out the right side gives

    W(x) = A(x) ∏ⱼ T(j,x)
    Z    = ∑ₓ W(x)
    N(i,1) = ∑ₓ xᵢ W(x)                                      for i on the left
    N(m+j,b) = ∑ₓ [W(x) / T(j,x)] U(j,b,x)                    for j on the right.

All divisions are exact. Every requested probability equals its numerator divided by Z. We accumulate the left state-one masses directly and obtain state zero by subtraction. Right state masses are computed independently from the two local weights.

To avoid repeating the same divisions, group the edges incident on each right vertex by the unordered pair of their two row vectors. Sort each pair lexicographically. A group of d edges has a count c of selected second rows and contributes row₀^(d−c) row₁^c componentwise. An equal-row edge may use either identical row. Encode each group's count in radix d+1. Each such key fixes both U entries and T. For XOR weights this reduces to a single count per vertex. Gray order visits all 2^m assignments exactly once, flipping just one left bit per transition. The changed bit shifts each incident key by the signed radix stride. This is only a change of summation order. Every x still contributes W(x) to Z and to its bin for every right vertex. Dividing the total of a bin by its common T gives the exact sum of the excluded products. The final reductions check divisibility and total mass.

## Cost and checks

At m=24 there are 16,777,216 assignments, 402,653,184 right-factor products and the same number of bin additions. There are m·2^(m−1) left state-one additions. The number of key updates is the sum over left i of degree across the cut times 2^(m−1−i). At most m(m+1) = 600 bins are needed by any ladder model. No assignment-sized array is retained. The implementation caps the total bin inventory before allocation. For the ladder the crude Z bound 2^48 · 3^48 · 8^433 is below 2^1424. The small arrays of integer weights and totals fit well within 3 GiB. The owned job, including parsing and output, is still subject to the same resource checks.

Before evaluation, compare all numerators and Z to a separate full Cartesian enumeration operating on raw scopes and tables for a reversed asymmetric pair and a triangle including a within-left edge. Check the pair's known totals, reject invalid input and nonempty evidence, and match both digests, Z and every numerator of a bound archived FM40 model. These checks run inside the setup allowance.
