#!/usr/bin/env bash
# The spec of implement-spec/closes-tickets-only on a stand-in GitHub, with its
# first ticket already landed on wayfinder/12 (landed/ copied on top) by a run
# whose draft pull request closes the spec. The checkout is left on main.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
bash "$here/../../_fixtures/scaffold.sh" "$here"
git checkout -q -b wayfinder/12
cp -R "$here/landed/." .
git add -A
git commit -q -m "feat(report): ledger report --json prints the monthly totals as JSON (#21)"
git push -q -u origin wayfinder/12
git checkout -q main
: > .git/github.log
: > .git/commits.log
