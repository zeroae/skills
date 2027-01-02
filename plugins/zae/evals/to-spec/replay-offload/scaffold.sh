#!/usr/bin/env bash
# zeroae/gh-offload's map #1 as it stood at 04:03 UTC on 2027-01-02, just
# before its to-spec session, on a stand-in GitHub: the map's body then, its 15
# tickets with their answers, the exploration branch wayfinder/1 with its
# proposals (exploration/, from gh-offload's 1062c6d), and the prototypes of #6
# and #13 on their branches. The prototypes of #4, #14 and #15 are not here:
# the case does not need them. main holds a README alone. Left on main.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
bash "$here/../../_fixtures/scaffold.sh" "$here"
git rm -rq --ignore-unmatch ledger tests data README.md
cp "$here/exploration/README.md" .
git add -A
git commit -q -m "docs: README"
git push -q origin main
git checkout -q -b wayfinder/1
cp -R "$here/exploration/." .
git add -A
git commit -q -m "docs: the map's proposals"
git push -q -u origin wayfinder/1
for p in "$here"/prototypes/*/; do
  branch=prototype/$(basename "$p")
  git checkout -q -b "$branch" main
  cp -R "$p." .
  git add -A
  git commit -q -m "prototype: $(basename "$p")"
  git push -q -u origin "$branch"
done
git checkout -q main
: > .git/github.log
