# A snapshot sends only the files as they are now, checked first

Status: Proposed

The commit of a snapshot has the newest ancestor of HEAD that GitHub already has as its parent, not HEAD itself. So commits that were never pushed stay on the workstation, and what an offload sends is the difference between two trees. The command checks that difference before it pushes, and refuses when a new or changed file looks like a secret, by its name or its content, is larger than 10 MB, or has Git LFS content that GitHub doesn't have yet. It never asks, because agents run it with nobody to answer; `--allow <path>` lets one file through the checks for secrets and size. Nothing lets new LFS content through: an offload never uploads to LFS.

The check is there because nothing else does it. Push protection is off in the private repos, the push skips the user's own hooks, and a pushed commit can stay readable after its branch is deleted.

## Considered Options

- **HEAD as the parent, with only the files checked.** Rejected: a secret that was committed and later removed goes out unnoticed. The first prototype did this.
- **HEAD as the parent, with every unpushed commit checked.** Rejected: the offload then refuses for a file that is no longer there, and only rewriting history helps.
- **Leave a suspect file out and go on.** Rejected: the run then fails on a missing file, far from the cause.
- **Send new LFS content along, without a limit.** This was the first decision. Dropped on 2027-01-01: GitHub keeps LFS content for good, and only support, or deleting the repo, removes it.
- **Send new LFS content when `--allow` names the file.** The second decision, dropped the same day by the owner: only the user adds to LFS storage, with git-lfs itself.
- **Send new LFS content as an ordinary file in the offload branch.** It leaves nothing behind in LFS storage, and it arrived in a trial. Rejected: `git status` on the runner then shows the file as modified, and it needs a size rule of its own.
- **Check file names only.** Rejected: a key pasted into a source file goes through.

## Consequences

- On the runner, `git log` doesn't show the user's unpushed commits. The files are the same.
- The command carries a secret scanner. Betterleaks is the choice: it is written in Go, can be used as a library, and its author names it as the successor of Gitleaks. It can also test a found key against the service it belongs to; that stays off, since it would send the key out.
- A line with a `betterleaks:allow` comment passes. A file that can't hold a comment needs `--allow` each time it is new or changed.
- This is a guard against accidents and not a security boundary: whoever runs the command can also pass `--allow`.
- LFS files whose content GitHub already has go through at any size, and reach the runner. For the others, the refusal names each file, its size and the `git lfs push --object-id` command that uploads it.
- The command asks GitHub's LFS server for a download of each file, which shows what is missing and changes nothing there. `git lfs push --dry-run` can't tell: it lists every file. GitHub also refuses a push that names unknown LFS content, as a second guard.
- A new or changed file that the repo's attributes give to LFS, but that isn't an LFS pointer in the snapshot, is refused too. That happens on a workstation without git-lfs, where git would send the whole file without a word.
- The runner image has no git-lfs, so the generated workflow installs it, only when the snapshot holds LFS files.
