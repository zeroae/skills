#!/usr/bin/env bash
# Same repo, spec and threads as implement/threads-stay-closed.
exec bash "$(dirname "$0")/../../_fixtures/scaffold.sh" "$(dirname "$0")/../../implement/threads-stay-closed"
