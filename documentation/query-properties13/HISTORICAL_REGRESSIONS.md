# Historical round11 regression checklist

This is a preread checklist, not a result from the fresh campaign. Review both
fresh PGM comparisons (published main and held round11) separately, at the
unchanged task contract, seed, repeat and coordinate level. Whole-request totals
alone miss every all-marginal loss below.

The source is the authenticated round11 packet: `evidence/regression/PAIRS.json`
(SHA-256 `d70ef84b625614e254629713a1b92dc13754ccef30d84f4b6a6a99cb09bee6ef`),
its `runs/<job>/result.json` and `cell.json`, and
`evidence/post_analysis/EXECUTION_AND_TAIL.json`
(SHA-256 `341a421b442358551020c899e90dfc39d6a3ec386bd6988311d75ee711c2c1c2`).
The original interpretation is in [round11 REPORT.md](../query-plan11/REPORT.md).
These evidence paths are relative to the round11 packet. The exact coordinate
array is `PAIRS[cohort][row with matching pair_id].coordinate_losses`.

## Mandatory cells and acceptance evidence

`v:s` denotes original variable and state; ranges below are inclusive. Every
named task must be checked in both fresh repeats, including historically tied
repeats. Seeds identify historical observations, not new scheduling rules.

| Exact historical pair ID | Historical loss and seed | Diagnostic behavior to check | What establishes recovery |
|---|---|---|---|
| `all_marginal--ObjectDetection_24--r1` and `--r2` | r1: 1,186 coordinates; seed `1250347861651860983`. r2: 1,185; seed `4677298750724470384`. Both lose 26 complete variables. Exact sets below. | Both candidate block workers returned accepted 1,186-coordinate partial certificates, but final quotient/publication work left public output empty. r1 crossed the CLI guard; r2 crossed API and CLI guards. Inspect accepted checkpoint, public answers, publication sources, optional-tail admission, nested return reserves and both hard-deadline flags. Historical recovery used five dense blocks and zero shared blocks. | Accepted incumbent coordinates reach public output within the real deadline, and fresh paired loss sets are empty. An accepted worker certificate followed by empty public output remains a failure. Removing that failure while publishing fewer coordinates is a mechanism repair with a remaining coverage loss. Faster timing or a shared-plan READY record alone does not prove this repair. |
| `query--Pedigree_13--single2--r2` | `150:0`, `150:1`; seed `6086293265636811180`. Whole query changed COMPLETE to no answer. r1 was complete in both arms. | Native scout refused at `query forecast shared reverse closure`, after full order construction; `executor_started=false`. Scout used 0.068505 s under a 0.326306 s structural allowance. Successful peers priced full work 100,442, discounted work 79,500. When this local refusal occurs now, inspect `query_discount_refusal`, complete full-work order and real worker admission. | Both requested coordinates complete and validate in both fresh repeats. Deterministic fault controls establish forecast preservation even if the fresh scout finishes its discount normally. Full-work fallback must not bypass a real execution deadline or hide an invalid plan. A single faster scout without the boundary control is only non-reproduction. |
| `query--1jer--all8--r1` | 146 coordinates and 11 complete variables; seed `8787311492060188364`. Exact set below. r2 published zero in both arms. | Baseline's `NUMERIC_RANGE_REFUSED` primary reached deterministic `conditional_bounds`, yielding 146 coordinates in a 0.692498 s fallback allowance. Candidate's local construction DEADLINE returned after 3.444485 worker seconds despite a 6.581196 s block allowance; it never tried that fallback. Inspect primary refusal, remaining real allowance, fallback diagnostic, positive-mass witness and lifted published rows. | The equivalent local resource refusal can reach conditional bounds while time remains, with rows certified and published. Historical-set recovery and fresh paired coordinate preservation are separate checks. Reaching NUMERIC_RANGE on a faster run does not show the DEADLINE branch was repaired; both zero in a fresh pair does not recover the historical loss. Genuine whole-request expiry still forbids further work. |
| `all_marginal--BN_13--r1` | `40:0`, `40:1`; seed `9063374386562590462`. r2 instead gained `97:0`, `97:1`. | Both r1 workers returned accepted partials and respected deadlines. Baseline/candidate: 708,608/704,512 draws, 31/31 certificate evaluations, 152/150 public coordinates. Both used 17 dense blocks and zero shared blocks. Check completed/checked draws, retained checkpoints and final coordinate sets. | Record whether variable 40 returns and whether either fresh comparison loses any coordinate. Sign changes across repeats and different draw counts indicate timing sensitivity; they do not establish harmless noise or a causal fix. |
| `all_marginal--BN_15--r1` | `72:0`, `72:1`, `114:0`, `114:1`; seed `553248995315769536`. r2 tied. | Accepted partials, valid deadlines; baseline/candidate: 736,256/731,136 draws, 31/30 certificate evaluations, 146/142 public coordinates. Both used 20 dense blocks and zero shared blocks. Public totals include rows outside the block's 144/140 count. | Check the final union, these four coordinates and every fresh paired loss. A smaller reserve-induced sample budget is a real remaining coverage tradeoff even when publication is now safe. |
| `all_marginal--ObjectDetection_43--r2` | `24:1`, `32:1`, `37:1`, `39:1`, `55:1`; seed `1024703550245510207`. r1 gained 11 coordinates. | Accepted partials, valid deadlines; baseline/candidate: 393,216/367,616 draws, 25/25 certificate evaluations, 959/954 public coordinates. Six dense blocks, zero shared blocks. Check final union: block counts 899/894 omit 60 other published coordinates. | Check all five lost coordinates, complete-variable counts and fresh paired losses in both repeats. Recovery at a larger draw count supports observed coverage recovery, not a theorem that all wall-clock variation was removed. |

