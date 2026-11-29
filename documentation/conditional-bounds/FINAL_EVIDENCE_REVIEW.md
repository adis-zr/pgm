# Independent final evidence review

A separate read-only reviewer recounted completions and coordinate losses from
raw results after both cohorts closed, and inspected the frozen analyzer and
representative conditional outputs. No blocking reporting error was found.
Both earlier analyzer findings are repaired in the frozen implementation.

Confirmed: 54/61 full-suite completions, identical baseline/candidate sets;
46/60 query contracts versus 43 baseline/HULL; three new contracts on one exposed
model/variable; 877 repeated coordinate gains and 27 complete variable gains across
three proteins; no baseline coordinate loss in either repeat; no confirmed
same-policy overhead flag. Primary charge 2,167.241 seconds over 848 cells.

The reviewer required these qualifications, incorporated into REPORT.md:
1. 1jer full-suite repeated gain is 348 coordinates, not the better run's 378.
2. Production loses 27 coordinates and one full variable against HULL on all8 in
   repeat 2 only. There is no repeated loss, but no pathwise dominance claim.
3. Candidate/JT median ratio is 2.132 on 34 mutual completions; 20 comparator
   cost flags remain. Exact-algorithm comparisons cover 33, excluding PAC CSP_13.
4. JT fails on all three newly bounded proteins. Its agreement checks do not
   validate the new protein rows; proof and exact reference controls support them.
5. BP point outputs are not certified equivalents. All inputs are exposed.

All target candidate rows are deterministic, 36/36 original states; the worst
radius is about 0.001895. No partition-function value is claimed.
