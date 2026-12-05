# FM32 global order three continuation

Status before evaluation: mathematical argument and loop derivation; execution qualification pending.

## Domain and retained mass

Use the unchanged Round30 recognizer on original binary conditional tables. Independent Bernoulli roots, serial noisy-OR gates with the checked monotonic accumulator property, positive terminal evidence and optional root evidence are required. Condition observed or deterministic roots; multiply their original observation probabilities into the reported evidence normalizer. A zero observed-root probability proves zero evidence. Only the remaining random roots count toward the cutoff. Repeated occurrences of a root are the same variable.

Let A3={sum D_i<=3}, Z3=P(E,A3) and N3=P(X=1,E,A3), after conditioning roots. Let t=P(E,A3 complement) and n=P(X=1,E,A3 complement). Since 0<=n<=t<=U and 0<=N3<=Z3, extremizing (N3+n)/(Z3+t) gives [N3/(Z3+U),(N3+U)/(Z3+U)] when Z3>0. Its exact width is U/(Z3+U), including original internal-prefix coordinates. The original observed-root mass multiplies every unnormalized quantity and cancels in the posterior; it must still be retained for evidence semantics. A zero retained normalizer with positive tail is UNCERTIFIED, never a zero-evidence proof.

Independent rederivation of the proposed control regime: let H be Bernoulli(h), independent of all ordinary roots, K their count and mu their summed priors. H implies all required positive findings when active. Assume h=1/16 and mu<=1/4. Independence gives E choose(K,k)=sum over distinct k-tuples of the product of their probabilities <=mu^k/k!. Therefore P(H+K>=4)<=h mu^3/6+(1-h)mu^4/24<=31/98304. Also Z3>=P(H=1,K=0)>=h(1-mu)>=3/64 by the union bound. The width is at most 31/4639, approximately 0.0066824747. The remaining width margin is exactly 1539/463900, approximately 0.0033175253. Unequal ordinary priors are permitted. The runtime neither locates H nor uses these constants: it computes the generic count tail and all retained masses from source probabilities.

## Generic five-bin tail

Start c0=1,c1=c2=c3=t=0. For each independent root of probabilities x=1-p,y=p, use simultaneous old values:

    t'=t+c3*y
    c0'=c0*x
    ck'=ck*x+c(k-1)*y, k=1,2,3.

The tail bin is absorbing: its old probability stays t because x+y=1 exactly in the checked source. This proves the recurrence by conditioning on the next root. It contains no cancellation and is evaluated outward. Its upper endpoint bounds P(A3 complement), hence the omitted evidence mass. No finding-tail transform is introduced.

## Shared recovery and visit counts

Set K3=sum(k=0..3) choose(R,k) and H3=sum(k=0..2) choose(R-1,k), with H3=0 for R=0. There are K3 retained assignments and each root belongs to exactly H3. Active subsets are streamed; each stored state has at most three active indices. Each state starts with the baseline nonzero-likelihood product and exact zero count/XOR. Only findings adjacent to an active root are changed. Thus changed-finding visits are at most H3 E, where E counts distinct nontrivial random-root/finding incidences. No per-state scan of all findings or outputs occurs.

For a requested chain j, define H_j=sum over retained D of prior(D) P(E without j|D). States untouched by j contribute their common baseline quotient; affected states are recovered using their changed likelihood, and sole-zero states are handled without division by zero. This is the Round30 recovery identity, extended to the complete order-three index. Let a_g(D) be the prefix failure probability. Then N3(g=1)=H_j-sum_D prior(D)P(E without j|D)a_g(D), because g=1 implies the positive terminal. A shared prefix walk updates only states indexed under its root. Repeated roots update the same states again. Fixed active roots update a common scalar. This gives at most H3 E recovery-state visits, H3 L prefix-state visits, L prefix steps and G gate outputs, where L is the sum of requested prefix lengths. Root recovery uses at most 3K3 additions. Touched-set creation itself traverses at most H3 E indices and is charged in VM work.

## Complete endpoint price derived from the loops

All interval binary operations cost two directed endpoints. S denotes source table entries plus scope references; q is requested coordinate count, O observed roots, Lc all chain steps, M findings. The implemented quote is

    P3 = 64 + 40R + 12M + 20K3 + 26H3E
         + 6L + 6H3L + 4G + 7q + 4O + 4Lc.

| Loop block | Bound and reason |
|---|---|
| Random prior setup and five-bin recurrence | 8R setup plus 24R recurrence <=40R |
| Source coefficients and observations | <=4Lc and 4O; conversion and multiplication |
| Baseline likelihoods and chain recovery initialization | <=6M+6M |
| Retained state outside incidences | <=6 prior +2 weighted +6 root adds +2 zero bookkeeping +2 Z add <=20 per state |
| Changed likelihood | <=6 coefficient multiplies +2 complement +2 baseline division +2 new multiplication =12 per visit |
| Recovery state | <=8 recomputed success +2 division +2 positive add +2 mass add =14 per visit |
| Prefix setup/update | <=6 per step and <=6 per indexed state; <=4 per requested gate |
| Publication | <=7 per requested coordinate; constant denominator/normalizer overhead <64 |

