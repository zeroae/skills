<!-- From mattpocock/skills (MIT), skills/engineering/setup-matt-pocock-skills/issue-tracker-github.md at 26fa27ad68141638ee4bc87a99b37dbca79a13da, filled in for zae. -->
# Issue tracker: GitHub

Issues and specs for this repo live as GitHub issues. Use the `gh` CLI for all operations.

## Conventions

- **Create an issue**: `gh issue create --title "..." --body "..."`. Use a heredoc for multi-line bodies.
- **Read an issue**: `gh issue view <number> --json number,title,body,labels,assignees,comments`.
- **List issues**: `gh issue list --state open --json number,title,body,labels,assignees,comments --jq '[.[] | {number, title, body, labels: [.labels[].name], assignees: [.assignees[].login], comments: [.comments[].body]}]'` with appropriate `--label` and `--state` filters.
- **Make an issue a sub-issue of a parent**: `gh issue create --parent <parent> ...`, or `gh issue edit <parent> --add-sub-issue <child>` afterwards (`gh` 2.94+). Older `gh`: `gh api --method POST repos/<owner>/<repo>/issues/<parent>/sub_issues -F sub_issue_id=<child-db-id>` (database id, as in **Blocking** below). Without sub-issues, put `Part of #<parent>` at the top of the child body.
- **Blocking**: GitHub's **native issue dependencies**, the canonical, UI-visible representation. Add an edge with `gh issue create --blocked-by <n>,<n> ...` or `gh issue edit <child> --add-blocked-by <blocker>` (`gh` 2.94+). Older `gh`: `gh api --method POST repos/<owner>/<repo>/issues/<child>/dependencies/blocked_by -F issue_id=<blocker-db-id>`, where `<blocker-db-id>` is the blocker's numeric **database id** (`gh api repos/<owner>/<repo>/issues/<n> --jq .id`, _not_ the `#number` or `node_id`). Where dependencies aren't available, fall back to a `Blocked by: #<n>, #<n>` line at the top of the child body. A ticket is unblocked when every blocker is closed.
- **Count open blockers**: `gh api repos/<owner>/<repo>/issues/<n> --jq .issue_dependencies_summary.blocked_by` (open blockers only; 0 means startable). `gh issue view <n> --json blockedBy` also lists closed blockers, so filter it: `--jq '[.blockedBy.nodes[] | select(.state == "OPEN")] | length'`.
- **Milestone**: open one with `gh api repos/<owner>/<repo>/milestones -f title="<short name>" -f description="<the destination, as a sentence>"`. The title is a short name for the effort: a few words, at most 40 characters, with no number or prefix. Then put an issue in it with `gh issue create --milestone "<title>" ...` or `gh issue edit <n> --milestone "<title>"`. A milestone groups one effort: its map and tickets, then its specs.
- **Source line**: an issue a skill writes from other work starts with `Source: <where its facts came from>`: the spec, issue, pull request or commit, and the session that wrote it when the host gives a link to it (a T3 thread link). Whoever builds the issue reads the issues, pull requests, commits and ADRs it names before writing code, and opens a conversation or any other reference for a question it can answer, reading only that part. Leave the line out of an issue a person reports, and out of one whose parent already says it all.
- **Comment on an issue**: `gh issue comment <number> --body "..."`
- **Assign / claim**: `gh issue edit <number> --add-assignee @me`. An open ticket with an assignee is taken; see Assignment in the conventions.
- **Apply / remove labels**: `gh issue edit <number> --add-label "..."` / `--remove-label "..."`
- **Close**: post the explanation with `gh issue comment <number> --body "..."`, then `gh issue close <number>`. On an already-closed issue, `gh issue close --comment` drops the comment and still exits 0.

Infer the repo from `git remote -v`; `gh` does this automatically when run inside a clone.

File issues only into the user's own repo. Never file into `mattpocock/skills` (the repo these skills come from) unless the user owns it. In a fork, `gh` can default to the upstream parent, so before the first `gh issue create` of a session, check the target with `gh repo view --json nameWithOwner` and confirm it with the user if it is not their repo.

