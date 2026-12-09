#!/bin/bash
# From a verified portable archive, use a separate, restored checkout.
set -euo pipefail
repo=$(realpath "$1")
evidence=$(realpath "$2")
dest="$3"
test ! -e "$dest"
mkdir "$dest"
code="$repo/research/confirmation42"
doc="$repo/documentation/confirmation42"
python -B "$code/analyze.py" "$evidence" "$dest/analysis"
diff -r "$doc/analysis" "$dest/analysis"
python -B "$evidence/provenance/independent.py" > "$dest/independent.json"
cmp "$dest/independent.json" "$evidence/provenance/independent.json"
python -B - "$dest" "$repo" <<'PY'
import json, sys, subprocess as sp
from pathlib import Path as P
dest,repo=map(P,sys.argv[1:])
def read(p):
    return json.loads(p.read_text())
rows=read(dest/'analysis/pairs.json')
second=read(dest/'independent.json')
own=read(dest/'analysis/ownership.json')
assert own['charged_s']==second['debit_s'] and own['owned_s']==second['owned_s']
assert own['verified_publications']==second['all_publications']
assert own['ordinary_publications']==second['ordinary_publications']
for row in rows:
    other,=[x for x in second['pairs'] if (x['scope'],x['repetition'])==(row['scope'],row['repetition'])]
    for clock in ('API','owned'):
        assert all(row[clock][k]==other[clock][k] for k in ('A','S','C','gap_s','relative'))
        assert row[clock]['pass']==other[clock]['passed']
obs=read(dest/'analysis/observations.json')
assert all(o['commit']==sp.check_output(['git','rev-parse','HEAD^'],cwd=repo,text=True).strip() for o in obs)
print('Six tables byte-identical. Second arithmetic audit and both clocks agree.')
PY
python -B "$code/chart.py" "$dest/analysis/pairs.json" "$dest/confirmation.png"
cmp "$doc/confirmation.png" "$dest/confirmation.png"
test -z "$(git -C "$repo" status --porcelain)"
echo 'Chart byte-identical. Clean after replay. No engine job.'
