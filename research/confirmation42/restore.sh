#!/bin/bash
# Read only the prerequisite history and the bundle. No alternates or existing object store.
set -euo pipefail
export LC_ALL=C
unset GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_OBJECT_DIRECTORY GIT_DIR GIT_WORK_TREE
source_repo=$(realpath "$1")
bundle=$(realpath "$2")
target="$3"
identity=$(realpath "$4")
base=d11753f26af0c22e56f00485202b63407bc83dc7
branch=research/fm42-pricing-confirmation
test ! -e "$target"
git init -q "$target"
cd "$target"
git fetch -q --no-tags "$source_repo" "$base"
git switch -q --detach "$base"
test "$(git rev-parse HEAD)" = "$base"
test "$(git rev-parse 'HEAD^{tree}')" = debed58a313095846e7f9527db45c6803180efdc
test ! -e .git/objects/info/alternates
python -B - "$identity" "$bundle" <<'PY'
from hashlib import sha256
from pathlib import Path
import json, subprocess as sp, sys
info=json.loads(Path(sys.argv[1]).read_text())
bundle=Path(sys.argv[2])
assert sha256(bundle.read_bytes()).hexdigest()==info['bundle']['sha256']
assert bundle.stat().st_size==info['bundle']['bytes']
commits=info['commits']
with bundle.open('rb') as f:
    assert f.readline().startswith(b'# v2 git bundle')
    lines=f.read(8192).split(b'\n\n',1)[0].splitlines()
assert [v[1:41].decode() for v in lines if v.startswith(b'-')]==[commits['base']['commit']]
for k in ('freeze_a','freeze_b','delivery'):
    assert sp.run(['git','cat-file','-e',commits[k]['commit']+'^{commit}'],stderr=sp.DEVNULL).returncode!=0
    print('Absent before import',k,commits[k]['commit'])
PY
sha256sum "$bundle"
git bundle verify "$bundle"
git fetch -q --no-tags "$bundle" "refs/heads/$branch:refs/heads/$branch"
git switch -q "$branch"
python -B - "$identity" <<'PY'
from pathlib import Path
import subprocess as sp, json, sys
info=json.loads(Path(sys.argv[1]).read_text())
def git(*args):
    return sp.check_output(['git',*args],text=True).strip()
parent=None
for name in ('base','freeze_a','freeze_b','delivery'):
    expected=info['commits'][name]
    commit=expected['commit']
    if parent:
        assert git('show','-s','--format=%P',commit)==parent
        changes=git('diff','--name-status',parent,commit).splitlines()
        assert all(x.startswith(('A\tdocumentation/confirmation42/','A\tresearch/confirmation42/')) for x in changes)
        sp.run(['git','diff','--check',parent,commit],check=True)
    parent=commit
    actual=git('rev-parse',commit,commit+'^{tree}',commit+':src',commit+':tests').split()
    assert dict(zip(('commit','root','src','tests'),actual,strict=True))==expected
    assert actual[2:]==['3fcca0a90d151b2f0d6d058199a40aa63c817007','8e217320b5cfd9ab85fdcc9f75d1af1f0ddba281']
    print(name,*actual)
assert git('rev-parse','HEAD')==commit
assert git('diff','--name-status',info['commits']['base']['commit'],'HEAD').splitlines()==info['changes']
print('All',len(info['changes']),'additions within scope. Parent chain and all trees match.')
PY
git merge-base --is-ancestor "$base" HEAD
git fsck --full --no-progress
git diff --check "$base" HEAD
test -z "$(git status --porcelain)"
echo 'PASS clean independent checkout, ancestry, Git integrity and whitespace'
