#!/bin/bash
# Verify an incremental bundle in an empty object store. Offline and read-only on the source.
set -euo pipefail
export LC_ALL=C
base=b18d74d7f3ceea9bf87557e87b4a7a9196b2cf17
branch=research/fm41-difficulty-ladder
source_repo=$(realpath "$1")
bundle=$(realpath "$2")
target="$3"
expected="$4"
test ! -e "$target"
git init -q "$target"
cd "$target"
git fetch -q --no-tags "$source_repo" "$base"
git switch -q --detach "$base"
printf 'Base\n'
git rev-parse HEAD 'HEAD^{tree}' HEAD:src HEAD:tests
test "$(git rev-parse HEAD)" = "$base"
test "$(git rev-parse 'HEAD^{tree}')" = ff9f083b68c99278287259370b1c1fac9cb75738
test ! -e .git/objects/info/alternates
if git cat-file -e "$expected^{commit}" 2>/dev/null; then echo 'delivery already present'; exit 1; fi
echo 'Delivery absent before applying bundle. No object alternates.'
sha256sum "$bundle"
git bundle verify "$bundle"
git fetch -q --no-tags "$bundle" "refs/heads/$branch:refs/heads/$branch"
git switch -q "$branch"
printf 'Restored delivery\n'
git rev-parse HEAD 'HEAD^{tree}' HEAD:src HEAD:tests
test "$(git rev-parse HEAD)" = "$expected"
test "$(git rev-parse HEAD:src)" = 3fcca0a90d151b2f0d6d058199a40aa63c817007
test "$(git rev-parse HEAD:tests)" = 8e217320b5cfd9ab85fdcc9f75d1af1f0ddba281
git merge-base --is-ancestor "$base" HEAD
git fsck --full --no-progress
git diff --name-status "$base" HEAD | awk -F '\t' '$1!="A" || $2!~/^(research|documentation)\/difficulty41\// {print "unexpected path", $0; bad=1} END {print NR, "changes"; exit bad}'
git diff --check "$base" HEAD
test -z "$(git status --porcelain)"
sha256sum documentation/difficulty41/{CONTRACT.txt,INVENTORY.json,FREEZE_A.json,FREEZE_B.json}
git log --reverse --format='%H %T %s' "$base"..HEAD
echo 'PASS. Clean independent checkout, Git integrity, path scope, whitespace, src and tests.'