This partition also bounds every interrupted prefix of execution. The endpoint wrapper charges immediately before the actual MPFR call and enforces the action quote live; failed lower endpoints do not charge uncalled upper endpoints. The enclosing executor charges earlier failures and repeated computations. Quotes are recomputed during plan validation, including self-rehashed plans. Original Round31 quotes/order/reservations are preserved; P3 is appended only if its whole price fits the remaining B(s). A forced action is still subject to its own complete admission. Completing an earlier path stops before P3.

The schedule is O(S+K3+H3(E+L)+q) arithmetic and indexed-container visits. For dense sequences with S=Theta(R^2), E+L=O(S), K3=O(R^3), H3=O(R^2), this is O(S^2). Sparse sequences can have S=Theta(R), giving cubic state storage/work and recovery that can exceed quadratic encoded-size cost; they require explicit price/workspace veto. A cap on attempted work is not a successful quadratic inference theorem. Strict quadratic bit complexity, public-engine cost and universal completion are not claimed.

## Workspace and numerical conditions

The new action projects 2^20+(4096+32 ceil(p/8))(K3+s) bytes. This is a conservative CPython 3.12/64-bit allocation budget for source/plan/output containers, state records, at most 3K3 root-index references, one chain's touched set and adjustment dictionary, MPFR endpoints and scratch. At a time only one chain's recovery dictionaries are live. Per-state mutable/immutable Python objects and references are bounded by 4096 bytes plus at most 32 precision-byte limbs; per encoded source/query unit receives the same allowance. Interpreter/native imports are covered by the separate sampled process-tree cap, not asserted to fit this workspace formula. This is an implementation/ABI-specific workspace argument, not a portable physical RSS theorem. Earlier results and output rows receive the linear s allowance. The old arm workspace formulas are unchanged. Fixed validation additionally measures whole-process memory.

Precision remains p=256+2 bit_length(S+2n+1); scalar-width, exponent traps, epsilon=1/200 and delta=0 remain unchanged. Every conversion and operation is directed. Exact zero flags come only from exact source structure. All divisions require positive lower endpoints; unresolved cancellation/range refuses.

Let [zlo,zhi] and [nlo,nhi] be computed enclosures, u the checked tail upper endpoint, dlo=roundDown(zlo+u)>0, dhi=roundUp(zhi+u). Before publication rounding, the quotient span is bounded by (nhi-nlo+u)/dlo+nlo(dhi-dlo)/(dlo*dhi), plus the directed-division rounding error; clipping to [0,1] can only narrow it. The two outward grid roundings add at most 2*2^-40. This is an explicit sufficient numerical completion test, with operands supplied by the computation. Equivalently the full inflated published interval must have width <=0.01; the executor checks that actual condition. The exact 0.0033175 margin is available for tail overestimation, accumulated interval dependency and final rounding; it is not a proof that arbitrary sizes at logarithmic precision always complete. Source probabilities outside the regime, tiny normalizers, unresolved divisors, insufficient workspace or deadline may refuse honestly. Finite-resource completion is distinct from exact-arithmetic feasibility.

## Established mathematics and alternative

Higher-order diagnosis enumeration and bounded conditioning are established. Primary sources: [Heckerman, A Tractable Algorithm for Diagnosing Multiple Diseases](https://www.microsoft.com/en-us/research/publication/tractable-algorithm-diagnosing-multiple-diseases/) for Quickscore; [Jaakkola and Jordan, Variational Probabilistic Inference and the QMR-DT Network, introduction](https://www.cs.cmu.edu/afs/cs/project/jair/pub/volume10/jaakkola99a-html/node1.html) for their comparison with search over diagnoses and bounded conditioning, including Henrion (1991) and Horvitz, Suermondt and Cooper (1991). FM32 claims a scoped implementation and accounting result, not a new inference identity.

The strongest alternative is bounded conditional decomposition with weighted unnormalized branch composition. Integrating a powerful cause can avoid repeated retained-state recovery and can retain many active causes within a branch. Branch prior/evidence weights and omitted branch bounds must be combined before normalization. The existing synthetic reference uses generator-specific hub integration; that is an independent reference, not a general runtime design. This alternative is recorded but not implemented in FM32.

Repair accounting note: binary intervals use a single successful-pair ledger transaction to reduce Python dispatch. A lower call exception charges exactly one endpoint. After a successful lower call, two are charged before entering the upper call. Thus any returned result or caught numeric refusal has the identical actual-call ledger; a killed process cannot be called complete. The sequence of directed numerical operations, all visit bounds and the price are unchanged.
