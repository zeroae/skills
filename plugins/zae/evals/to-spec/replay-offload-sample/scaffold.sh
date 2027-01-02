#!/usr/bin/env bash
# The workspace of to-spec/replay-offload, with one change: the answer on #6
# also holds the approved sample, the output the owner saw (issue-6.json).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
bash "$here/../replay-offload/scaffold.sh"
cp "$here/issue-6.json" .git/fakegh/issue-6.json
