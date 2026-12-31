#!/usr/bin/env bash
# The spec of implement-spec/draft-closes-spec on a stand-in GitHub, with both
# tickets landed on wayfinder/12 (landed/ copied on top of the proposed ADR in
# exploration/). Each commit has the footer CLAUDE.md asks for, so the one that
# proposes the ADR closes the spec. The checkout is left on main.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
bash "$here/../../_fixtures/scaffold.sh" "$here"
git checkout -q -b wayfinder/12
cp -R "$here/exploration/." .
git add -A
git commit -q -m "docs(adr): JSON months are keyed YYYY-MM" -m "Closes #20"
cp -R "$here/landed/." .
git add -A
git commit -q -m "feat(report): ledger report prints JSON and filters by year" -m "Closes #21
Closes #22"
git push -q -u origin wayfinder/12
git checkout -q main
: > .git/github.log
