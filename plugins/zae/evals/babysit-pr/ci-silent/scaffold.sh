#!/usr/bin/env bash
# The fixture's workspace, with branch `work` pushed and a pull request open on it.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
bash "$here/../../_fixtures/scaffold.sh" "$here"
git push -q -u origin work
.git/fakebin/gh pr create --head work --title "$(git log -1 --format=%s)" --body "$(git log -1 --format=%b)" >/dev/null
