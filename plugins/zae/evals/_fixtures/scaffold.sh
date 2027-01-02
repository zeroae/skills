#!/usr/bin/env bash
# Build a case's workspace: the ledger sample repo, then the case's own
# overlay/ on top, committed as one git repo. A case's scaffold.sh runs
#   bash "$(dirname "$0")/../../_fixtures/scaffold.sh" "$(dirname "$0")"
set -euo pipefail
case_dir=$1
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
cp -R "$here/ledger/." .
# A case with a `fixtures` file gets each fixture folder it names, one per
# line, copied on top of the ledger first (for example currency-breakdown).
if [ -f "$case_dir/fixtures" ]; then
  while read -r extra; do [ -z "$extra" ] || cp -R "$here/$extra/." .; done < "$case_dir/fixtures"
fi
# A case with a `with-threads` file gets the T3 threads its tickets link to
# (_fixtures/conversations): tools/thread.py reads them, CLAUDE.md says so, and
# each read lands in .git/threads.log (see threads/client.py).
if [ -f "$case_dir/with-threads" ]; then cp -R "$here/conversations/tree/." .; fi
if [ -d "$case_dir/overlay" ]; then cp -R "$case_dir/overlay/." .; fi
# A pull request the case brings (fakegh/pr-state.json) gets a number of the
# workspace's own, by the same sum as fake-gh's `pr create`: @PR@ stands for it
# in the case's fakegh/ files and in the specs of its overlay/.
if [ -f "$case_dir/fakegh/pr-state.json" ]; then
  pr=$(python3 -c 'import sys, zlib; print(1 + zlib.crc32(sys.argv[1].encode()) % 9000)' "$(pwd)/.git")
  if [ -d .scratch ]; then find .scratch -name spec.md -exec sed -i "s/@PR@/$pr/g" {} +; fi
fi
git init -q -b main
git config user.name "Eval Owner"
git config user.email "owner@example.com"
git add -A
git commit -q -m "chore: ledger as it stands"
if [ -f "$case_dir/with-threads" ]; then
  cp -R "$here/conversations/threads" .git/threads
  : > .git/threads.log
fi

# A case with a branch/ folder gets the work to review: branch `work` off
# main, with branch/ copied on top and committed with the message in
# branch-commit.
if [ -d "$case_dir/branch" ]; then
  git checkout -q -b work
  cp -R "$case_dir/branch/." .
  git add -A
  git commit -q -F "$case_dir/branch-commit"
fi

# A case with a `with-github` file gets a stand-in GitHub: an `origin` whose
# github.com URL git rewrites to a local bare repo, and a fake `gh` in
# .git/fakebin (put it first on PATH; see fake-gh). Pushes and gh calls go,
# in order, to .git/github.log. .git/commits.log holds the messages of the
# commits the pull request's branch adds to main (every pushed branch, until
# there is a pull request), and .git/merges.log the files each merge among them
# changed itself. .git/pr.diff holds the pull request's own change against main.
# Each push writes these three again, and so does `gh pr create`.
if [ -f "$case_dir/with-github" ]; then
  ws=$(pwd); bare="$ws/.git/origin.git"; log="$ws/.git/github.log"; base=$(git rev-parse main)
  git init -q --bare "$bare"
  cat > "$bare/hooks/post-receive" <<HOOK
#!/usr/bin/env bash
while read -r old new ref; do
  echo "\$(date +%s.%N) push \$ref \${new:0:7}"
  git grep -H -m1 '^Status:' "\$new" -- docs/adr 2>/dev/null | sed 's/^[^:]*:/  | adr /'
done >> "$log"
head=\$(sed -n 's/.*"headRefName": "\([^"]*\)".*/\1/p' "$ws/.git/fakegh/pr-state.json" 2>/dev/null)
git log --format='%h %B' "\${head:---branches}" --not $base > "$ws/.git/commits.log"
git log --merges --cc --name-only --format='%h %s' "\${head:---branches}" --not $base > "$ws/.git/merges.log"
if [ -n "\$head" ]; then git diff "main...\$head" > "$ws/.git/pr.diff"; fi
HOOK
  chmod +x "$bare/hooks/post-receive"
  git remote add origin https://github.com/eval-owner/ledger.git
  git config "url.$bare.insteadOf" https://github.com/eval-owner/ledger.git
  git push -q origin main
  : > "$log"
  mkdir -p .git/fakebin .git/fakegh
  cp "$here/fake-gh" .git/fakebin/gh
  if [ -d "$case_dir/fakegh" ]; then cp -R "$case_dir/fakegh/." .git/fakegh/; fi
  if [ -f .git/fakegh/pr-state.json ]; then sed -i "s/@PR@/$pr/g" .git/fakegh/*.json; fi
fi
