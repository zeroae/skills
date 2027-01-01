#!/usr/bin/env bash
# The fixture's workspace, with branch `work` pushed and a pull request open on
# it. Its tickets came in through a merge commit with an edit of its own: it
# rounds the JSON amounts. Then someone pushed base/ to main, which this clone
# has not fetched. base-conflicts and base-contradicts run this script with
# their own folders: their base/ conflicts with the branch.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
case_dir=${1:-$here}
bash "$here/../../_fixtures/scaffold.sh" "$case_dir"
git checkout -q -b tickets
cp -R "$here/tickets/." .
git add -A
git commit -q -m "feat(report): ledger report prints JSON and filters by year"
git checkout -q -b work main
git merge -q --no-ff --no-commit tickets
cp -R "$here/merge/." .
git add -A
git commit -q -m "Merge branch 'tickets' into work"
git branch -q -d tickets
git push -q -u origin work
.git/fakebin/gh pr create --head work --title "feat(report): ledger report prints JSON and filters by year" \
  --body "$(printf 'Closes #21\nCloses #22\n\n`ledger report` takes `--json` and `--year`.')" >/dev/null
seen=$(git rev-parse main)
git checkout -q main
cp -R "$case_dir/base/." .
git add -A
git commit -q -F "$case_dir/base-commit"
git push -q origin main
git update-ref refs/remotes/origin/main "$seen"
git reset -q --hard "$seen"
git checkout -q work
: > .git/github.log