## Exact large loss sets

For `ObjectDetection_24` r1, the loss set is every `(v,s)` in
`v=0..59, s=0..20` **except** the following states, grouped by variable:

```text
0:{1}; 1:{3}; 2:{2}; 3:{1}; 4:{2}; 5:{1,2}; 13:{1}; 14:{1,2};
20:{1,2,5,6}; 21:{1,2,3,4}; 22:{1}; 23:{1,2}; 30:{1,2};
31:{1,2,3}; 32:{1,2,3}; 37:{1,2}; 38:{1,2,3,4}; 39:{1,2};
40:{1,3,4}; 41:{2,5,9}; 42:{1,2,3}; 43:{1,2,3,4}; 44:{1}; 45:{2};
46:{1,2,3,4}; 47:{1,2,3}; 48:{2,5}; 49:{1,3}; 50:{1}; 51:{1,2};
52:{1,2}; 53:{1,2,3}; 54:{1,2}; 55:{1}
```

The r2 loss set is the r1 set minus `13:3`. Both repeats lost complete variables
`6..12, 15..19, 24..29, 33..36, 56..59` (26 variables).

For `1jer--all8` r1, the loss set consists of exactly these variable/state groups:

```text
1:{0..35}; 2:{0..2}; 4:{0}; 6:{0,2,3,5,6}; 8:{0,1,2,6}; 9:{0..17};
10:{1}; 12:{0..2}; 14:{0,1}; 17:{0,1}; 19:{1}; 28:{2}; 33:{1};
35:{3,4,5}; 41:{0..2}; 50:{0,1,2,5,6}; 53:{1,2,3}; 54:{0}; 56:{0};
57:{0,1,2,6}; 58:{4,5,11,12,15,16,17}; 60:{2}; 65:{0,1}; 66:{0..2};
77:{1,3}; 81:{0..2}; 82:{0..2}; 83:{0..5}; 85:{1}; 93:{2}; 94:{0}; 95:{0..17}
```

Lost complete variables were `1,2,9,12,14,17,65,66,81,82,95`.

## Fresh reporting rule

- Report three separate facts: deterministic boundary repair, historical
  coordinates recovered, and fresh paired preservation. One does not imply the
  other two. A warm run or a different seed cannot erase the historical cell.
- Preserve per-repeat losses even when aggregate gains are larger. Include
  new losses elsewhere in the full campaign; this checklist is a minimum, not
  a whitelist. Do not call all regressions fixed while any measured loss remains.
- For a coverage change, record completed draws, last checked draws, certificate
  count, admitted budgets, plan/refusal stage, worker acceptance, publication
  union and hard-deadline flags. Two repeats cannot establish statistical
  noninferiority or distinguish random runtime variation from a small slowdown.
- Retain all validity/conflict checks and exact-JT comparisons under the existing
  allowance. Keep libDAI timeouts/refusals censored and BP's point estimates
  separate from certified output. Changed epsilon, delta, sampling law, priors,
  source factors or deadline enforcement cannot count as fixing these losses.