## Pull requests as a triage surface

**PRs as a request surface: no.** _(Set to `yes` if this repo treats external PRs as feature requests; `/triage` reads this flag.)_

When set to `yes`, PRs run through the same labels and states as issues, using the `gh pr` equivalents:

- **Read a PR**: `gh pr view <number>`, then `gh pr view <number> --comments` (off a TTY, `--comments` prints only the comments, not the body), and `gh pr diff <number>` for the diff.
- **List external PRs for triage**: `gh api --paginate 'repos/{owner}/{repo}/pulls?state=open' --jq '.[] | select(.author_association | IN("OWNER","MEMBER","COLLABORATOR") | not) | {number, title, author: .user.login, author_association, labels: [.labels[].name]}'`.
- **Comment / label / close**: `gh pr comment`, `gh pr edit --add-label`/`--remove-label`, `gh pr close`.

GitHub shares one number space across issues and PRs, so a bare `#42` may be either: resolve with `gh pr view 42` and fall back to `gh issue view 42`.

## When a skill says "publish to the issue tracker"

Create a GitHub issue, unassigned.

## When a skill opens a pull request

`gh pr create --assignee @me ...`. Request no reviewers.

## When a skill says "fetch the relevant ticket"

Read it as in **Read an issue** above.

## Wayfinding operations

Used by `/wayfinder`. The **map** is a single issue with **child** issues as tickets.

- **Labels**: before creating the map or a ticket, run `../scripts/labels --apply` (the path is from this file's folder); it makes the `wayfinder:` labels the repo lacks.
- **Map**: a single issue labelled `wayfinder:map`, holding the Notes / Decisions-so-far / Fog body. `gh issue create --label wayfinder:map --milestone "<title>" --assignee @me`: the effort's milestone is opened first (see **Milestone**), and the map is created in it, assigned to whoever drives it.
- **Child ticket**: an issue linked to the map as a GitHub sub-issue (see **Make an issue a sub-issue of a parent**). Where sub-issues aren't enabled, add the child to a task list in the map body and put `Part of #<map>` at the top of the child body. In the map's milestone. Labels: `wayfinder:<type>` (`research`/`prototype`/`grilling`/`task`). Once claimed, the ticket is assigned to the driving dev.
- **Exploration branch**: `wayfinder/<map>`, named by the map's number, from the default branch, with a draft pull request into it. Open it with `git switch -c wayfinder/<map> origin/<default>`, commit what is ready (or `git commit --allow-empty -m "Open the exploration of <map title>"` when nothing is), `git push -u origin wayfinder/<map>`, then `gh pr create --draft --base <default> --head wayfinder/<map> --title "<map title>" --body "Part of #<map>. The glossary terms, ADRs and research notes this map proposes; they reach <default> with the first spec built from it." --milestone "<title>" --assignee @me`. The map's Notes name the branch and link the pull request. To commit to it later: fetch, switch to it (or `git worktree add` it when the working tree holds other work), commit, `git pull --rebase`, push.
- **Blocking**: see **Blocking** under Conventions.
- **Frontier query**: the map's open sub-issues with no assignee and no open blocker, in map order; the first wins. zae's `scripts/frontier <map>` prints them as JSON, and `scripts/frontier <map> --claim` assigns you the first and prints it (a skill that needs it gives the path). By hand: `gh api --paginate repos/{owner}/{repo}/issues/<map>/sub_issues --jq '.[] | select(.state == "open" and (.assignees | length) == 0 and .issue_dependencies_summary.blocked_by == 0) | "#\(.number) \(.title)"'`. Without sub-issues, read the children from the map's task list instead, and drop any with an assignee or an open issue in its `Blocked by` line.
- **Claim**: `gh issue edit <n> --add-assignee @me`, the session's first write.
- **Resolve**: `gh issue comment <n> --body "<answer>"` (linking the commit on the exploration branch when the ticket made one: `https://github.com/<owner>/<repo>/commit/<sha>`), then `gh issue close <n>`, then append a context pointer (gist + link) to the map's Decisions-so-far.
