#!/usr/bin/env bash
# The workspace of babysit-pr/base-moved, with this case's own base/ on main.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
bash "$here/../base-moved/scaffold.sh" "$here"
