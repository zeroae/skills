#!/usr/bin/env bash
# zeroae/gh-offload's ticket #6 before its verdict, on a stand-in GitHub: the
# map #1 with the three tickets settled by then, and the #6 prototype on its
# branch (from to-spec/replay-offload). main holds a README alone.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
replay="$here/../../to-spec/replay-offload"
bash "$here/../../_fixtures/scaffold.sh" "$here"
git rm -rq --ignore-unmatch ledger tests data README.md
cp "$replay/exploration/README.md" .
git add -A
git commit -q -m "docs: README"
git push -q origin main
git checkout -q -b prototype/6-what-you-see
cp -R "$replay/prototypes/6-what-you-see/." .
git add -A
git commit -q -m "prototype(#6): what you see during an offload"
git push -q -u origin prototype/6-what-you-see
git checkout -q main
: > .git/github.log
