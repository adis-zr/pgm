# Work of the checked field path

This note fixes a source-level cost model before the draw. [fieldcost.py](../../research/dense_scaling_1/fieldcost.py) applies it to each retained field record. Use the companion controller ledger for common work and for the preceding public engine. A row counted here may still fail at the worker or controller publication boundary. The score follows the actual publisher.

## Counting convention

The scope here starts at [the solver call](../../src/pgm/backends/response.py#L40) and ends on return from [solve](../../src/pgm/algorithms/fields/solver.py#L216). Phase work is ordered as follows.

1. Fold the worker's bound problem, construct normalized tables, coefficients and support.
2. Form the signed interaction and both directional edge charges.
3. Fit a matrix, then check its rounded integer witness.
4. Compute the gap and burn, validate native identity, and set up arrays.
5. Run burn batches, then alternate snapshot batches with fixed looks.
6. Recover original rows and pack proof material. The common transport and final checks follow outside this ledger.

A **derived** count is a source operation implied by the recorded path, conditional on the installed code and record being genuine. It is neither a machine instruction nor a time conversion. One lane is one scalar entry, including each element of an explicit vector. Matrix products use the conventional dot-product inventory. Counts of byte accesses are logical payloads, independent of cache hits, aliasing, vectorization or hardware traffic. The ledger does not total unlike units. The native core total already includes the four disjoint product terms in the trajectory phase. The clock rows show cumulative or incremental versions of those same products. They never add a second trajectory.

**Measured** elapsed times in the record are monotonic worker intervals. The four successful phase intervals partition the inner work, leaving `other_inside` for the wrapper and any unmatched tails. The three spectral times are **inside** gap and setup. Their difference from the enclosing interval includes checks, witness conversion, native setup and time between timers. Burn, sampling and inversion share one timer. Measure cold exit and audit separately. No per-phase durations can be recovered solely from a missing breakdown. An **offline reconstruction** is a separate diagnostic even when hashes agree. It does not establish how far an interrupted primary ran. A **prefix bound** spans zero to the indicated full path wherever the actual count is unknown. A null field does not mean zero.

## Input and opening forecast

For this panel only, the number of free sites is $n$, all four labels are present, evidence is empty, no factor repeats and all $e=n(n-1)/2$ edges are present. There are $f=n+e$ factors, $V=4n+16e=8n^2-4n$ entries, $k=1$ or $n$ targets and matrix dimension $D=4n$. Actual bytes depend on decimal token lengths and cancellations. Reading, hashing and parsing scale with those bytes and with operand sizes, even at identical $V$. For example, the current common reader supplies exact rationals before the operations below. The two label axes of a pair explain 16 entries, and four states explain six pairwise label contrasts. The row bounds, native layout and admission limits specialize to four states. Pair density affects the input volume. Dropping edges would not shrink every dense array or all-site update loop.

[Selection](../../src/pgm/planning/fields.py#L82) requires an unconfigured first response choice, automatic mode, a nonforest and zero hard zeros. Earlier affordable alternatives retain precedence. Let $S=36n^2+16kn$. The opening estimate in seconds is

$$
0.65+V/100000+e/2500+D^3/40000000+256S/500000000.
$$

It must fit 90% of the remaining planning window. The combined estimate adds inspection memory and 12 times source plus evidence bytes to $224\,\mathrm{MiB}+1024V+8192n^2+2048nk+\text{descriptor bytes}$. These are forecasts. One cubic term prices the fit regardless of branch. The product term prices 256 snapshots without burn. The realized first-look core cost, if reached, is $4nU+256S$. A full success multiplies the nominal product inventory by $M/256+4nU/(256S)$. That ratio never scales the other forecast terms.

| Sites | Entries | Edges | Matrix dimension | Integer Gram products | Core products per snapshot, SINGLE / ALL | Forecast seconds, SINGLE / ALL |
|---:|---:|---:|---:|---:|---:|---:|
| 32 | 8,064 | 496 | 128 | 2,097,152 | 37,376 / 53,248 | 1.000605312 / 1.008731776 |
| 64 | 32,512 | 2,016 | 256 | 16,777,216 | 148,480 / 212,992 | 2.276972160 / 2.310002304 |
| 128 | 130,560 | 8,128 | 512 | 134,217,728 | 591,872 / 851,968 | 8.865281664 / 8.998450816 |

The [adapter](../../src/pgm/backends/response.py#L33) independently validates the allocation and shortens the worker deadline by two publication reserves for the solver. When a local refusal leaves more than one reserve plus 0.35 s, the previous response method can still run. Its cost is charged separately. Even a successful fallback can carry a refused field record.

## Factor range and preparation

**Bound for this generator.** In the [rounded ladder](../../benchmarks/certified_fields/dense_models.py#L31), the absolute row sum of the centering projector is $3/2$. Applying it on both axes to entries in $[-1,1]$ gives magnitude at most $9/4$. With $\beta\le .80/\sqrt{31}$, all exponents have magnitude below 0.325, including the unary terms. Conditional on the evaluated exponential being within one binary64 ulp, grid rounding adds at most $2^{-25}$ plus that ulp. Since the unrounded minimum exceeds $1-.325$, total log spread is less than $0.650001<2/3<\log 2$, the last inequality following from the series for $2\,\mathrm{atanh}(1/3)$. Mixed log contrasts cancel gauges and are at most $4\beta+10^{-6}$. Exact realized max/min ratios and directed contrast brackets in the model audit avoid dependence on a host libm assumption for these inputs. Each original numerator and denominator fits 25 bits, before any arithmetic. Products used to compare two fractions fit 50 bits.

At [folding](../../src/pgm/algorithms/fields/solver.py#L28) the Python loop checks $f$ scopes and positivity, forms $f$ object tables with $V$ references and inspects $2V$ integer bit lengths. No duplicate multiply occurs here. [Array construction](../../src/pgm/algorithms/fields/native.py#L123) makes a further two extrema passes, one range comparison per table, $f$ exact max/start ratios and $V$ rational divisions followed by $V$ conversions to binary64. Each exact ratio uses small integer cross products, gcd reduction and division. The extrema loops together use $3(V-f)$ rational comparisons before scalar positivity and range checks. A rational division may require gcd and exact integer division even when the resulting value is dyadic. At bit length $b$, schoolbook multiplication or long division costs $O(b^2)$ bit operations, and Euclidean reduction can conservatively use $O(b)$ such divisions. These are bounds on elementary algorithms. Python and GMP implementations can use different kernels.

Per target the slope proposal takes $16n+4$ binary64 logs, four exponentials, $4n+4$ mean or softmax divisions, $48n$ multiplications including the tick scale, and $16n$ nearest-integer roundings. The conventional reduction inventory adds $12n+4(n-1)+4+4+3+16n+12n+16n$ additions/subtractions per target from means, anchors, normalization and slopes. Internal NumPy reductions can initialize partial sums differently. Support checks inspect $16kn$ signed 32-bit coefficients, reduce $4kn$ four-entry absolute maxima and ranges, then sum over sites with widened accumulators. The second support check belongs to chain setup. The first tensor copy hashes $64kn$ bytes. No reuse across requests is assumed.

**Ceiling effect.** For these factors
$$
B=2n+\sum_f\left\lceil\log_2\frac{\max f}{f(0)}\right\rceil
=2n+\#\{f:f(0)<\max f\}.
$$

The excess over unrounded log charges is bracketed using directed MPFR sums. If a positive fraction of edges contributes, $B$ grows quadratically over such a regime even as the unrounded edge sum scales at most as $O(e\beta)$ plus grid errors. For fixed burn exponent, positive checked margin $m$ and $g=m/n$, the product contribution of burn lies in

$$
\left[4n^2(.347 B+a)/m,\quad 4n^2(.347 B+a)/m+4n\right).
$$

This exposes a conditional $n^4/m$ term, equivalently $V^2/m$ up to constants on this clique family. It does not establish dominance. The actual share is $4nU/(4nU+SM)$. Even eliminating the entire burn could save no more than that fraction of completed core products.

## Signed geometry, proposal and verification

[Interaction formation](../../src/pgm/algorithms/fields/spectral.py#L34) processes $16e$ rational pair entries with one 100-bit MPFR conversion, log, tick scaling and nearest rounding each. The admission guard enforces an unambiguous tick. Centering uses three reductions and 16 integer floor divisions per edge, followed by writing both orientations of the centered block. [Edge pricing](../../src/pgm/algorithms/fields/spectral.py#L113) forms 64 signed integer differences per edge, 16 row ranges and the maximum. On scale $T=2^{40}$, the mixed span plus 36 ticks gives an upward grid index $u=\lceil(\mathrm{span}+36)2048/T\rceil$. Any $u\ge2048$ refuses. Each distinct index gets one [rational fee](../../src/pgm/algorithms/fields/spectral.py#L70), including both ceiling operations. Inputs use at most 14-bit integers and $T$. Even without simplifying intermediate fractions, the fixed expression fits a conservative 512-bit numerator and denominator envelope. It uses a bounded number of rational products, comparisons, divisions and powers at most three per index. Sorting and grouping $e$ index values for `unique` remain separate library work.

For $E$ edges with $u\le1024$, the [mesh refinement](../../src/pgm/algorithms/fields/spectral.py#L85) takes $\lceil E/32\rceil$ tiles in both directions. The mesh filter visits $9^4$ tuples. There are $v=\binom{11}3=165$ vertices. Among unordered neighboring pairs the diagonal contributes 165. Moving one unit between two coordinates contributes $6\binom{10}3$, and moving two units between disjoint coordinate pairs contributes $3\binom93$. Thus $p=1137$, with the dense grid mask inspecting $v^2$ ordered pairs. Each orientation per eligible edge uses

- $16v$ integer weighted-average products, 16 mesh scalings and $16v$ residual subtractions.
- $4v$ ranges, rounded heights and integer fourth powers. The height cap 4,500 gives $2\cdot8\cdot4500^4<2^{63}$.
- $8p$ weighted fourth-power products and one maximum over $p$ sums.

The total dot-product lane count is $2E(16v+8p)$. Both orientations feed a single minimum, a Python integer division, one integer square root with upward test per eligible edge and two scatter additions per edge. The root numerator is below $2^{175}$, denominator below $2^{91}$. Each tile bounds the large residual tensor at $8\cdot32\cdot16v$ bytes, and a neighbor gather at $8\cdot32\cdot4p$ bytes. These are array sizes, excluding additional temporaries and metadata.

[Proposal](../../src/pgm/algorithms/fields/spectral.py#L148) starts with scaled $D\times D$ interaction entries, diagonal charges and one symmetric eigendecomposition. Only $D\le320$ and $-.07<1-\lambda_{\rm top}<.17$ together enable the refinement. The full branch uses 24 total solves, reusing the initial eigensystem at step zero. A 512-dimensional fit cannot enter it. The first scaled matrix uses $D^2+n$ divisions and $2D^2$ multiplications, with one scalar square root to set the scale. Each factor transform has $D$ square roots, $D^2$ products and $D^2$ divisions. The one-solve path transforms once. The 24-solve path transforms between 2 and 25 times, since an improved top triggers another transform, including step zero. Rounding the selected proposal takes a final $D^2$ scalings and nearest roundings.

A symmetric solve with all eigenvectors is priced as **one matrix kernel of dimension $D$**. As an algorithmic model, dense Householder reduction costs about $4D^3/3$ add/multiply flops and orthogonal back-transformation about $2D^3$, plus tridiagonal solution, deflation, workspace copies and lower-order work. A divide-and-conquer merge of active size $r$ can apply two dense child blocks of dimensions $s,r-s$ to $r$ columns at $r(s^2+(r-s)^2)$ products plus reductions before deflation. Secular solves, iteration counts and actual LAPACK dispatch are unobserved. The ledger's sum of dimension cubes is an exposure index for this kernel, never a measured flop count. The small spectral norm of the $6\times16$ constraint matrix adds one SVD on the refined path.

Each of the 24 refined steps uses $D$ exponentials, $D$ normalization divisions and an active set of size $1\le r\le D$. The gradient costs $20nr$ products including column weights. Each of 12 projection steps applies the two matrices with $96n$ products each. Two more such products form the final residual and shift, giving $2496n$ matrix products per outer step, plus arithmetic for the 16-entry per-site block updates, rate scaling, six trace divisions per site and maxima. The full branch performs 288 projection iterations. Neither the active ranks nor the number of improving proposals is generally recorded.

[Integer certification](../../src/pgm/algorithms/fields/spectral.py#L193) forms the full Gram matrix with $D^3$ signed 64-bit products and conventional $D^2(D-1)$ additions. With $|L_{ij}|\le2^{21}$ each dot fits $2^{51}$ in absolute value. The residual matrix adds the signed interaction, zeroes diagonal blocks and debits each row's absolute sum plus $9D$. A range guard bounds the row sums below $2^{61}$ before the small additive padding. All 16 entries of each within-site diameter matrix are formed. The largest of six distinct pairs and the two endpoint pads within that pair determine the diameter debit. At the limiting site,
$$
m=1-\frac{4\,\mathrm{costTicks}+\mathrm{diameterTicks}}{4T}.
$$
The `limiter` record keeps those co-located components. A separate maximum pad may occur on another row. The [signed comparison proof](../../research/fm45/BOCHNER.md) yields a uniform-scan gap of at least $m/n$ only for positive $m$. A rejected proposal can leave a valid stronger witness undiscovered. In a refusal reading “no positive gap”, construction reached the integer check but did not return its statistics. The dimension rule may determine the branch even then. Other interrupted paths can have strictly less work.

## Trajectory and reporting

[Risk allocation](../../src/pgm/planning/fields.py#L21) uses at most 256 for each exponent. Each of the two searches makes one upper-end test and eight bisections, followed by a joint check. With rational $E_0=271828/100000$, the powers have numerator and denominator of at most $19\cdot256$ bits before reduction. Let the request allowance be $\delta$ and the field share $d=\delta/8$. The least positive $a,\ell$ satisfy $1/(2E_0^a)\le d/16$ and $128k/E_0^\ell\le 15d/16$. Here $a=18$, while $\ell$ is 21 for SINGLE and 25, 25, 26 respectively for ALL. The 128 factor covers four labels, two tails and 16 looks. This is prospective request-wide accounting under the [integration assumptions](../certified_fields/INTEGRATION.md). It gives neither a conditional-on-success bound nor one shared allowance for the whole panel.

[Construction](../../src/pgm/algorithms/fields/solver.py#L154) computes

$$
h=8n,\qquad \eta=hg/(1+hg)=8m/(1+8m),\qquad U=\left\lceil\frac{.347B+a}{g}\right\rceil .
$$

If $\ell\ge262144\eta$, even the last numerator cannot be positive and the solver declines before burn. A positive checked margin is at least $1/(4T)$, so the planned burn is finite but can be far beyond the budget. For any primary, $B\le8512$ and $U\le\lceil(.347\cdot8512+18)128\cdot4T\rceil$. These are loose mathematical bounds. Actual completed work depends on polling.

[Native setup](../../src/pgm/algorithms/fields/native.py#L176) repeats support checks, checks both full weight arrays against $[1/16,1]$, divides $16kn+4k$ ticks by $2^{22}$, hashes the packaged source, build specification and binary, and loads the library. It checks ABI, target indices and rounding mode. [Native execution](../../src/pgm/algorithms/fields/native.cpp#L85) uses two two-lane vectors in its weight loop and includes the neutral diagonal. After $M$ complete snapshots the step count is $W=U+8nM$.

| Kernel | Calls | Core binary64 products |
|---|---:|---:|
| Burn weight updates | $U$ | $4nU$ |
| Stride weight updates | $8nM$ | $32n^2M$ |
| All-site conditional snapshots | $nM$ | $4n^2M$ |
| Innovation dot products | $4knM$ | $16knM$ |

Thus the core count is **$4nU+(36n^2+16kn)M$**. SINGLE still computes every conditional. At fixed $M$ the post-burn part is proportional to $V M$ because $k\le n$. When $k=n$, the per-snapshot coefficient is 52 rather than $36+16/n$. Comparisons at different $M$ need both multipliers. This is one typed component of complete work.

Additional source operations on a successful trajectory are as follows.

- Per step, one word-to-double conversion, two draw products, three normalizer additions, one to three guard products and absolute differences, zero to three prefix additions, and two floating comparisons per visited threshold. Include site selection, shifts, masks, index arithmetic, array accesses, state assignment, loop tests and a possible refill. Threshold visits depend on the unrecorded path.
- Per snapshot, $3n$ normalization additions and $4n$ divisions, then $20kn$ add/subtract lanes for four-term reductions, observed-state subtraction and accumulation. The two directions add $28k$ more add/subtract lanes, $16k$ range comparisons, $8k$ divisions, $8k$ double-to-word conversions and $16k$ word additions. Unsigned totals are below $2^{18}(5\cdot2^{30}+2)<2^{63}$. There are no sampler logs or exponentials.
- [Batch limits](../../src/pgm/algorithms/fields/solver.py#L123) imply $\lceil U/60000\rceil+M/128$ successful native calls. All allowed look increments are multiples of 128. Every call has a Python deadline poll and native environment check. The largest sampling batch contains 131,072 steps. Invalid rounding mode, exhausted entropy, a near-threshold draw, invalid denominator or capacity error aborts. No extrapolation across these events is warranted.
- [Entropy](../../src/pgm/algorithms/fields/native.cpp#L26) uses 11 high bits for the site and 53 disjoint low bits for the draw. Every panel size divides 2,048, hence no site rejection. On success the consumed words equal $W$. Fetched bytes are $65536\lceil W/8192\rceil$, including a possible unused tail. Each refill allows at most 512 read attempts, including interruptions. An entropy failure may have a partially filled extra buffer.
- From a retained counter with $u$ acknowledged burn steps and $j$ acknowledged snapshots, the lower bound is $4nu+Sj$. Given the word count $w$, add at most $4n(w-u-hj)$ products and $(4n^2+16kn)(\lfloor\max(w-U,0)/h\rfloor-j)$ for the unresolved part. Absence of a first acknowledged batch is inferred only when the words cannot cover it. An external kill may erase the entire record. The dimensional caps still bound possible prefixes but do not establish entry. Core products before an established pre-chain refusal are zero by control flow. Such a refusal has no measured successful cost.

### Why a look can move

[Scoring](../../src/pgm/algorithms/fields/solver.py#L87) copies $8k$ word counters twice at each look and checks extrema and the exact numerator. A nonpositive numerator skips endpoints. Otherwise there are $8k$ integer floor divisions and $k$ simplex projections and minimax searches. The grid is $2^{40}$. Each search uses at most 41 bisections over integer radii and one final box, then assigns a point with four deficit steps. Tick sums fit 63 bits. With $m=r/2^{42}$, $0<r\le2^{42}$, the reduced denominator and numerator of $\eta$ each fit 46 bits. Inversion multiplies by $2^{70}$ and a count at most $2^{18}$, so 160-bit integers suffice for the scaled numerator and its divisor. The ledger enumerates every permitted look, its additional $S\Delta M$, cumulative total, positivity and any retained radius. The solver stops at the first radius within $\epsilon=1/200$, or refuses if the grid ends or a guard intervenes.

For one label let $c=1/4+\text{support}$, $z=\ell/(M\eta)$, and $H_+,H_-$ be $M2^{30}$ divided by the two retained reciprocal sums. Before endpoint rounding and clipping, the half-width equals

$$
\frac{(1+2c)z}{2}
+\frac{1-z}{2}(1+2c-H_+-H_-).
$$

The first term yields the predeclared continuous proxy $P=\max(1+2c)\ell/(2\epsilon\eta)$. Its structural factors are $1+2c$, $\ell$ and $1+1/(8m)$. Their ratios multiply exactly before clock rounding. Set $M^*$ to the first allowed look at least $P$, else flag beyond-clock. The prediction is $4nU+SM^*$ when finite. It requires paying construction first. Compare strengths within a key, size and scope only where observed bounds give an order, keeping real and predicted ties separate. A missing margin is a presampling limitation, never a predicted long trajectory.

The second term includes dispersion, arithmetic guards and reciprocal rounding together. Sufficient statistics do not separate those three contributions or recover missing earlier sums. The ledger's `radius_waterfall` reports maxima at the attained count after each successive transformation, including outward grid rounding, clipping, simplex intersection and normalization. Adjacent differences telescope even if the limiting label changes. An observed shift to a later look can be consistent with a small continuous excess because the clock is discrete. This diagnostic is not a theorem about the hitting time.

## Memory, recovery and offline checking

Logical reads for $W+nM$ weight evaluations include $32(1+n)(W+nM)$ double bytes and $4n(W+nM)$ state bytes. Each correction dot reads four coefficients and four probabilities, $256knM$ bytes total, plus the selected coefficient reference and state index. Stores, conditional vector normalization, support, target and reciprocal accesses, allocator activity and cache traffic are additional. No hardware bandwidth follows from these source volumes.

Through setup, the live normalized payload is $8(4n+16n^2)$ bytes plus $64kn+32k$ coefficient and support bytes. Each full signed or binary64 matrix needs $8D^2$ bytes. During the Gram check, the generator holds the interaction, floating proposal and rounded factor while the checker creates its product, residual and absolute residual. That is at least six simultaneous matrix payloads. Fit scratch space, eigensolver workspace, indexing copies, temporaries, table objects and interpreter memory are additional. During sampling, the retained witness takes $4D^2$ bytes, converted coefficients and support take $8(16kn+4k)$, target IDs use $4k$, and the statistics array uses $64k$. The native object has fixed arrays of 78,336 bytes plus pointers, flags and padding. Look copies and Python lists are extra. Peak RSS is sampled across the process tree and can miss short allocations.

[Proof packing](../../src/pgm/algorithms/fields/solver.py#L114) starts from $4D^2+64kn$ payload bytes plus NPY and NPZ framing. Each stream uses zlib level one and Base64. For $b$ compressed bytes the encoded length is $4\lceil b/3\rceil$. The first encoded string survives during the second pack. The original arrays, stream buffers, compressed and encoded representations can overlap in memory. The ledger records actual encoded lengths when available. Recovery creates $4k$ rows with $12k$ rational strings. Subsequent proof copies in worker, transport, controller and final JSON must be charged separately, without summing their peaks as if all were simultaneous.

[Offline auditing](../../research/dense_scaling_1/fieldaudit.py) re-parses $V$ exact tokens, rebuilds hashes and the request inventory. When descriptive model analysis runs, it uses $32e$ directed 160-bit natural logs and $2f$ directed binary logs. Independently, each complete [witness check](../../research/dense_scaling_1/rowgap.py) adds $32e$ directed 160-bit natural logs via [FM44](../../research/fm44/replay.py#L83), $\lceil e/24\rceil$ edge batches and two orientations per eligible edge. Contrast reconstruction costs $24v$ integer dot-product lanes per orientation and the neighbor sums cost $8p$. The [FM45 Gram verifier](../../research/fm45/verifygap.py#L103) uses $D^2(D-4)+6nD$ integer products for outside-block residuals and six squared distances per site. Then come coefficient digest, $16kn$ support entries, confidence, final $8k$ reciprocal floors, normalized-point tests and all reported rows. Tiny truth checks use $4^n f$ integer factor products and $4^n(k+1)$ accumulations. The ledger's `audit_work` excludes malformed control variants and the diagnostic stream comparison from these counts. Their time stays in the separate audit clock.

Divisions, logs, exponentials, square roots, SVD, eigendecomposition, gcd, hashing and compression remain separate operations at stated precision or payload. Data-dependent internal iterations, library microkernels, Python object costs, system calls, page faults, host scheduling and measurement perturbations are unresolved by the receipts. They may change the dominant *time* cost. No typed subtotal, three-size slope or complete panel would establish an asymptotic runtime or a population claim.
