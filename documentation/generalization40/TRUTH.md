# FM40 independent exact reference

The reference reads the submitted unnormalized MARKOV bytes and requires zero observations in the sibling evidence file. It hashes the same bytes it parses. It receives no query mask, decision record, engine outputs or generated preference bits. The only structural assumptions are the fixed original label partition, one unary per variable, unique binary pair scopes, at most one edge inside L, and no edge inside R. It checks these assumptions and positive integer tables before summing. UAI varies the last axis fastest. A reversed cross scope is transposed when indexed by the L state first.

## Conditional sum

For each binary assignment x of the m left variables, let A(x) be the product of all left unaries and the within-left factor if present. For right vertex j and state s, let Bⱼ(x,s) be its unary times the raw entries of all incident cross edges. Write Sⱼ(x) = Bⱼ(x,0) + Bⱼ(x,1) and W(x) = A(x) ∏ⱼ Sⱼ(x).

Once x is fixed, each remaining factor involves at most one free variable. Distributivity gives exactly W(x) for the sum over every right assignment. The triangle contributes once to A and leaves this argument intact. The partition mass and original-coordinate numerators are

- Z = Σₓ W(x).
- N(Lᵢ,s) = Σₓ 𝟙[xᵢ = s] W(x).
- N(Rⱼ,s) = Σₓ [W(x) / Sⱼ(x)] Bⱼ(x,s).

Every divisor is a strictly positive integer factor of W. The implementation checks each remainder and accumulates both states independently with arbitrary-precision integers. It requires positive Z, positive numerators and N(v,0) + N(v,1) = Z for every original label. The exact probability is N(v,s) / Z. Thus a single result bound to the raw bytes serves both scopes and all repetitions without consulting engine certificates.

## Bounds and checks

With e cross edges and t within-left edges, each of 2^m assignments uses m + t + 2e + 3m integer multiplications, m exact divisions with remainder and 4m + 1 additions for right totals, mass and both sets of numerators. This counts arithmetic on weights, excluding indexing, iteration and integrity checks. The auxiliary storage including input is O(m + e + t) integers. There is no array indexed by all assignments. For this screen m ≤ 16 and e + t ≤ 193. Every partial product or sum is bounded by 2^(2m) 3^(2m) 8^(e+t), since all factors are at least one, factors enter a term at most once and at most 2^(2m) terms contribute. A conservative integer length is 6m + 3(e+t) + 1 ≤ 676 bits. Division and multiplication costs depend on bit length. These are reference work units only.

The nominated 16-variable model also uses a separate token reader and direct Cartesian enumeration of all 65,536 joint states inside its own reference slot. That path traverses original scopes in submitted order using mixed-radix offsets, with O(2^(2m) (m + e + t)) work. It requires exact agreement on Z and every numerator. The owned setup tests include a reversed asymmetric table with hand-derived totals, a triangle with non-symmetric tables, and malformed inputs. No planner or numerical engine module is imported. The enclosing job enforces the 118-second internal cutoff, 122-second owned limit and 3 GiB process-tree policy. Timeout leaves truth unresolved. A contradiction is a stop condition.
